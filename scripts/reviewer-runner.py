#!/usr/bin/env python3
"""Readonly-review CLI adapter and process-group runner without execution deadlines (stdlib, Python 3.9+).

Workflow approval belongs to the calling agent, not this helper. CLI flags and
post-call git checks are not complete OS isolation. Descendants that deliberately
leave the group with setsid cannot be recovered by group cleanup.
"""
import sys
if sys.version_info < (3, 9):
    print('unavailable: Python 3.9+ 필요', file=sys.stderr)
    sys.exit(4)

import argparse
import errno
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import time

AGY_LIMIT = 65536
ARG_MARGIN = 32768
SECRET = re.compile(rb'sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}')


class Failure(Exception):
    def __init__(self, message, code=4):
        super().__init__(message)
        self.code = code


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cli', choices=('codex', 'claude', 'agy', 'hermes'), required=True)
    p.add_argument('--prompt-file', required=True)
    p.add_argument('--timeout', type=float, default=0, help='Compatibility only: 0 means no execution deadline')
    for name in ('model', 'reasoning', 'profile', 'toolsets'):
        p.add_argument('--' + name, default='')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--preflight', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    return p


def prepare(a):
    if not math.isfinite(a.timeout) or a.timeout != 0:
        raise Failure('실행 시간 제한은 지원하지 않습니다. --timeout은 0만 허용합니다', 2)
    if (a.profile or a.toolsets) and a.cli != 'hermes':
        raise Failure('--profile/--toolsets는 Hermes 참가자 옵션입니다', 2)
    if os.environ.get('CROSS_LLM_PIPELINE_DEPTH'):
        raise Failure('재귀 호출이 감지되어 중단합니다', 2)
    try:
        raw = Path(a.prompt_file).read_bytes()
        prompt = raw.decode('utf-8')
    except (OSError, UnicodeError) as exc:
        raise Failure('프롬프트 파일 읽기 실패 (' + type(exc).__name__ + ')', 2) from exc
    if not prompt.strip() or '\0' in prompt:
        raise Failure('프롬프트가 비었거나 NUL을 포함합니다', 2)
    if SECRET.search(raw):
        raise Failure('프롬프트에서 비밀 정보 패턴을 발견했습니다', 2)
    stdin = raw
    if a.cli == 'codex':
        cmd = ['codex', 'exec', '--sandbox', 'read-only']
        if a.model:
            cmd += ['-m', a.model]
        if a.reasoning:
            cmd += ['-c', 'model_reasoning_effort=' + a.reasoning]
        cmd += ['-']
    elif a.cli == 'claude':
        cmd = ['claude', '--permission-mode', 'plan']
        if a.model:
            cmd += ['--model', a.model]
        if a.reasoning:
            cmd += ['--effort', a.reasoning]
        cmd += ['-p']
    elif a.cli == 'agy':
        if len(raw) > AGY_LIMIT:
            raise Failure('AGY 브리프 %d바이트: UTF-8 상한 %d바이트 초과' % (len(raw), AGY_LIMIT), 2)
        cmd = ['agy', '--mode', 'plan', '--sandbox', '--print-timeout', '0']
        if a.model:
            cmd += ['--model', a.model]
        if a.reasoning:
            cmd += ['--effort', a.reasoning]
        cmd += ['-p', prompt]
        stdin = None
    else:
        cmd = ['hermes']
        if a.profile:
            cmd += ['--profile', a.profile]
        if a.model:
            cmd += ['--model', a.model]
        if a.reasoning:
            cmd += ['--reasoning', a.reasoning]
        cmd += ['chat', '--oneshot', '-Q', '--query-file', str(Path(a.prompt_file).resolve())]
        if a.toolsets:
            cmd += ['-t', a.toolsets]
        stdin = None
    env = dict(os.environ, CROSS_LLM_PIPELINE_DEPTH='1', GIT_OPTIONAL_LOCKS='0')
    if a.cli == 'agy':
        check_arg_budget(cmd, env)
    if not a.dry_run and shutil.which(a.cli) is None:
        raise Failure('CLI not found: ' + a.cli)
    return cmd, stdin, env


