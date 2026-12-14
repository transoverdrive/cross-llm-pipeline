#!/usr/bin/env python3
"""Run metadata-only CLI auth probes and emit status fields, never raw output."""
import argparse
import datetime
import json
import os
import re
import signal
import subprocess
import tempfile
import time

PROBE_TIMEOUT = 15
TERM_GRACE = 2
KILL_GRACE = 2


def classify(cli, returncode, output, provider=''):
    if cli == 'claude':
        try:
            value = json.loads(output)
        except (ValueError, TypeError):
            return 'unknown'
        if not isinstance(value, dict):
            return 'unknown'
        logged = value.get('loggedIn')
        if logged is True and returncode == 0:
            return 'reported_signed_in'
        if logged is False and returncode in (0, 1):
            return 'login_required'
        return 'unknown'
    plain = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', output).strip()
    if cli == 'codex':
        signed_in = bool(re.search(r'^Logged in using\b', plain, re.M | re.I))
        signed_out = bool(re.search(r'^Not logged in\.?$', plain, re.M | re.I))
        if signed_in and signed_out:
            return 'unknown'
        if returncode == 0 and signed_in:
            return 'reported_signed_in'
        if returncode == 1 and signed_out:
            return 'login_required'
    elif cli == 'agy':
        status = plain.casefold().rstrip('.')
        signed_in = ('logged in', 'signed in', 'authenticated')
        signed_out = ('not logged in', 'logged out', 'signed out', 'not authenticated')
        if returncode == 0 and (not status or status in signed_in):
            return 'reported_signed_in'
        if returncode == 1 and status in signed_out:
            return 'login_required'
    elif cli == 'hermes' and returncode == 0:
        # Match only the provider's status line; discard account/detail lines.
        signed_in = bool(re.search(r'^' + re.escape(provider) + r': logged in$', plain, re.M))
        signed_out = bool(re.search(r'^' + re.escape(provider) + r': logged out$', plain, re.M))
        if signed_in and signed_out:
            return 'unknown'
        if signed_in:
            return 'reported_signed_in'
        if signed_out:
            return 'login_required'
    return 'unknown'


def group_exists(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def cleanup_group(proc):
    """Clean only this probe's session, including descendants retaining output FDs."""
    try:
        proc.poll()
        for sig, grace in ((signal.SIGTERM, TERM_GRACE), (signal.SIGKILL, KILL_GRACE)):
            if not group_exists(proc.pid):
                return True
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                pass
            until = time.monotonic() + grace
            while time.monotonic() < until:
                proc.poll()
                if not group_exists(proc.pid):
                    return True
                time.sleep(.02)
        proc.poll()
        return not group_exists(proc.pid)
    except OSError:
        return False


def probe(command):
    """Return (exit code, private output, reason, helper exit), without inference."""
    cancelled = [0]
    def on_signal(signum, _frame):
        cancelled[0] = signum
    previous = {sig: signal.signal(sig, on_signal) for sig in (signal.SIGINT, signal.SIGTERM)}
    proc = None
    cleanup_attempted = False
    try:
        # Anonymous owner-only files avoid inherited pipe EOF waits. Never persist them.
        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
            if cancelled[0]:
                return None, '', 'probe_cancelled', 128 + cancelled[0]
            try:
                proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                                        stderr=stderr, start_new_session=True)
            except subprocess.SubprocessError:
                return None, '', 'group_start_failed', 1
            except OSError as exc:
                if exc.errno == 1 and exc.filename is None:
                    return None, '', 'group_start_failed', 1
                return None, '', 'probe_unavailable', 0
            deadline = time.monotonic() + PROBE_TIMEOUT
            while proc.poll() is None and not cancelled[0] and time.monotonic() < deadline:
                time.sleep(.02)
            expired = proc.poll() is None and not cancelled[0]
            cleanup_attempted = True
            if not cleanup_group(proc):
                return None, '', 'cleanup_failed', 1
            if cancelled[0]:
                return None, '', 'probe_cancelled', 128 + cancelled[0]
            if expired:
                return None, '', 'probe_timed_out', 0
            stdout.seek(0)
            stderr.seek(0)
            return proc.returncode, (stdout.read(), stderr.read()), '', 0
    finally:
        if proc is not None and not cleanup_attempted:
            cleanup_group(proc)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', required=True, choices=('claude', 'codex', 'agy', 'hermes'))
    parser.add_argument('--executable', help='Use the same resolved CLI executable as the planned call')
    parser.add_argument('--profile', default='')
    parser.add_argument('--provider', default='')
    args = parser.parse_args(argv)
    if args.cli != 'hermes' and (args.profile or args.provider):
        parser.error('--profile/--provider apply only to Hermes')
    record = {'service': args.cli, 'status': 'unknown', 'model_access': 'unverified',
              'checked_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    if (args.profile and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', args.profile)
            or args.provider and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]*', args.provider)):
        record['reason'] = 'profile_or_provider_unresolved'
        print(json.dumps(record))
        return 0
    if args.cli == 'hermes':
        record.update(profile=args.profile, provider=args.provider)
        if not args.profile or not args.provider:
            record['reason'] = 'profile_or_provider_unresolved'
            print(json.dumps(record))
            return 0
    command = [args.executable or args.cli]
    command += {'claude': ['auth', 'status', '--json'], 'codex': ['login', 'status'],
                'agy': ['login', '--status'],
                'hermes': ['--profile', args.profile, 'auth', 'status', args.provider]}[args.cli]
    record['check'] = ' '.join([args.cli] + command[1:])
    code = 0
    try:
        returncode, private, reason, code = probe(command)
        if reason:
            record['reason'] = reason
        else:
            output = private[0].decode('utf-8')
            if args.cli != 'claude':
                output += '\n' + private[1].decode('utf-8')
            record['status'] = classify(args.cli, returncode, output, args.provider)
    except (OSError, UnicodeError):
        record['reason'] = 'probe_unavailable'
    print(json.dumps(record, ensure_ascii=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
