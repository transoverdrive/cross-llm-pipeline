#!/usr/bin/env bash
# run-implementer.sh — 쓰기 권한 구현자 호출 래퍼 (cross-llm-pipeline)
#
# 강제하는 것:
#   - 작업 폴더 쓰기만 기본 허용. 네트워크·외부 경로·git 기록은 옵션으로 하나씩 연다 (codex만 지원)
#   - 전역 설정이 전체 권한이어도 codex 샌드박스 옵션을 항상 명시
#   - 호출 전 권한 점검 (codex sandbox 사용, 모델 호출 없음)
#   - 재귀 가드, 실행 시간 제한 없음, 프롬프트의 명백한 비밀 패턴 점검
#   - 구현자가 허락 없이 커밋·브랜치 전환을 하면 중단
#
# 종료 코드: 0 정상 / 2 사용법·재귀·비밀 패턴·허용할 수 없는 경로 / 3 허락 없는 git 기록 감지
#            4 구현자 unavailable (변경이 일부 남았을 수 있음) / 5 권한 점검 실패
set -u

CLI="" PROMPT_FILE="" OUT_FILE="" TIMEOUT=0 PROFILE="" MODEL="" REASONING=""
NETWORK=false GIT_WRITE=0 CHECK_ONLY=0 DRY_RUN=0 STDIN_FILE=/dev/null
LIVE_LOG="" MAX_RESUMES=8 NO_WAIT_LOOP=1 WAIT_OPTIONS=0
WAIT_MODE_SEEN=""
PATHS=() PROBES=()

usage() {
  cat <<'EOT'
사용법: run-implementer.sh --cli <codex|claude|agy|hermes> --prompt-file <파일> --out <파일>
                           [--model <모델>] [--reasoning <수준>] [--profile <이름>] [--timeout 0] [--dry-run]
        codex 대기 루프:   [--live-log <JSONL 파일>] [--max-resumes <횟수>] [--wait-loop | --no-wait-loop]
                           기본은 동기 실행. --wait-loop로 핸드오프·자동 재개를 명시 활성화.
        codex 전용 권한:   [--network] [--writable-path <폴더>]... [--git-write] [--probe-tcp <호스트:포트>]...
        권한만 점검:       run-implementer.sh --cli codex --check [권한 옵션]
EOT
}
die() { echo "$1" >&2; exit "${2:-2}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --cli|--prompt-file|--out|--timeout|--profile|--model|--reasoning|--writable-path|--probe-tcp|--live-log|--max-resumes)
      [ $# -ge 2 ] || { usage >&2; die "옵션 값이 없습니다: $1"; } ;;
  esac
  case "$1" in
    --cli) CLI="$2"; shift 2 ;;
    --prompt-file) PROMPT_FILE="$2"; shift 2 ;;
    --out) OUT_FILE="$2"; shift 2 ;;
    --timeout) TIMEOUT="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --reasoning) REASONING="$2"; shift 2 ;;
    --network) NETWORK=true; shift ;;
    --writable-path) PATHS+=("$2"); shift 2 ;;
    --git-write) GIT_WRITE=1; shift ;;
    --probe-tcp) PROBES+=("$2"); shift 2 ;;
    --check) CHECK_ONLY=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --live-log) LIVE_LOG="$2"; WAIT_OPTIONS=1; shift 2 ;;
    --max-resumes) MAX_RESUMES="$2"; WAIT_OPTIONS=1; shift 2 ;;
    --no-wait-loop)
      [ "$WAIT_MODE_SEEN" != on ] || die "--wait-loop과 --no-wait-loop는 함께 지정할 수 없습니다."
      NO_WAIT_LOOP=1; WAIT_OPTIONS=1; WAIT_MODE_SEEN=off; shift ;;
    --wait-loop)
      [ "$WAIT_MODE_SEEN" != off ] || die "--wait-loop과 --no-wait-loop는 함께 지정할 수 없습니다."
      NO_WAIT_LOOP=0; WAIT_OPTIONS=1; WAIT_MODE_SEEN=on; shift ;;
    *) usage >&2; die "알 수 없는 옵션: $1" ;;
  esac
done

case "$CLI" in codex|claude|agy|hermes) ;; *) usage >&2; die "지원하지 않는 CLI: ${CLI:-없음}" ;; esac
if [ "$CHECK_ONLY" = 0 ]; then
  [ -n "$PROMPT_FILE" ] && [ -n "$OUT_FILE" ] || { usage >&2; exit 2; }
  [ -f "$PROMPT_FILE" ] || die "프롬프트 파일이 없습니다: $PROMPT_FILE"
