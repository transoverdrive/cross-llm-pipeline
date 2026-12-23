#!/usr/bin/env bash
# Ask another AI for a read-only review. See references/cli.md.
#   run-reviewer.sh --cli <claude|codex|agy|hermes|opencode> --model <model> [--reasoning <level>]
#                   [--profile <Hermes profile>] --prompt-file <file> --out <file> [--allow-no-git] [--dry-run]
#   Codex, OpenCode:   [--target <path>]...    Antigravity: [--read-path <file or folder outside the repository>]...
#   run-reviewer.sh --snapshot    print the git state, to compare before and after a subagent review
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [ "$*" = --snapshot ]; then exec python3 "$here/runner.py" snapshot; fi
exec python3 "$here/runner.py" review "$@"
