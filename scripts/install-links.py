#!/usr/bin/env python3
"""Install one real skill directory and link selected hosts to it.

No CLI/model calls or configuration edits. Release files are copied; installed
feedback is preserved. Preview is the default; replacements require backups.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import uuid

NAME = 'cross-llm-pipeline'
ASSETS = ('SKILL.md', 'README.md', 'README.ko.md', 'references', 'scripts', 'evals', 'assets')
MARKER = '.source.json'
FEEDBACK_TEMPLATE = '# <name> Skill Feedback Log\n\n## Feedback Entries\n'


def fail(message):
    raise ValueError(message)


def exists(p):
    return p.exists() or p.is_symlink()


def safe_parents(p):
    for parent in p.parents:
        if parent.is_symlink():
            fail('Refusing a symlink parent: ' + str(parent))
        if parent.exists() and not parent.is_dir():
            fail('Parent is not a directory: ' + str(parent))


def load_yaml(p):
    try:
        import yaml
    except ImportError as exc:
        fail('Hermes registry and loader checks require PyYAML')
    if not p.is_file():
        fail('YAML file not found: ' + str(p))
    try:
        d = yaml.safe_load(p.read_text())
    except yaml.YAMLError as exc:
        fail('Invalid YAML: ' + str(p))
    if not isinstance(d, dict):
        fail('Expected a YAML map: ' + str(p))
    return d


def linked(p, target):
    # Compare the link destination, not the current endpoint of a symlink chain.
    return p.is_symlink() and Path(os.path.abspath(p.parent / os.readlink(p))) == Path(os.path.abspath(target))


def inventory(root):
    """Read only allowlisted payloads; never follow source/installed asset links."""
    files = {}
    def visit(path):
        if path.name in ('__pycache__', '.DS_Store') or path.suffix == '.pyc':
            return
        if path.is_symlink():
            fail('Payload must not contain symlinks: ' + str(path))
        if path.is_dir():
            for child in sorted(path.iterdir()):
                visit(child)
        elif path.is_file():
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            fail('Payload must contain only regular files/directories: ' + str(path))
    for name in ASSETS:
        if exists(root / name):
            visit(root / name)
    return files


def installation_state(entry, expected):
    if not exists(entry):
        return 'create'
    if entry.is_symlink() or not entry.is_dir() or (entry / MARKER).is_symlink():
        return 'conflict'
    try:
        marker = json.loads((entry / MARKER).read_text())
        actual = inventory(entry)
        if marker.get('format') != 2 or not isinstance(marker.get('files'), dict) or actual != marker['files']:
            return 'conflict'
    except (OSError, ValueError):
        return 'conflict'
    if actual != expected:
        return 'update'
    if not preserved_feedback(entry):
        return 'conflict' if exists(entry / 'FEEDBACK.md') else 'repair_feedback'
    return 'ready'



def preserved_feedback(entry):
    path = entry / 'FEEDBACK.md'
    return entry.is_dir() and not entry.is_symlink() and path.is_file() and not path.is_symlink()


def feedback_template(path=None):
    text = Path(path).expanduser().read_text() if path is not None else FEEDBACK_TEMPLATE
    return text.replace('<name>', NAME).encode('utf-8')


def build(a):
    for option in ('source_root', 'home', 'hermes_home', 'mounts', 'feedback_template'):
        value = getattr(a, option)
        if value is not None and not value.strip():
            fail('--' + option.replace('_', '-') + ' requires a nonempty path')
    source = Path(a.source_root).expanduser().resolve()
    home = Path(a.home).expanduser().resolve()
    safe_parents(home / 'placeholder')
    if not (source / 'SKILL.md').is_file():
        fail('Canonical SKILL.md not found')
    text = (source / 'SKILL.md').read_text()
    if not re.search(r'^name:\s*cross-llm-pipeline\s*$', text, re.M):
        fail('Canonical skill name does not match')
    if (source / 'FEEDBACK.md').exists():
        fail('FEEDBACK.md must stay outside the canonical source')
    assets = [x for x in ASSETS if exists(source / x)]
    files = inventory(source)
    hosts = list(dict.fromkeys(a.host))
    if a.feedback_template is not None and not a.feedback_template.strip():
        fail('--feedback-template requires a nonempty path')
    if a.mounts is not None and ('hermes' not in hosts or not a.mounts.strip()):
        fail('--mounts requires --host hermes and a nonempty path')
    if a.hermes_profile and 'hermes' not in hosts:
        fail('--hermes-profile requires --host hermes')
    if 'hermes' in hosts and not a.hermes_profile:
        fail('Hermes requires an explicit --hermes-profile (default is allowed)')
    entry = home / '.agents/skills' / NAME
    if entry == source or entry in source.parents or source in entry.parents:
        fail('Canonical source and installation entry overlap')
    state = installation_state(entry, files)
    targets = [{'kind': 'common', 'path': str(entry), 'target': str(source), 'state': state}]
    if state != 'ready' and not preserved_feedback(entry):
        feedback_template(a.feedback_template)
    blockers = []
    warnings = ['FEEDBACK.md missing; --apply initializes only that file.'] if state == 'repair_feedback' else []
    heading = next((line for line in text.splitlines() if line.startswith('# ')), '')
    if 'KO 검토본' in heading or 'KO draft' in heading or (source / 'DEPLOYMENT_HOLD').exists():
        blockers.append('Installation is on hold pending release validation and explicit release approval.')
    if 'codex' in hosts:
        # Codex discovers the real common directory. Back up/remove the old
        # separate entry so it cannot shadow the installed snapshot.
        t = home / '.codex/skills' / NAME
        targets.append({'kind': 'codex-legacy', 'path': str(t), 'target': None,
                        'state': 'remove' if exists(t) else 'absent'})
    if 'claude' in hosts:
        t = home / '.claude/skills' / NAME
        targets.append({'kind': 'claude', 'path': str(t), 'target': str(entry),
                        'state': 'ready' if linked(t, entry) else 'conflict' if exists(t) else 'create'})
    if 'hermes' in hosts:
        hh = Path(a.hermes_home).expanduser().resolve() if a.hermes_home else home / '.hermes'
        mounts = Path(a.mounts).expanduser().resolve() if a.mounts is not None else None
        registry = load_yaml(mounts) if a.mounts is not None else None
        for profile in dict.fromkeys(a.hermes_profile):
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', profile):
                fail('Invalid Hermes profile name')
            ph = hh if profile == 'default' else hh / 'profiles' / profile
            if not ph.is_dir():
                fail('Only existing Hermes profiles can be linked: ' + str(ph))
            skills = load_yaml(ph / 'config.yaml').get('skills', {})
            if not isinstance(skills, dict):
                fail('skills must be a YAML map')
            dirs = skills.get('external_dirs', [])
            if not isinstance(dirs, list) or any(not isinstance(x, str) for x in dirs):
                fail('skills.external_dirs must be a list of strings')
            def ext_path(x):
                x = x.replace('~/', str(home) + '/', 1) if x.startswith('~/') else x
                q = Path(x)
                return (q if q.is_absolute() else ph / q).resolve()
            if (ph / 'skill-set').resolve() not in [ext_path(x) for x in dirs]:
                blockers.append(profile + ': register skill-set in skills.external_dirs (configuration is not modified)')
            if profile != 'default' and mounts is not None:
                profiles = registry.get('profiles', {})
                if not isinstance(profiles, dict):
                    fail('Registry profiles must be a YAML map')
                record = profiles.get(profile)
                if not isinstance(record, dict):
                    blockers.append(profile + ': profile map missing from ' + str(mounts))
                else:
                    lists = [registry.get('common', []), record.get('owned', []), record.get('refs', [])]
                    if any(not isinstance(xs, list) or any(not isinstance(x, str) for x in xs) for xs in lists):
                        fail('Registry common/owned/refs must be lists of strings')
                    if NAME not in sum(lists, []):
                        blockers.append(profile + ': register the skill in common/owned/refs in ' + str(mounts))
            elif profile != 'default':
                warnings.append(profile + ': no registry selected; check skipped. Verify link preservation if another deployment tool manages this profile.')
            t = ph / 'skill-set' / NAME
            targets.append({'kind': 'hermes:' + profile, 'path': str(t), 'target': str(entry),
                            'state': 'ready' if linked(t, entry) else 'conflict' if exists(t) else 'create'})
    for item in targets:
        safe_parents(Path(item['path']))
    return {'source': str(source), 'entry': str(entry), 'assets': assets, 'files': files, 'targets': targets,
            'blockers': blockers, 'warnings': warnings, 'filesystem_ready': all(x['state'] in ('ready', 'absent') for x in targets),
            'loader_verified': False}


def apply(plan, a):
    if plan['blockers']:
        fail('Installation prerequisites not met: ' + '; '.join(plan['blockers']))
    if any(x['state'] in ('conflict', 'update', 'remove') for x in plan['targets']) and not a.replace_with_backup:
        fail('Existing paths require preview and --replace-with-backup')
    home = Path(a.home).expanduser().resolve()
    backup_root = home / '.local/state' / NAME / 'backups' / uuid.uuid4().hex
    undo = []
    backups = []
    created_dirs = []
    template = None
    entry = Path(plan['entry'])
    if plan['targets'][0]['state'] != 'ready' and not preserved_feedback(entry):
        template = feedback_template(a.feedback_template)

    def mkdir(p):
        safe_parents(p / 'placeholder')
        missing = []
        q = p
        while not q.exists():
            missing.append(q)
            q = q.parent
        for q in reversed(missing):
            q.mkdir()
            created_dirs.append(q)

    try:
        for item in plan['targets']:
            if item['state'] in ('ready', 'absent'):
                continue
            t = Path(item['path'])
            safe_parents(t)
            # Recheck all state immediately before replacing/creating a node.
            if item['state'] == 'create' and exists(t):
                fail('Path appeared after preview: ' + str(t))
            if item['state'] == 'repair_feedback':
                if installation_state(t, plan['files']) != 'repair_feedback':
                    fail('Entry changed after preview')
                path = t / 'FEEDBACK.md'
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                undo.append(('file', path, None))
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(template)
                continue
            feedback = None
            if item['state'] in ('conflict', 'update', 'remove'):
                if not exists(t):
                    fail('Existing path disappeared after preview: ' + str(t))
                if item['kind'] == 'common' and t.is_dir() and not t.is_symlink():
                    f = t / 'FEEDBACK.md'
                    if f.is_file() and not f.is_symlink():
                        feedback = f.read_bytes()
                mkdir(backup_root)
                backup = backup_root / item['kind'].replace(':', '-')
                t.rename(backup)
                undo.append(('restore', t, backup))
                backups.append({'from': str(t), 'backup': str(backup)})
            if item['state'] == 'remove':
                continue
            mkdir(t.parent)
            if item['kind'] == 'common':
                t.mkdir()
                undo.append(('directory', t, None))
                for name in plan['assets']:
                    if (Path(plan['source']) / name).is_dir():
                        (t / name).mkdir()
                for relative in plan['files']:
                    destination = t / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(Path(plan['source']) / relative, destination, follow_symlinks=False)
                if inventory(t) != plan['files']:
                    fail('Release files changed while copying')
                (t / MARKER).write_text(json.dumps({'format': 2, 'source': plan['source'], 'files': plan['files']}, indent=2) + '\n')
                fd = os.open(t / 'FEEDBACK.md', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(feedback if feedback is not None else template)
            else:
                t.symlink_to(Path(item['target']))
                undo.append(('link', t, None))
        checked = build(a)
        if not checked['filesystem_ready'] or checked['blockers']:
            fail('Post-apply link verification failed')
    except BaseException:
        for kind, t, backup in reversed(undo):
            if kind == 'restore':
                backup.rename(t)
            elif kind in ('link', 'file'):
                t.unlink()
            else:
                shutil.rmtree(t)
        for p in reversed(created_dirs):
            try:
                p.rmdir()
            except OSError:
                pass
        raise
    return backups


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host', choices=('codex', 'claude', 'hermes'), action='append', required=True)
    p.add_argument('--hermes-profile', action='append', default=[])
    p.add_argument('--source-root', default=str(Path(__file__).resolve().parents[1]))
    p.add_argument('--home', default=str(Path.home()))
    p.add_argument('--hermes-home')
    p.add_argument('--mounts')
    p.add_argument('--feedback-template')
    p.add_argument('--replace-with-backup', action='store_true')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--check', action='store_true')
    a = p.parse_args(argv)
    try:
        plan = build(a)
        if a.apply:
            backups = apply(plan, a)
            plan = build(a)
            plan['backups'] = backups
            plan['applied'] = True
        else:
            plan['applied'] = False
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 1 if a.check and (not plan['filesystem_ready'] or plan['blockers']) else 0
    except (ValueError, OSError, ImportError) as exc:
        print('Installation failed: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
