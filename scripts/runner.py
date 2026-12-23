#!/usr/bin/env python3
"""Call another AI CLI for a review or an implementation, or check that it is ready.

Use run-reviewer.sh and run-implementer.sh for calls, and `runner.py check` for setup.
There is no time limit on a model call. Only Codex confines an implementer. Processes that detach into
their own session are not cleaned up. Python 3.9+, standard library only.

Exit codes: 0 done / 2 bad input, nothing called / 3 files changed during a review
            4 call failed or empty answer / 5 access check failed
"""
import sys
if sys.version_info < (3, 9):
    sys.stderr.write('Python 3.9 or later is required.\n')
    sys.exit(4)

import argparse
import difflib
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
import urllib.request

CLIS = ('claude', 'codex', 'agy', 'hermes', 'opencode')
CODEX_APPS = tuple(root + '/ChatGPT.app/Contents/Resources/codex-cli/bin/codex'
                   for root in ('/Applications', os.path.expanduser('~/Applications')))
AGY_LIMIT = 65536
# --retry-capacity: a call that ends within QUICK seconds waits LONG before the next one, others SHORT.
QUICK, SHORT, LONG = 300, 60, 1800
AGY_NOTE = ('\n\nDo not run shell commands; they are refused here and end the answer early. Use file tools only. '
            'If a command is needed, name it in your answer.\n')
HERMES_NOTE = '\n\nThis is a read-only review. Do not create, edit, or delete any file.\n'
# Project config is off for an OpenCode review (its plugins run code), which also stops AGENTS.md from being sent.
OPENCODE_NOTE = '\n\nRead AGENTS.md at the project root first if it exists. The only shell commands allowed are: %s.\n'
# OpenCode agents defined for each call. A project's opencode.json can loosen the built-in plan agent, not these.
# Exact commands only. A pattern with * also matches quoted or escaped options (--out''put=...) and redirection.
GIT_READ = ('git diff', 'git diff --stat', 'git diff HEAD', 'git diff HEAD --stat', 'git diff --cached', 'git diff --cached --stat',
            'git status', 'git status --short', 'git log --oneline -20', 'git show HEAD', 'git show --stat HEAD')
OPENCODE_AGENTS = {
    'clp-review': {'mode': 'primary', 'description': 'cross-llm-pipeline read-only review', 'permission': dict(
        {'*': 'deny', 'external_directory': 'deny'}, **dict.fromkeys(('grep', 'glob', 'list'), 'allow'),
        # OpenCode asks before reading .env files by default; a plain allow would drop that. grep skips git-ignored files.
        read={'*': 'allow', '*.env': 'deny', '*.env.*': 'deny', '*.env.example': 'allow'},
        shell=dict({'*': 'deny'}, **dict.fromkeys(GIT_READ, 'allow')))},
    'clp-implement': {'mode': 'primary', 'description': 'cross-llm-pipeline implementation',
                      'permission': dict.fromkeys(('external_directory', 'subagent', 'question'), 'deny')}}
SECRET = re.compile(r'sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
                    r'|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}')
KEY_BLOCK = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
VERSION = re.compile(r'\d+(?:\.\d+)+')
BAD_JSON = (ValueError, KeyError, TypeError, AttributeError)
OPENCODE_RELEASES = 'https://api.github.com/repos/anomalyco/opencode/releases/latest'


class Stop(Exception):
    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


# ---- Running a command

class Cancel:
    """Remember a signal instead of raising, so cleanup cannot be interrupted."""
    reason = ''
    finishing = False  # the model call is over; only comparing and saving are left

    def listen(self):
        def remember(number, _):
            self.reason = 'cancelled by ' + signal.Signals(number).name
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            if s != signal.SIGHUP or signal.getsignal(s) != signal.SIG_IGN:  # respect nohup
                signal.signal(s, remember)


CANCEL = Cancel()