fi
[ -z "${CROSS_LLM_PIPELINE_DEPTH:-}" ] || die "재귀 호출이 감지되어 중단합니다 (CROSS_LLM_PIPELINE_DEPTH=${CROSS_LLM_PIPELINE_DEPTH})."
[ "$TIMEOUT" = 0 ] || die "실행 시간 제한은 지원하지 않습니다. --timeout은 0만 허용합니다."
case "$MAX_RESUMES" in ''|*[!0-9]*) die "--max-resumes는 0 이상의 정수여야 합니다." ;; esac
[ "$CLI" = codex ] || [ "$WAIT_OPTIONS" = 0 ] || die "대기 루프 옵션은 codex에서만 지원합니다."

if [ "$CLI" != codex ] && { [ "$NETWORK" = true ] || [ "$GIT_WRITE" = 1 ] || [ "$CHECK_ONLY" = 1 ] || [ ${#PATHS[@]} -gt 0 ] || [ ${#PROBES[@]} -gt 0 ]; }; then
  die "권한 옵션과 --check는 codex에서만 지원합니다. $CLI에서는 해당 작업을 메인이 맡거나 구현자를 바꾸세요."
fi
if [ ${#PROBES[@]} -gt 0 ] && [ "$NETWORK" = false ]; then
  die "--probe-tcp는 --network와 함께 써야 합니다."
fi

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || die "git 저장소가 아닙니다. 기준 커밋이 없으면 구현을 위임하지 않습니다."
ROOT="$(cd "$ROOT" && pwd -P)"
HOME_REAL="$(cd "$HOME" && pwd -P)"
GIT_DIR_ABS="$(cd "$(git rev-parse --git-dir)" && pwd -P)"
GIT_COMMON_ABS="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)"

# 쓰기 허용 경로: 실제로 있는 폴더만, 넓은 경로와 git 폴더는 거부
ROOTS=()
if [ ${#PATHS[@]} -gt 0 ]; then
  for p in "${PATHS[@]}"; do
    case "$p" in /*) ;; *) die "쓰기 경로는 절대 경로여야 합니다: $p" ;; esac
    case "$p" in *'"'*|*\\*|*$'\n'*) die "쓰기 경로에 따옴표·역슬래시·줄바꿈을 쓸 수 없습니다: $p" ;; esac
    [ -d "$p" ] || die "쓰기 경로가 폴더가 아니거나 없습니다: $p"
    r="$(cd "$p" && pwd -P)"
    [ "$r" != / ] || die "루트 폴더는 허용할 수 없습니다."
    case "$HOME_REAL/" in "$r"/*) die "홈 폴더나 그 상위 폴더는 허용할 수 없습니다: $r" ;; esac
    case "$ROOT/" in "$r"/*) die "작업 폴더나 그 상위 폴더는 따로 허용할 수 없습니다: $r" ;; esac
    case "$GIT_COMMON_ABS/" in "$r"/*) die "git 폴더를 포함하는 경로는 허용할 수 없습니다: $r" ;; esac
    case "$r/" in "$GIT_COMMON_ABS"/*|"$GIT_DIR_ABS"/*) die "git 폴더는 --git-write로만 엽니다: $r" ;; esac
    ROOTS+=("$r")
  done
fi
if [ "$GIT_WRITE" = 1 ]; then
  ROOTS+=("$GIT_DIR_ABS")
  [ "$GIT_COMMON_ABS" = "$GIT_DIR_ABS" ] || ROOTS+=("$GIT_COMMON_ABS")
fi
TOML=""
if [ ${#ROOTS[@]} -gt 0 ]; then
  for r in "${ROOTS[@]}"; do TOML="$TOML${TOML:+,}\"$r\""; done
fi
ACCESS=(-c "sandbox_workspace_write.network_access=$NETWORK" -c "sandbox_workspace_write.writable_roots=[$TOML]")

# 권한 점검: 실제 호출과 같은 샌드박스 설정으로 확인한다. 임시 파일은 바로 지운다.
preflight() {
  local bad=0 r hp
  sbx() { (cd "$ROOT" && codex sandbox -c 'sandbox_mode="workspace-write"' "${ACCESS[@]}" "$@" </dev/null >/dev/null 2>&1); }
  local probe='f="$(mktemp "$1/.clp-probe.XXXXXX")" && rm -f "$f"'
  if sbx bash -c "$probe" _ "$ROOT"; then echo "  가능  작업 폴더 쓰기"; else echo "  실패  작업 폴더 쓰기"; bad=1; fi
  if [ ${#ROOTS[@]} -gt 0 ]; then
    for r in "${ROOTS[@]}"; do
      if sbx bash -c "$probe" _ "$r"; then echo "  가능  쓰기: $r"; else echo "  실패  쓰기: $r"; bad=1; fi
    done
  fi
  if [ "$GIT_WRITE" = 0 ]; then
    if sbx bash -c "$probe" _ "$GIT_DIR_ABS"; then echo "  실패  git 기록이 차단되지 않음"; bad=1; else echo "  차단  git 기록 (메인이 커밋)"; fi
  fi
  if [ "$NETWORK" = false ]; then echo "  차단  네트워크 (DB 포함)"; else echo "  허용  네트워크 전체 (DB 외 외부 인터넷 포함)"; fi
  if [ ${#PROBES[@]} -gt 0 ]; then
    # Timeout 인자를 주면 연결에 실패해도 객체가 돌아오므로 alarm으로 제한한다.
    for hp in "${PROBES[@]}"; do
      if sbx perl -MIO::Socket::INET -e 'alarm 5; exit(IO::Socket::INET->new(PeerAddr=>$ARGV[0]) ? 0 : 1)' "$hp"; then echo "  가능  접속: $hp"; else echo "  실패  접속: $hp"; bad=1; fi
    done
  fi
  return $bad
}

if [ "$CHECK_ONLY" = 1 ]; then
  command -v codex >/dev/null 2>&1 || die "codex CLI가 없습니다." 4
  echo "구현자 권한 점검 ($ROOT)"
  preflight || die "권한 점검에 실패했습니다. 구현을 시작하지 마세요." 5
  exit 0
fi

if grep -Eq 'sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}' "$PROMPT_FILE"; then
  die "프롬프트에서 비밀 정보로 보이는 패턴을 발견해 중단합니다. 브리프에서 제거하세요."
fi
PROMPT_FILE="$(cd "$(dirname "$PROMPT_FILE")" && pwd -P)/$(basename "$PROMPT_FILE")"

case "$CLI" in
  codex)
    CMD=(codex exec --sandbox workspace-write -c 'approval_policy="never"' "${ACCESS[@]}")
    [ -n "$MODEL" ]     && CMD+=(-m "$MODEL")
    [ -n "$REASONING" ] && CMD+=(-c "model_reasoning_effort=$REASONING")
    CMD+=(-); STDIN_FILE="$PROMPT_FILE" ;;
  claude)
    CMD=(claude --permission-mode acceptEdits)
    [ -n "$MODEL" ]     && CMD+=(--model "$MODEL")
    [ -n "$REASONING" ] && CMD+=(--effort "$REASONING")
    CMD+=(-p); STDIN_FILE="$PROMPT_FILE" ;;
  agy)
    CMD=(agy --mode accept-edits --print-timeout 0)
    [ -n "$MODEL" ]     && CMD+=(--model "$MODEL")
    [ -n "$REASONING" ] && CMD+=(--effort "$REASONING")
    CMD+=(-p "$(cat "$PROMPT_FILE")") ;;
  hermes)
    CMD=(hermes)
    [ -n "$PROFILE" ]   && CMD+=(--profile "$PROFILE")
    [ -n "$MODEL" ]     && CMD+=(--model "$MODEL")
    [ -n "$REASONING" ] && CMD+=(--reasoning "$REASONING")
    CMD+=(chat --oneshot -Q --query-file "$PROMPT_FILE") ;;
esac

if [ "$CLI" = codex ]; then
  command -v python3 >/dev/null 2>&1 || die "Python 3.9+가 필요합니다." 2
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die "Python 3.9+가 필요합니다." 2
  # Normalize before capturing paths in CMD, without creating dry-run outputs.
  OUT_FILE="$(python3 -c 'import os,sys; p=os.path.abspath(sys.argv[1]); print(os.path.join(os.path.realpath(os.path.dirname(p)),os.path.basename(p)))' "$OUT_FILE")"
  if [ -n "$LIVE_LOG" ]; then
    LIVE_LOG="$(python3 -c 'import os,sys; p=os.path.abspath(sys.argv[1]); print(os.path.join(os.path.realpath(os.path.dirname(p)),os.path.basename(p)))' "$LIVE_LOG")"
  fi
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
  CMD=(python3 "$SCRIPT_DIR/codex-wait-loop.py" --root "$ROOT" --prompt-file "$PROMPT_FILE" --out "$OUT_FILE"
       --timeout "$TIMEOUT" --max-resumes "$MAX_RESUMES")
  [ -n "$MODEL" ] && CMD+=(--model "$MODEL")
  [ -n "$REASONING" ] && CMD+=(--reasoning "$REASONING")
  [ -n "$LIVE_LOG" ] && CMD+=(--live-log "$LIVE_LOG")
  if [ "$NO_WAIT_LOOP" = 1 ]; then CMD+=(--no-wait-loop); else CMD+=(--wait-loop); fi
  [ "$NETWORK" = true ] && CMD+=(--network)
  [ "$GIT_WRITE" = 1 ] && CMD+=(--git-write)
  if [ ${#ROOTS[@]} -gt 0 ]; then
    for r in "${ROOTS[@]}"; do CMD+=(--writable-root "$r"); done
  fi
fi

if [ "$DRY_RUN" = 1 ]; then
  printf '실행 예정:'
  if [ "$CLI" = agy ]; then printf ' %q' "${CMD[@]:0:${#CMD[@]}-1}"; printf ' <프롬프트>'; else printf ' %q' "${CMD[@]}"; fi
  printf '\n작업 폴더: %s / 실행 시간 제한: 없음 / 보고: %s\n' "$ROOT" "$OUT_FILE"
  exit 0
fi

mkdir -p "$(dirname "$OUT_FILE")"
OUT_FILE="$(cd "$(dirname "$OUT_FILE")" && pwd -P)/$(basename "$OUT_FILE")"
if ! command -v "$CLI" >/dev/null 2>&1; then
  printf '<!-- implementer: cli=%s unavailable: CLI not found -->\n\n상태: unavailable\n' "$CLI" > "$OUT_FILE"
  die "구현자 unavailable: $CLI CLI가 없습니다." 4
fi
if [ "$CLI" = codex ]; then
  echo "구현자 권한 점검 ($ROOT)"
  preflight || die "권한 점검에 실패해 구현을 시작하지 않았습니다." 5
  exec "${CMD[@]}"
fi

git_state() { git -C "$ROOT" rev-parse --verify -q HEAD; git -C "$ROOT" symbolic-ref -q HEAD; git -C "$ROOT" for-each-ref --format='%(refname) %(objectname)'; }
BEFORE="$(git_state)"
TMP_OUT="$(mktemp)"; TMP_ERR="$(mktemp)"
trap 'rm -f "$TMP_OUT" "$TMP_ERR"' EXIT

cd "$ROOT" || exit 2
CROSS_LLM_PIPELINE_DEPTH=1 "${CMD[@]}" <"$STDIN_FILE" >"$TMP_OUT" 2>"$TMP_ERR"
RC=$?
AFTER="$(git_state)"
REASON=""
if [ "$RC" -ne 0 ]; then REASON="종료 코드 $RC"
elif ! grep -q '[^[:space:]]' "$TMP_OUT"; then REASON="빈 응답"; fi

# 권한 차단은 codex에서만 강제된다. 다른 CLI에 차단된 것처럼 기록하지 않는다.
if [ "$CLI" = codex ]; then SANDBOX="sandbox=workspace-write network=$NETWORK git_write=$GIT_WRITE writable=[$TOML]"
else SANDBOX="sandbox=unverified"; fi
{
  echo "<!-- implementer: cli=$CLI profile=$PROFILE model=$MODEL reasoning=$REASONING $SANDBOX exit=$RC -->"
  echo
  if [ -n "$REASON" ]; then
    echo "상태: unavailable ($REASON). 작업 폴더에 변경이 일부 남았을 수 있습니다."
    echo
    echo '```'
    if [ -s "$TMP_ERR" ]; then tail -n 40 "$TMP_ERR"; else tail -n 40 "$TMP_OUT"; fi
    echo '```'
  else
    cat "$TMP_OUT"
  fi
} > "$OUT_FILE"

if [ "$GIT_WRITE" = 0 ] && [ "$BEFORE" != "$AFTER" ]; then
  echo "구현자가 허락 없이 커밋·브랜치 등 git 기록을 바꿨습니다. 임의로 되돌리지 말고 사람에게 보고하세요." >&2
  diff <(printf '%s\n' "$BEFORE") <(printf '%s\n' "$AFTER") >&2 || true
  exit 3
fi
[ -z "$REASON" ] || die "구현자 unavailable: $CLI ($REASON). 작업 폴더의 변경을 확인하세요. 기록: $OUT_FILE" 4
echo "완료: $OUT_FILE"
git -C "$ROOT" status --short