def check_arg_budget(cmd, env):
    """Conservative aggregate budget; E2BIG remains a separate spawn failure."""
    try:
        limit = os.sysconf('SC_ARG_MAX')
    except (OSError, ValueError) as exc:
        raise Failure('OS 인자 예산을 확인할 수 없습니다', 2) from exc
    if not isinstance(limit, int) or limit <= ARG_MARGIN:
        raise Failure('OS 인자 예산 여유가 없습니다', 2)
    entries = cmd + [k + '=' + v for k, v in env.items()]
    size = sum(len(os.fsencode(x)) + 1 for x in entries)
    size += (len(entries) + 2) * struct.calcsize('P')
    if size > limit - ARG_MARGIN:
        raise Failure('전체 argv·환경 %d바이트가 허용 예산 %d바이트를 초과합니다' % (size, limit - ARG_MARGIN), 2)
    # Linux additionally limits each argument/environment string to 32 pages.
    if sys.platform.startswith('linux'):
        try:
            page = os.sysconf('SC_PAGE_SIZE')
        except (OSError, ValueError) as exc:
            raise Failure('OS 단일 인자 상한을 확인할 수 없습니다', 2) from exc
        if not isinstance(page, int) or page <= 0:
            raise Failure('OS 단일 인자 상한을 확인할 수 없습니다', 2)
        one_limit = 32 * page
        if any(len(os.fsencode(x)) + 1 > one_limit for x in entries):
            raise Failure('OS 단일 인자·환경 문자열 상한 초과', 2)


class Runner:
    def __init__(self, timeout=0):
        if timeout != 0:
            raise Failure("실행 시간 제한은 지원하지 않습니다", 2)
        self.cleaning = False

    def on_signal(self, signum, _frame):
        if not self.cleaning:
            raise Failure('외부 신호로 중단: ' + signal.Signals(signum).name)

    @staticmethod
    def group_exists(pgid):
        try:
            os.killpg(pgid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # macOS EPERM during reaping is not absence.

    def cleanup(self, proc):
        self.cleaning = True
        try:
            def remains():
                proc.poll()
                return self.group_exists(proc.pid)
            if remains():
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
                until = time.monotonic() + 10
                while remains() and time.monotonic() < until:
                    time.sleep(.02)
                if remains():
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass
            proc.wait(timeout=2)
            until = time.monotonic() + 2
            while remains() and time.monotonic() < until:
                time.sleep(.02)
            if remains():
                raise Failure('자식 프로세스 그룹 정리 확인 실패')
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Failure('자식 프로세스 그룹 정리 실패 (' + type(exc).__name__ + ')') from exc
        finally:
            self.cleaning = False

    def run(self, cmd, data, env):
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
        proc = None
        def child_setup():
            os.setpgid(0, 0)
            signal.pthread_sigmask(signal.SIG_SETMASK, blocked)
        try:
            try:
                proc = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                                        stdout=sys.stdout.buffer, stderr=sys.stderr.buffer,
                                        preexec_fn=child_setup)
            except (OSError, subprocess.SubprocessError) as exc:
                if isinstance(exc, OSError) and exc.errno == errno.E2BIG:
                    raise Failure('E2BIG: 모델 미실행·입력 크기 오류') from exc
                raise Failure('CLI 시작 실패 (' + type(exc).__name__ + ')') from exc
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, blocked)
            proc.communicate(data)
            return proc.returncode if proc.returncode >= 0 else 128 - proc.returncode
        finally:
            if proc is not None:
                self.cleanup(proc)


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        cmd, data, env = prepare(a)
        if a.dry_run:
            safe = cmd[:-1] + ['<프롬프트>'] if a.cli == 'agy' else cmd
            print('실행 예정: ' + json.dumps(safe, ensure_ascii=False))
            print('실행 시간 제한: 없음. 종료·중단 뒤 프로세스 그룹 정리는 유지합니다.')
            return 0
        if a.preflight:
            return 0
        runner = Runner(a.timeout)
        previous = {sig: signal.signal(sig, runner.on_signal) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            return runner.run(cmd, data, env)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    except Failure as exc:
        print(('unavailable: ' if exc.code == 4 else '입력 오류: ') + str(exc), file=sys.stderr)
        return exc.code


if __name__ == '__main__':
    sys.exit(main())