def stop_group(proc):
    """End every process left in the command's group. Returns False if one may remain."""
    def alive():
        proc.poll()
        try:
            os.killpg(proc.pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # macOS says this while a process is being reaped

    for number, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        if not alive():
            return True
        try:
            os.killpg(proc.pid, number)
        except (ProcessLookupError, PermissionError):
            pass
        until = time.monotonic() + wait
        while alive() and time.monotonic() < until:
            time.sleep(.05)
    return not alive()


def execute(cmd, stdin=b'', limit=None, cancellable=True, **kw):
    """Run a command, then end whatever it left behind. Returns (failure reason or '', stdout, end of stderr)."""
    # Unnamed files: a called agent can write to the temporary folder but cannot find these.
    with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        given.write(stdin)
        given.seek(0)
        if cancellable and CANCEL.reason:
            return CANCEL.reason, b'', b''
        try:
            proc = subprocess.Popen(cmd, stdin=given, stdout=out, stderr=err, start_new_session=True, **kw)
        except OSError as exc:
            return 'could not start: ' + type(exc).__name__, b'', b''
        until = time.monotonic() + limit if limit else float('inf')
        finished = False
        try:
            while not finished and time.monotonic() < until and not (cancellable and CANCEL.reason):
                try:
                    finished = proc.wait(.1) is not None
                except subprocess.TimeoutExpired:
                    pass
        finally:
            clean = stop_group(proc)
        out.seek(0)
        err.seek(max(0, err.seek(0, os.SEEK_END) - 8000))
        answer, error = out.read(), err.read()
    if cancellable and CANCEL.reason:  # read after cleanup, which can take a while
        reason = CANCEL.reason
    elif not finished:
        reason = 'no answer in %d seconds' % limit
    elif proc.returncode:
        reason = 'exit code %d' % proc.returncode
    else:
        reason = ''
    if not clean:
        reason += (', and ' if reason else '') + 'some processes may still be running'
    return reason, answer, error


def query(cmd, **kw):
    """Run a status command that does not call a model. Returns (succeeded, stdout or '' if it failed, all text)."""
    reason, out, err = execute(cmd, limit=60, **kw)
    if CANCEL.reason:  # otherwise a cancelled question would look like the answer "no"
        raise Stop(CANCEL.reason, 4)
    out = out.decode('utf-8', 'replace')
    return not reason, '' if reason else out, out + '\n' + err.decode('utf-8', 'replace')


# ---- Choosing and checking a CLI

def version_of(path):
    found = VERSION.search(query([path, '--version'])[1])
    return found.group() if found else ''


def version_key(version):
    return tuple(int(x) for x in version.split('.')) if version else ()


def find_cli(cli):
    """Return (path, version). For Codex, the newer of the terminal and the ChatGPT app copy."""
    paths = [shutil.which(cli)] + (list(CODEX_APPS) if cli == 'codex' else [])
    found = [(p, version_of(p)) for p in paths if p and os.access(p, os.X_OK)]
    if not found:
        raise Stop(cli + ' is not installed', 4)
    return max(found, key=lambda x: version_key(x[1]))  # the first one wins a tie


def hermes_fallback(path, profile):
    """The models Hermes switches to by itself when the chosen one fails. No option turns this off for one call."""
    said = query([path, '--profile', profile, 'fallback', 'list'])[1]
    return re.findall(r'(?m)^\s+\d+\.\s+(.+?)\s*$', said) or ([] if 'No fallback providers' in said else ['unknown'])


def opencode_models():
    """{model: (reasoning levels, description)} from OpenCode's model cache, {} if unreadable.
    OpenCode ignores an unknown reasoning level silently, so calls check it here."""
    try:
        with open(os.path.expanduser('~/.cache/opencode/models.json'), encoding='utf-8') as f:
            data = json.load(f)
        return {p + '/' + m: ([str(v) for o in info.get('reasoning_options') or [] if o.get('type') == 'effort' and isinstance(o.get('values'), list) for v in o['values']],
                              str(info.get('description') or ''))
                for p, about in data.items() for m, info in about['models'].items()}
    except (OSError,) + BAD_JSON:
        return {}


def check(cli, profile):
    """Print readiness as JSON without calling a model. Account details are left out."""
    info = {'cli': cli, 'installed': False}
    try:
        path, version = find_cli(cli)
    except Stop:
        print(json.dumps(info))
        return 4
    info.update(installed=True, path=path, version=version or 'unknown', login='unknown', update='unknown', models=[])

    def login(args, yes, no):
        ok, _, said = query([path] + (['--profile', profile] if profile else []) + args)
        info['login'] = ('required' if re.search('(?mi)^' + no, said) else
                         'ok' if ok and re.search('(?mi)^' + yes, said) else 'unknown')

    if cli == 'codex':
        login(['login', 'status'], 'logged in', 'not logged in')
        try:
            latest = json.loads(query([path, 'doctor', '--json'])[1])['checks']['updates.status']['details']['latest version']
            if latest and version:
                info['update'] = latest if version_key(latest) > version_key(version) else 'none'
        except BAD_JSON:
            pass
        try:
            info['models'] = [{'id': m['slug'], 'about': m.get('description') or '',
                               'reasoning': [x['effort'] for x in m.get('supported_reasoning_levels', [])]}
                              for m in json.loads(query([path, 'debug', 'models'])[1])['models']
                              if m.get('visibility') == 'list']
        except BAD_JSON:
            pass
    elif cli == 'claude':
        login(['auth', 'status'], r'.*"loggedIn":\s*true', r'.*"loggedIn":\s*false')
    elif cli == 'agy':
        login(['login', '--status'], 'signed in as', 'not (signed|logged) in')
        info['models'] = [dict(zip(('id', 'about'), line.split('\t', 1)))
                          for line in query([path, 'models'])[1].splitlines() if re.match(r'[\w.-]+\t', line)]
    elif cli == 'opencode':
        quiet = dict(os.environ, OPENCODE_DISABLE_PROJECT_CONFIG='1')  # a project's plugins would run code
        said = query([path, 'auth', 'list', '--standalone'], env=quiet)
        # A provider line: name, then columns, then "stored". Not a summary such as "No credentials stored".
        stored = re.search(r'(?mi)^(?!\W*(?:no|0)\b)\W*\w.*?\S {2,}.*\bstored\s*$', said[1])
        none = re.search(r'(?mi)^\W*(?:no|0)\b.*credential', said[1])
        read = said[0] and bool(stored or none)  # output in a form not recognised counts as unread
        info['login'] = 'ok' if stored else 'required' if read else 'unknown'
        # Show OpenCode's own picks: the Go plan's models if its key is stored, otherwise Zen's (free without a key).
        go = bool(re.search(r'(?mi)^\W*OpenCode Go\b.*\bstored\s*$', said[1]))
        info['opencode_go'] = 'key stored' if go else 'no key' if read else 'unknown'
        shown = ('opencode-go/',) if go else ('opencode/',) if read else ('opencode-go/', 'opencode/')
        known, info['more'] = opencode_models(), {}
        for m in query([path, 'models', '--standalone'], env=quiet)[1].split():
            if '/' not in m:
                continue
            if not m.startswith(shown):
                info['more'][m.split('/')[0]] = info['more'].get(m.split('/')[0], 0) + 1
                continue
            levels, about = known.get(m, ([], ''))
            info['models'].append(dict({'id': m, 'about': about}, **({'reasoning': levels} if levels else {})))
        info['fallback'] = []
        try:  # OpenCode has no command that only checks for updates
            req = urllib.request.Request(OPENCODE_RELEASES, headers={'User-Agent': 'cross-llm-pipeline'})
            with urllib.request.urlopen(req, timeout=15) as r:
                latest = VERSION.search(str(json.loads(r.read(1 << 20)).get('tag_name') or ''))
            if latest and version:
                info['update'] = latest.group() if version_key(latest.group()) > version_key(version) else 'none'
        except (OSError, http.client.HTTPException) + BAD_JSON:
            pass
    else:
        model = re.search(r'^Model:\s+(\S+) \((.+)\)\s*$', query([path, 'profile', 'show', profile])[1], re.M)
        if model:
            info['models'] = [{'id': model[1], 'about': "this profile's model, from " + model[2]}]
            provider = re.escape(model[2])
            # Hermes succeeds even when logged out, so the words matter.
            login(['auth', 'status', model[2]], provider + ': logged in', provider + ': logged out')
        info['fallback'] = hermes_fallback(path, profile)
        said = query([path, 'update', '--check'])[1]
        newer = re.search(r'available\b.*?(\d+(?:\.\d+)+)', said)
        info['update'] = 'none' if re.search('up to date', said, re.I) else newer[1] if newer else 'unknown'
    print(EMAIL.sub('<email>', json.dumps(info, ensure_ascii=False, indent=1)))
    return 0


# ---- Git state

def git(root, *args, optional=False):
    # After the model call this must run even if cancelled, to compare the result. The limit keeps it from hanging.
    reason, out, _ = execute(['git', '-c', 'core.fsmonitor=false', '-C', str(root), *args], limit=120, cancellable=not CANCEL.finishing,
                             env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
    if reason and not (optional and reason == 'exit code 1'):
        raise Stop('git %s failed: %s' % (args[0], reason), 4 if CANCEL.reason else 2)
    return os.fsdecode(out)  # keeps names that are not valid UTF-8 distinct


def git_path(root, *args):
    return Path(os.path.realpath(Path(root) / git(root, 'rev-parse', *args)[:-1]))


def git_dirs(root):
    """Where git keeps this working tree's data. A linked worktree has a folder of its own and a shared one."""
    return sorted({git_path(root, '--absolute-git-dir'), git_path(root, '--git-common-dir')})


def fingerprint(value):
    return hashlib.sha256(os.fsencode(value)).hexdigest()


def digest(path):
    """Fingerprint one path without following a link."""
    try:
        if path.is_symlink():
            return 'link ' + os.readlink(path)
        if not path.is_file():
            return 'folder' if path.is_dir() else 'missing'
        h = hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        return h.hexdigest() + (' executable' if os.access(path, os.X_OK) else '')
    except OSError as exc:
        return 'unreadable ' + type(exc).__name__


def work_state(root):
    """What a read-only reviewer must leave alone. Ignored files and files outside the repository are not covered."""
    diff = ('diff', '--binary', '--no-ext-diff', '--no-textconv')
    state = {'HEAD': git(root, 'rev-parse', '--verify', '-q', 'HEAD', optional=True).strip(),
             'branch': git(root, 'symbolic-ref', '-q', 'HEAD', optional=True).strip(),
             'status': git(root, 'status', '--porcelain=v1', '-uall').splitlines(),
             'unstaged': fingerprint(git(root, *diff)), 'staged': fingerprint(git(root, *diff, '--cached'))}
    for name in filter(None, git(root, 'ls-files', '-z', '--others', '--exclude-standard').split('\0')):
        state['untracked ' + name] = digest(root / name)
    return state


# Reviews by these CLIs cannot write files, so with --target a change outside the target came from someone else.
WRITE_BLOCKED = ('codex', 'opencode')


def target_paths(values, root):
    """Repository-relative pathspecs for --target. Each must name something git sees: tracked, untracked and not
    ignored, or in HEAD (so a deleted file can be a target). A link inside the repository is watched as itself, and so
    is what it points to, if that is inside the repository too."""
    head = git(root, 'rev-parse', '--verify', '-q', 'HEAD', optional=True).strip()

    def rel_of(path):
        rel = os.path.relpath(path, root)
        return None if rel == '..' or rel.startswith('..' + os.sep) else rel

    out = []
    for value in values:
        if not value or '..' in Path(value).parts:
            raise Stop('--target must be a file or folder inside this repository, without "..": ' + value)
        path = Path(os.path.abspath(value))
        rel = '.' if os.path.lexists(path) and os.path.samefile(path, root) else \
            rel_of(Path(os.path.realpath(path.parent)) / path.name)
        if rel is None:
            raise Stop('--target must be a file or folder inside this repository: ' + value)
        found = [rel]
        part = Path(os.path.abspath(value)).parent  # links on the way: retargeting one changes what is under review
        while part != part.parent and part.is_relative_to(path.anchor) and not (part.exists() and os.path.samefile(part, root)):
            if part.is_symlink():
                found.append(rel_of(Path(os.path.realpath(part.parent)) / part.name))
            part = part.parent
        if os.path.islink(root / rel):
            found.append(rel_of(Path(os.path.realpath(root / rel))))
        for item in filter(None, found):
            spec = ':(top,literal)' + ('' if item == '.' else item)
            if item == rel and not (git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', spec)
                                    or head and git(root, 'ls-tree', '-r', '-z', '--name-only', head, '--', spec)):
                raise Stop('--target matches nothing git sees (ignored, inside a submodule, or a different letter case?): '
                           + value)
            out.append(spec)
    return list(dict.fromkeys(out))


def target_state(root, targets):
    """The files under --target in the working tree, the index and HEAD, and submodules among them in full."""
    head = git(root, 'rev-parse', '--verify', '-q', 'HEAD', optional=True).strip()
    index = git(root, 'ls-files', '-z', '-s', '--', *targets)
    state = {'HEAD': fingerprint(git(root, 'ls-tree', '-r', '-z', head, '--', *targets) if head else ''),
             'index': fingerprint(index),
             'status': git(root, 'status', '--porcelain=v1', '-uall', '--ignore-submodules=none', '--', *targets).splitlines()}
    for name in filter(None, git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', *targets).split('\0')):
        state['file ' + name] = digest(root / name)
    for entry in filter(None, index.split('\0')):  # a submodule's own files: its status line alone says only "changed"
        mode, name = entry.split(' ', 1)[0], entry.split('\t', 1)[1]
        if mode == '160000' and (root / name / '.git').exists():
            state['submodule ' + name] = work_state(root / name)
    return state


def changes(before, after):
    lines = [json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True).splitlines() for x in (before, after)]
    return '\n'.join(difflib.unified_diff(*lines, 'before', 'after', lineterm='', n=0))


# ---- Access for a Codex implementer

def within(path, folder):
    """True if path is folder or inside it. Compares files, so letter case and links do not matter."""
    return any(os.path.samefile(p, folder) for p in (path, *path.parents))


def writable(values, root, dirs):
    out = []
    for value in values:
        path = os.path.expanduser(value) if value.startswith('~/') else value
        if not os.path.isabs(path) or not os.path.isdir(path):
            raise Stop('--writable-path must be an existing folder, absolute or starting with ~/: ' + value)
        path = Path(os.path.realpath(path))
        if any(within(keep, path) for keep in (Path(os.path.realpath(Path.home())), root, *dirs)):
            raise Stop('--writable-path is too broad: it holds the home folder, this repository, or its git data: ' + value)
        if any(within(path, d) for d in dirs):
            raise Stop('Git data can only be opened with --git-write: ' + value)
        out.append(str(path))
    return out


def preflight(codex, root, dirs, access, roots, a):
    """Try the access in the sandbox the call will use. No model is called."""
    def sandbox(*cmd):
        return query([codex, 'sandbox', '-c', 'sandbox_mode="workspace-write"', *access, *cmd], cwd=root)

    def write(folder):
        """True if writing worked, False if it was refused, None if the test itself did not run."""
        probe = ('if f="$(LC_ALL=C mktemp "$1/.clp-probe.XXXXXX" 2>&1)"; then rm -f "$f" && echo wrote; else case "$f" in '
                 '*"not permitted"*|*"ermission denied"*|*"ead-only file system"*) echo refused;; *) echo failed;; esac; fi')
        said = sandbox('bash', '-c', probe, '_', str(folder))[1].split()
        return True if said == ['wrote'] else False if said == ['refused'] else None

    ok = True

    def report(good, what):
        nonlocal ok
        ok = ok and good
        print(('  ok      ' if good else '  FAILED  ') + what)

    for folder in [root, *roots]:
        report(write(folder) is True, 'write: %s' % folder)
    if not a.git_write:
        for d in dirs:
            report(write(d) is False, 'git data is closed: %s' % d)
    print('  note    network: ' + ('open, including the internet' if a.network else 'closed'))
    for target in a.probe_tcp:
        report(sandbox('perl', '-MIO::Socket::INET', '-e',
                       'alarm 5; exit(IO::Socket::INET->new(PeerAddr=>$ARGV[0]) ? 0 : 1)', target)[0], 'connect: ' + target)
    if not ok:
        raise Stop('Access check failed; the implementation was not started', 5)


# ---- Antigravity read permission

def read_rules(values, root):
    """Folders and files Antigravity may read: the repository root and each --read-path, as real paths.
    Run without a screen, it cannot ask and refuses anything else outside the working folder."""
    paths = [os.path.realpath(root)]
    for value in values:
        path = os.path.expanduser(value)
        if not value or not os.path.exists(path):
            raise Stop('--read-path must be an existing file or folder: ' + value)
        paths.append(os.path.realpath(path))
    bad = [p for p in paths if re.search(r'[()\n\r]', p)]
    if bad:
        raise Stop('Antigravity cannot allow a path with parentheses or a line break: ' + bad[0])
    return list(dict.fromkeys(paths))


def refused(cli, error):
    """Antigravity ends with no answer when it refused a tool it could not ask about."""
    tool = re.search(r'required the "([\w.-]+)" permission[^\n]*auto-denied', error.decode('utf-8', 'replace'))
    if cli != 'agy' or not tool:
        return ''
    if tool.group(1) == 'read_file':
        return ('read permission refused: Antigravity was not allowed to read a path outside the repository. '
                'If the path is needed, add --read-path after the user approves')
    return 'permission refused for %s: Antigravity cannot ask for it without a screen' % tool.group(1)


# ---- One model call

def read_prompt(path, cli, review):
    if not os.path.isfile(path):
        raise Stop('The prompt file is missing or not a regular file: ' + path)
    try:
        prompt = Path(path).read_bytes().decode('utf-8')
    except (OSError, UnicodeError) as exc:
        raise Stop('Cannot read the prompt file as UTF-8 (%s)' % type(exc).__name__)
    if not prompt.strip() or '\0' in prompt:
        raise Stop('The prompt is empty or contains a NUL byte')
    if SECRET.search(prompt):
        raise Stop('The prompt seems to contain a secret. Remove it and try again')
    if cli == 'hermes' and review:
        prompt += HERMES_NOTE
    if cli == 'opencode' and review:
        prompt += OPENCODE_NOTE % ', '.join('`%s`' % c for c in GIT_READ)
    if cli == 'agy':
        prompt += AGY_NOTE
        if len(prompt.encode()) > AGY_LIMIT:
            raise Stop('Antigravity accepts prompts up to 64 KB. Split the scope instead of cutting the text')
    return prompt


def output_path(value, prompt_file, dirs):
    folder, name = os.path.split(value)
    out = Path(os.path.realpath(folder or '.')) / name  # follows links before "..", as the system does
    if name.lower() in ('', '.git') or out.is_symlink() or (out.exists() and (not out.is_file() or os.path.samefile(out, prompt_file))):
        raise Stop('--out must be a new or regular file, not a link, a folder, .git, or the prompt itself')
    existing = next(p for p in out.parents if p.exists())
    if any(within(existing, d) for d in dirs):
        raise Stop('--out must not be inside git data')
    return out


def command(a, path, prompt, access):
    """Build the CLI arguments. The prompt goes through stdin where the CLI allows it."""
    review = a.role == 'review'
    model = ['-m' if a.cli == 'codex' else '--model', a.model]
    if a.cli == 'codex':
        cmd = [path, 'exec', '--sandbox', 'read-only' if review else 'workspace-write']
        cmd += ([] if review else ['-c', 'approval_policy="never"']) + access
        cmd += model + (['-c', 'model_reasoning_effort=' + a.reasoning] if a.reasoning else []) + ['-']
    elif a.cli == 'hermes':
        cmd = [path, '--profile', a.profile] + model + (['--reasoning', a.reasoning] if a.reasoning else [])
        cmd += ['chat', '--oneshot', '-Q', '--query-file', '-']
        # Hermes has no read-only mode. Its file tools also write, but this leaves out the shell and MCP. Do not use
        # HERMES_WRITE_SAFE_ROOT: tools run in the profile's shared gateway, which keeps the value it started with.
        cmd += ['-t', 'file'] if review else []
    elif a.cli == 'opencode':
        # --standalone: a private server, so the permissions and CROSS_LLM_PIPELINE_DEPTH reach the tools.
        cmd = [path, 'run', '--standalone', '--archived', '--agent', 'clp-review' if review else 'clp-implement',
               '--model', a.model + ('#' + a.reasoning if a.reasoning else '')]
    else:
        if a.cli == 'claude':
            cmd = [path, '--permission-mode', 'plan' if review else 'acceptEdits']
        else:
            cmd = [path, '--mode', *(['plan', '--sandbox'] if review else ['accept-edits']), '--print-timeout', '0']
        if a.cli == 'agy':  # replaces, not extends, the allow list in agy's global settings (measured with agy 1.6.1)
            cmd += ['--settings', json.dumps({'permissions': {'allow': ['read_file(%s)' % p for p in a.read_rules]}}, ensure_ascii=False)]
        cmd += model + (['--effort', a.reasoning] if a.reasoning else []) + ['-p']
        if a.cli == 'agy':
            return cmd + [prompt], b''
    return cmd, prompt.encode()


def at_capacity(cli, reason, error):
    """True if Codex gave up because the model is full. Only its closing lines count: earlier ones can quote files."""
    end = re.search(r'(?:^|\n)ERROR: [^\n]*model is at capacity[^\n]*(?:\ntokens used\n[\d,.]+)?\s*$', error.decode('utf-8', 'replace'))
    return bool(cli == 'codex' and end and re.fullmatch(r'exit code \d+', reason))


def call_model(a, cmd, stdin, unchanged, **kw):
    """Call once, or up to --retry-capacity times while the model is full. Returns execute()'s result and the number of calls."""
    calls = quick = 0
    while True:
        calls, started = calls + 1, time.monotonic()
        reason, answer, error = execute(cmd, stdin, **kw)
        if not at_capacity(a.cli, reason, error):
            return reason, answer, error, calls
        reason = 'the model is at capacity, called %d time(s)' % calls
        quick = quick + 1 if time.monotonic() - started < QUICK else 0
        if calls >= a.retry_capacity or quick == 3 or not unchanged():
            return reason, answer, error, calls
        wait = LONG if quick else SHORT
        print('The model is at capacity (call %d of %d). Calling again in %d seconds.' % (calls, a.retry_capacity, wait), flush=True)
        until = time.monotonic() + wait
        while time.monotonic() < until and not CANCEL.reason:
            time.sleep(.1)
        if CANCEL.reason:
            return CANCEL.reason, answer, error, calls


def call(a):
    review = a.role == 'review'
    if os.environ.get('CROSS_LLM_PIPELINE_DEPTH'):
        raise Stop('A called agent must not call another one')
    if a.read_path and a.cli != 'agy':
        raise Stop('--read-path works with Antigravity only')
    in_git = query(['git', 'rev-parse', '--is-inside-work-tree'])[0]
    root, dirs = (git_path('.', '--show-toplevel'), git_dirs('.')) if in_git else (Path.cwd(), [])
    access, roots = [], []
    if review:
        if not in_git and not a.allow_no_git:
            raise Stop('Not a git repository, so changes cannot be detected. Use --allow-no-git only if the user agrees')
        access = [] if in_git else ['--skip-git-repo-check']
        if a.target and a.cli not in WRITE_BLOCKED:
            raise Stop('--target works only with %s, whose reviews cannot write files' % ' and '.join(WRITE_BLOCKED))
        if a.target and not in_git:
            raise Stop('--target needs a git repository')
    else:
        if a.cli != 'codex' and (a.network or a.git_write or a.writable_path or a.probe_tcp or a.check):
            raise Stop('Access options and --check work with Codex only')
        if a.probe_tcp and not a.network:
            raise Stop('--probe-tcp needs --network')
        if not all(re.fullmatch(r'[\w.\[][\w.:\[\]-]*:\d+', x) and 0 < int(x.rsplit(':', 1)[1]) < 65536 for x in a.probe_tcp):
            raise Stop('--probe-tcp must look like host:port')
        if not in_git:
            raise Stop('Implementation needs a git repository')
        roots = writable(a.writable_path, root, dirs) + ([str(d) for d in dirs] if a.git_write else [])
        access = ['-c', 'sandbox_workspace_write.network_access=' + ('true' if a.network else 'false'),
                  '-c', 'sandbox_workspace_write.writable_roots=' + json.dumps(roots, ensure_ascii=False)]
        if a.check:
            preflight(find_cli(a.cli)[0], root, dirs, access, roots, a)
            return 0
    if not (a.model and a.prompt_file and a.out):
        raise Stop('--model, --prompt-file and --out are required')
    if a.retry_capacity < 1 or (a.retry_capacity > 1 and a.cli != 'codex'):
        raise Stop('--retry-capacity is the most calls to make, 1 or more, and works with Codex only')
    if a.cli == 'opencode' and '#' in a.model:  # OpenCode's own form: model#level
        if a.reasoning:
            raise Stop('Give the reasoning level once, in --reasoning or after # in --model')
        a.model, a.reasoning = a.model.split('#', 1)
        if not (a.model and a.reasoning):
            raise Stop('--model must look like provider/model or provider/model#level')
    if a.cli == 'opencode' and a.reasoning:
        levels = opencode_models().get(a.model, (None,))[0]
        if levels is None:
            raise Stop('Cannot check the reasoning levels of %s in OpenCode\'s model cache; leave out --reasoning' % a.model)
        if a.reasoning not in levels:
            raise Stop('%s takes --reasoning %s' % (a.model, ' or '.join(levels) if levels else 'nothing'))
    a.read_rules = read_rules(a.read_path, root)
    targets = target_paths(a.target, root) if review and a.target else []
    prompt = read_prompt(a.prompt_file, a.cli, review)
    out = output_path(a.out, a.prompt_file, dirs)
    others = hermes_fallback(find_cli('hermes')[0], a.profile) if a.cli == 'hermes' else []
    if others and not a.allow_fallback:
        raise Stop('If the model fails, this Hermes profile switches by itself to: %s. '
                   'Use --allow-fallback only if the user agrees' % ', '.join(others))
    if a.dry_run:
        cmd = command(a, find_cli(a.cli)[0], prompt, access)[0]
        print(json.dumps(cmd[:-1] + ['<prompt>'] if a.cli == 'agy' else cmd, ensure_ascii=False))
        return 0
    meta = {'role': a.role, 'cli': a.cli, 'version': '', 'profile': a.profile, 'model': a.model, 'reasoning': a.reasoning}
    if others:
        meta['fallback'] = others  # the answer may come from one of these
    if a.cli == 'codex' and not review:
        meta.update(network=a.network, git_write=a.git_write, writable=a.writable_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    folder = os.open(out.parent, os.O_RDONLY | os.O_DIRECTORY)  # held open in case the path is swapped during the call

    def save(code, body):
        header = json.dumps(dict(meta, exit=code), ensure_ascii=False).replace('--', '\\u002d\\u002d')
        name = '.clp-%d' % os.getpid()
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=folder)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', errors='backslashreplace') as f:
                f.write('<!-- cross-llm-pipeline: %s -->\n\n%s\n' % (header, body.rstrip()))
            os.replace(name, out.name, src_dir_fd=folder, dst_dir_fd=folder)
        except OSError:
            os.unlink(name, dir_fd=folder)
            raise
        if not os.path.samestat(os.stat(out.parent), os.fstat(folder)):
            raise OSError('the output folder was replaced during the call')

    def watch():  # only a reviewer must leave the files alone
        return {} if not (review and in_git) else target_state(root, targets) if targets else work_state(root)

    try:
        path, meta['version'] = find_cli(a.cli)
        cmd, stdin = command(a, path, prompt, access)
        if a.cli == 'codex' and not review:
            preflight(path, root, dirs, access, roots, a)
        save(None, 'Status: running')  # so that an interrupted run cannot leave an old answer behind
        before = watch()
        whole = work_state(root) if targets else None
    except Stop as exc:
        save(exc.code, 'Status: unavailable, not started (%s)' % exc)
        raise

    def unchanged():
        try:
            return watch() == before
        except (Stop, OSError):
            return False  # the check after the call reports it

    env = dict(os.environ, CROSS_LLM_PIPELINE_DEPTH='1', GIT_OPTIONAL_LOCKS='0')
    env.pop('HERMES_KANBAN_TASK', None)  # it would add tools to a reviewer
    if review:  # git commands a reviewer runs neither start the repository's file monitor program nor fetch missing objects
        n = env.get('GIT_CONFIG_COUNT', '0')
        n = int(n) if n.isdigit() else 0
        env.update({'GIT_CONFIG_COUNT': str(n + 1), 'GIT_CONFIG_KEY_%d' % n: 'core.fsmonitor', 'GIT_CONFIG_VALUE_%d' % n: 'false'},
                   GIT_NO_LAZY_FETCH='1')
        if env.get('GIT_CONFIG_PARAMETERS'):  # inherited -c settings come before the pairs above
            env['GIT_CONFIG_PARAMETERS'] += " 'core.fsmonitor'='false'"
    if a.cli == 'opencode' and review:
        env['OPENCODE_DISABLE_PROJECT_CONFIG'] = '1'
    if a.cli == 'opencode':
        try:
            given = json.loads(env.get('OPENCODE_CONFIG_CONTENT') or '{}')
        except ValueError:
            given = {}
        given = given if isinstance(given, dict) else {}
        agents = given.get('agent')
        given['agent'] = dict(agents if isinstance(agents, dict) else {}, **OPENCODE_AGENTS)
        if isinstance(given.get('agents'), dict):  # the newer spelling must not redefine these agents either
            given['agents'] = {k: v for k, v in given['agents'].items() if k not in OPENCODE_AGENTS}
        env['OPENCODE_CONFIG_CONTENT'] = json.dumps(given)
    try:
        reason, answer, error, meta['calls'] = call_model(a, cmd, stdin, unchanged, env=env, cwd=None if review else root)
    except OSError as exc:
        reason, answer, error = 'could not read the answer: %s' % exc, b'', b''
    CANCEL.finishing = True
    what = 'Files changed during a read-only review' + (' in --target' if targets else '')
    outside = ''
    try:
        diff = changes(before, watch())
        if whole is not None and not diff:
            outside = changes(whole, work_state(root))
    except (Stop, OSError) as exc:
        what, diff = 'Could not check for changes afterwards', str(exc)
    reason = reason or CANCEL.reason or ('' if answer.strip() else refused(a.cli, error) or 'empty answer')
    body, code = answer.decode('utf-8', 'replace'), 0
    if reason:
        parts = (('stderr', error.decode('utf-8', 'replace')), ('stdout', body))
        code = 4
        body = 'Status: unavailable (%s)%s\n' % (reason, '' if review else '. Some changes may remain in the working folder')
        for name, part in parts:
            if part.strip():
                part = EMAIL.sub('<email>', SECRET.sub('<secret>', KEY_BLOCK.sub('<secret>', part)))  # before cutting, so no key is cut short
                body += '\nLast %s lines:\n\n```\n%s\n```\n' % (name, '\n'.join(part[-8000:].splitlines()[-40:]))
    if diff:
        code = 3
        body = 'Status: stopped. %s. Do not revert; show the user.\n\n```diff\n%s\n```\n\n%s' % (what, diff[:8000], body)
        print(diff, file=sys.stderr)
    elif outside:
        note = 'Files outside --target changed during the review. The reviewer cannot write, so someone else changed them'
        body = 'Note: %s.\n\n```diff\n%s\n```\n\n%s' % (note, outside[:8000], body)
        print('Note: %s:\n%s' % (note, outside), file=sys.stderr)
    try:
        save(code, body)
    except OSError as exc:
        print('Could not save the result: %s' % exc, file=sys.stderr)
        code, reason = code or 4, reason or 'result not saved'
    print('%s: %s' % ('Done' if code == 0 else 'STOPPED. ' + what if code == 3 else 'Failed, ' + reason, out))
    return code


def main(argv=None):
    CANCEL.listen()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors='backslashreplace')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='role', required=True)
    for role in ('check', 'review', 'implement', 'snapshot'):
        s = sub.add_parser(role, allow_abbrev=False)
        if role == 'snapshot':
            continue
        s.add_argument('--cli', choices=CLIS, required=True)
        s.add_argument('--profile', default='', help='Hermes profile')
        if role == 'check':
            continue
        for name in ('model', 'reasoning', 'prompt-file', 'out'):
            s.add_argument('--' + name, default='')
        s.add_argument('--retry-capacity', type=int, default=1, metavar='CALLS',
                       help='Codex: call again while the model is at capacity, up to this many calls in all')
        s.add_argument('--allow-fallback', action='store_true', help='Hermes: accept its own fallback models')
        s.add_argument('--dry-run', action='store_true', help='print the command only')
        s.add_argument('--read-path', action='append', default=[], metavar='PATH',
                       help='Antigravity: also allow reading this file or folder outside the repository')
        if role == 'review':
            s.add_argument('--allow-no-git', action='store_true')
            s.add_argument('--target', action='append', default=[], metavar='PATH',
                           help='Codex, OpenCode: stop only if these files change; note other changes')
        else:
            for name in ('network', 'git-write', 'check'):
                s.add_argument('--' + name, action='store_true')
            for name in ('writable-path', 'probe-tcp'):
                s.add_argument('--' + name, action='append', default=[])
    a = p.parse_args(argv)
    try:
        if a.role == 'snapshot':
            print(json.dumps(work_state(git_path('.', '--show-toplevel')), ensure_ascii=False, indent=1))
            return 4 if CANCEL.reason else 0
        if a.profile and a.cli != 'hermes':
            raise Stop('--profile is for Hermes only')
        if a.cli == 'hermes':
            a.profile = a.profile or 'default'  # not whichever profile happens to be active
        if a.role == 'check':
            return check(a.cli, a.profile) or (4 if CANCEL.reason else 0)
        return call(a)
    except (Stop, OSError) as exc:
        sys.stdout.flush()
        print(str(exc), file=sys.stderr)
        return exc.code if isinstance(exc, Stop) else 4


if __name__ == '__main__':
    sys.exit(main())
