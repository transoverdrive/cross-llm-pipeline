#!/usr/bin/env python3
"""Install this skill once in ~/.agents/skills and connect the tools you start conversations in.

Shows the changes by default; --apply makes them. Run it from the downloaded repository.
No model is called and no tool settings are edited. Python 3.9+, standard library only.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import sys
import uuid

sys.dont_write_bytecode = True
import runner

NAME = 'cross-llm-pipeline'
FILES = ('SKILL.md', 'README.md', 'README.ko.md', 'LICENSE', 'references', 'scripts', 'evals')
KEPT = ('FEEDBACK.md', '.source.json')  # local notes, and a marker older versions wrote


def exists(path):
    return path.exists() or path.is_symlink()


def contents(root, names):
    """Map each file to its fingerprint. Links are refused so nothing outside the folder gets copied."""
    found = {}
    for path in [root / n for n in names] + [p for n in names for p in (root / n).rglob('*')]:
        if '__pycache__' in path.parts or path.name == '.DS_Store':
            continue
        if path.is_symlink():
            raise ValueError('Refusing a link inside the skill: %s' % path)
        if path.is_file():
            found[str(path.relative_to(root))] = runner.digest(path)
    return found


def plan(source, home, backup, a):
    """List (action, path, link target) without changing anything."""
    entry = home / '.agents/skills' / NAME
    if entry == source or entry in source.parents or source in entry.parents:
        raise ValueError('Run this from the downloaded repository, not from the installed copy')
    wanted = contents(source, [n for n in FILES if exists(source / n)])
    if 'SKILL.md' not in wanted:
        raise ValueError('SKILL.md was not found in %s' % source)
    if not exists(entry):
        action = 'create'
    elif entry.is_symlink() or not entry.is_dir():
        action = 'replace'
    else:
        try:
            same = contents(entry, [p.name for p in entry.iterdir() if p.name not in KEPT]) == wanted
        except ValueError:
            same = False
        action = 'ready' if same else 'replace'
    steps = [(action, entry, None)]
    links = []
    if 'claude' in a.host:
        links.append(home / '.claude/skills' / NAME)
    for profile in dict.fromkeys(a.hermes_profile):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', profile):
            raise ValueError('Invalid Hermes profile name: ' + profile)
        folder = home / '.hermes' if profile == 'default' else home / '.hermes/profiles' / profile
        if not folder.is_dir():
            raise ValueError('Hermes profile not found: %s' % folder)
        links.append(folder / 'skill-set' / NAME)
    for link in links:
        ready = link.is_symlink() and os.readlink(link) == str(entry)
        steps.append(('ready' if ready else 'replace' if exists(link) else 'create', link, entry))
    old = home / '.codex/skills' / NAME  # Codex reads ~/.agents/skills; an old copy here would hide it
    if 'codex' in a.host and exists(old):
        steps.append(('remove', old, None))
    for path in [x[1] for x in steps] + [backup]:
        for parent in path.relative_to(home).parents:
            if (home / parent).is_symlink():
                raise ValueError('Refusing to write through a linked folder: %s' % (home / parent))
    return steps


def apply(steps, source, backup, verify):
    """Make the changes; on any failure put everything back."""
    undo, made = [], []

    def folder(path):
        for p in reversed([path, *path.parents]):
            if not p.exists():
                p.mkdir()
                made.append(p)

    try:
        for number, (action, path, target) in enumerate(steps):
            if action == 'ready':
                continue
            folder(path.parent)
            folder(backup)
            new = None
            if action != 'remove' and target is None:
                # Finish the copy elsewhere first, so a failed copy never touches the installed one.
                new = backup / 'new'
                undo.append(lambda new=new: shutil.rmtree(new, ignore_errors=True))
                new.mkdir()
                for name in FILES:
                    if (source / name).is_dir():
                        shutil.copytree(source / name, new / name, symlinks=True,
                                        ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
                    elif (source / name).exists():
                        shutil.copy2(source / name, new / name, follow_symlinks=False)
                notes = path / 'FEEDBACK.md'
                if not path.is_symlink() and notes.is_file() and not notes.is_symlink():
                    shutil.copy2(notes, new / notes.name)
            if action != 'create':
                saved = backup / ('%d-%s' % (number, path.parent.parent.name.lstrip('.')))
                path.rename(saved)
                undo.append(lambda saved=saved, path=path: saved.rename(path))
            if target is not None:
                path.symlink_to(target)
                undo.append(path.unlink)
            elif new is not None:
                new.rename(path)
                undo.append(lambda path=path: shutil.rmtree(path))
        if any(x[0] != 'ready' for x in verify()):
            raise ValueError('the result does not match the plan')
    except BaseException as exc:
        failed = []
        for step in reversed(undo):
            try:
                step()
            except OSError as problem:
                failed.append(str(problem))
        if failed:
            raise ValueError('%s. Could not undo everything: %s. Backup: %s' % (exc, '; '.join(failed), backup)) from exc
        raise
    finally:
        for p in reversed(made):  # drop folders that ended up unused
            try:
                p.rmdir()
            except OSError:
                pass


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument('--host', action='append', required=True, choices=('claude', 'codex', 'antigravity', 'hermes'),
                   help='a tool you start conversations in; repeat for more')
    p.add_argument('--hermes-profile', action='append', default=[],
                   help='with --host hermes; repeat for more (default: the "default" profile, ~/.hermes)')
    p.add_argument('--apply', action='store_true', help='make the changes')
    p.add_argument('--replace-with-backup', action='store_true', help='allow replacing existing files; they are backed up')
    a = p.parse_args()
    if a.hermes_profile and 'hermes' not in a.host:
        p.error('--hermes-profile needs --host hermes')
    if 'hermes' in a.host and not a.hermes_profile:
        a.hermes_profile = ['default']
    source, home = Path(__file__).resolve().parents[1], Path.home().resolve()
    backup = home / '.local/state' / NAME / 'backups' / uuid.uuid4().hex
    try:
        steps = plan(source, home, backup, a)
        for action, path, target in steps:
            print('%-8s %s%s' % (action, path, ' -> %s' % target if target else ''))
        if 'hermes' in a.host:
            for profile in dict.fromkeys(a.hermes_profile):
                folder = home / '.hermes' if profile == 'default' else home / '.hermes/profiles' / profile
                print('Hermes finds the skill only if skills.external_dirs in %s lists skill-set.' % (folder / 'config.yaml'))
        if 'antigravity' in a.host:
            try:
                version = runner.find_cli('agy')[1]
            except runner.Stop:
                version = ''
            if runner.version_key(version) < (1, 5, 16):
                print('Antigravity CLI 1.5.16 or later is needed to find this skill. Found: ' + (version or 'none'))
        changing = [x for x in steps if x[0] != 'ready']
        if not changing:
            print('Already up to date.')
        elif not a.apply:
            print('Nothing has changed yet. Add --apply to continue.')
        replacing = any(x[0] in ('replace', 'remove') for x in changing)
        if replacing and not a.replace_with_backup:
            print('Existing files are in the way. Add --replace-with-backup to back them up and replace them.')
            return 2 if a.apply else 0
        if a.apply and changing:
            apply(steps, source, backup, lambda: plan(source, home, backup, a))
            print('Installed.' + (' Backup: %s' % backup if replacing else ''))
        return 0
    except (OSError, ValueError, shutil.Error) as exc:
        print('Not installed: %s' % exc, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
