#!/usr/bin/env bash
# Ask another AI to implement in this git repository. See references/cli.md.
#   run-implementer.sh --cli <claude|codex|agy|hermes|opencode> --model <model> [--reasoning <level>]
#                      [--profile <Hermes profile>] --prompt-file <file> --out <file> [--dry-run]
#   Antigravity only:  [--read-path <file or folder outside the repository>]...
#   Codex only:        [--probe-tcp <host:port>]... [--writable-path <folder>]... [--git-write]
#                      The network is always open, internet included.
#   run-implementer.sh --cli codex --check [access options]    test the access without calling a model
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 "$here/runner.py" implement "$@"
