#!/usr/bin/env bash
# run-reviewer.sh — 읽기 전용 리뷰어 호출 래퍼 (cross-llm-pipeline)
#
# 강제하는 것:
#   - CLI별 읽기 전용 플래그 고정 (프롬프트로 부탁하지 않음)
#   - 재귀 가드: CROSS_LLM_PIPELINE_DEPTH가 이미 있으면 중단
#   - Python 3.9+ 무제한 실행·정상/오류/신호 시 자식 그룹 정리
#   - 호출 전후 git 상태 비교(HEAD·추적 파일·미추적 파일 내용) — 변경 감지 시 중단
#     (산출물 파일은 비교 뒤에 쓰므로 제외가 필요 없음. gitignore된 파일과 저장소 밖 변경은 감지하지 못함)
#   - 프롬프트의 명백한 비밀 패턴 점검
#   - 호출 실패 또는 빈 응답 시 산출물에 unavailable 기록 (비차단, 종료 코드 4)
#
# 종료 코드: 0 정상 / 2 사용법·재귀·비밀 패턴 / 3 작업 폴더 변경 감지 / 4 리뷰어 unavailable
set -u

CLI="" PROMPT_FILE="" OUT_FILE="" TIMEOUT=0
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
PROFILE="" MODEL="" REASONING="" TOOLSETS="" DRY_RUN=0 ALLOW_NO_GIT=0 SNAPSHOT_ONLY=0 STDIN_FILE=/dev/null

usage() {
  cat <<'EOF'
사용법: run-reviewer.sh --cli <claude|codex|agy|hermes> --prompt-file <파일> --out <파일>
                        [--timeout 0] [--profile <이름>] [--model <모델>]
                        [--reasoning <수준>] [--toolsets <목록>] [--allow-no-git] [--dry-run]
        run-reviewer.sh --snapshot   # 현재 git 상태만 출력 (서브에이전트 호출 전후 비교용)
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --cli|--prompt-file|--out|--timeout|--profile|--model|--reasoning|--toolsets)
      [ $# -ge 2 ] || { echo "옵션 값이 없습니다: $1" >&2; usage >&2; exit 2; } ;;
  esac
  case "$1" in
    --cli) CLI="$2"; shift 2 ;;
    --prompt-file) PROMPT_FILE="$2"; shift 2 ;;
    --out) OUT_FILE="$2"; shift 2 ;;
    --timeout) TIMEOUT="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --reasoning) REASONING="$2"; shift 2 ;;
    --toolsets) TOOLSETS="$2"; shift 2 ;;
    --allow-no-git) ALLOW_NO_GIT=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --snapshot) SNAPSHOT_ONLY=1; shift ;;
    *) echo "알 수 없는 옵션: $1" >&2; usage >&2; exit 2 ;;
  esac
done

# git 상태 스냅샷 (산출물 파일은 AFTER 스냅샷 뒤에 쓰므로 제외 목록이 필요 없다)
snapshot() {
  # status만으로는 이미 수정된 파일의 재수정, 기존 미추적 파일의 수정, 수정 후 커밋을 못 잡는다.
  # 그래서 HEAD, diff 해시, 미추적 파일별 내용 해시를 함께 본다.
  # 병렬 실행 시 다른 래퍼의 산출물이 오탐을 만들 수 있으니, 산출물은 저장소 밖에 두거나 순차 실행할 것.
  {
    echo "HEAD $(git rev-parse --verify -q HEAD) $(git symbolic-ref -q HEAD)"
    git status --porcelain=v1 -uall 2>/dev/null
    { git diff --binary 2>/dev/null; git diff --cached --binary 2>/dev/null; } | shasum -a 256
    ( cd "$(git rev-parse --show-toplevel)" &&
      git ls-files -z --others --exclude-standard | xargs -0 shasum -a 256 -- ) 2>/dev/null
  } || true
}
if [ "$SNAPSHOT_ONLY" = 1 ]; then
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "git 저장소가 아니라 상태를 비교할 수 없습니다." >&2; exit 2; }
  snapshot; exit 0
fi

[ -n "$CLI" ] && [ -n "$PROMPT_FILE" ] && [ -n "$OUT_FILE" ] || { usage >&2; exit 2; }
[ -f "$PROMPT_FILE" ] || { echo "프롬프트 파일이 없습니다: $PROMPT_FILE" >&2; exit 2; }

# 재귀 가드
if [ -n "${CROSS_LLM_PIPELINE_DEPTH:-}" ]; then
  echo "재귀 호출이 감지되어 중단합니다 (CROSS_LLM_PIPELINE_DEPTH=${CROSS_LLM_PIPELINE_DEPTH})." >&2
  exit 2
fi

# 비밀 패턴 점검 (명백한 것만. 오탐이면 프롬프트에서 해당 문자열을 빼고 다시 실행)
if grep -Eq 'sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}' "$PROMPT_FILE"; then
  echo "프롬프트에서 비밀 정보로 보이는 패턴을 발견해 중단합니다. 브리프에서 제거하세요." >&2
  exit 2
fi


if ! command -v python3 >/dev/null 2>&1; then
  echo "unavailable: Python 3.9+ 필요; 모델 미실행." >&2
  [ "$DRY_RUN" = 0 ] || exit 4
  mkdir -p "$(dirname "$OUT_FILE")"
  printf '판정: unavailable\n\nPython 3.9+ 필요; 모델 미실행.\n' > "$OUT_FILE"
  exit 4
fi
CMD=(python3 "$SCRIPT_DIR/reviewer-runner.py" "--cli=$CLI" "--prompt-file=$PROMPT_FILE"
     "--timeout=$TIMEOUT" "--profile=$PROFILE" "--model=$MODEL" "--reasoning=$REASONING" "--toolsets=$TOOLSETS")
if [ "$DRY_RUN" = 1 ]; then
  "${CMD[@]}" --dry-run
  exit $?
fi

IN_GIT=0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 && IN_GIT=1
if [ "$IN_GIT" = 0 ] && [ "$ALLOW_NO_GIT" = 0 ]; then
  echo "git 저장소가 아니라 변경 감지를 할 수 없습니다. --allow-no-git으로 명시해야 실행합니다." >&2
  exit 2
fi
BEFORE=""
[ "$IN_GIT" = 1 ] && BEFORE="$(snapshot)"

mkdir -p "$(dirname "$OUT_FILE")"
TMP_OUT="$(mktemp)"; TMP_ERR="$(mktemp)"
trap 'rm -f "$TMP_OUT" "$TMP_ERR"' EXIT

# 검사 실패는 모델 실행 전에 반환한다. 큰 프롬프트는 파일로만 헬퍼에 전달한다.
"${CMD[@]}" --preflight >"$TMP_OUT" 2>"$TMP_ERR"
RC=$?
if [ "$RC" -eq 2 ]; then
  cat "$TMP_ERR" >&2
  exit 2
fi
if [ "$RC" -eq 0 ]; then
  RUNNER_PID="" CANCELLED=0
  forward_signal() {
    CANCELLED=1
    # Background shells can pass SIG_IGN for INT during Python startup.
    [ -z "$RUNNER_PID" ] || kill -s TERM "$RUNNER_PID" 2>/dev/null || true
  }
  trap forward_signal INT TERM
  if [ "$CANCELLED" = 0 ]; then
    "${CMD[@]}" >"$TMP_OUT" 2>"$TMP_ERR" &
    RUNNER_PID=$!
    [ "$CANCELLED" = 0 ] || kill -s TERM "$RUNNER_PID" 2>/dev/null || true
    wait "$RUNNER_PID"
    RC=$?
    if [ "$CANCELLED" = 1 ]; then
      wait "$RUNNER_PID" 2>/dev/null || true
      RC=4
    fi
  else
    RC=4
  fi
  trap - INT TERM
fi
# 헤드리스 도구 거부 등으로 종료 코드 0에 빈 응답만 오는 경우가 있다. 리뷰로 인정하지 않는다.
EMPTY=0
[ "$RC" -eq 0 ] && ! grep -q '[^[:space:]]' "$TMP_OUT" && EMPTY=1

AFTER=""
[ "$IN_GIT" = 1 ] && AFTER="$(snapshot)"

{
  echo "<!-- reviewer: cli=$CLI profile=${PROFILE:-} model=${MODEL:-} reasoning=${REASONING:-} exit=$RC -->"
  echo
  if [ "$RC" -ne 0 ] || [ "$EMPTY" = 1 ]; then
    echo "판정: unavailable"
    echo
    if [ "$EMPTY" = 1 ]; then echo "리뷰어가 빈 응답을 반환했습니다 (종료 코드 0). 아래는 오류 출력 끝부분입니다.";
    else echo "리뷰어 호출이 실패했습니다 (종료 코드 $RC). 아래는 출력 끝부분입니다."; fi
    echo
    echo '```'
    if [ -s "$TMP_ERR" ]; then tail -n 40 "$TMP_ERR"; else tail -n 40 "$TMP_OUT"; fi
    echo '```'
  else
    cat "$TMP_OUT"
  fi
} > "$OUT_FILE"

if [ "$IN_GIT" = 1 ] && [ "$BEFORE" != "$AFTER" ]; then
  echo "읽기 전용 호출 뒤 작업 폴더가 바뀌어 중단합니다. 변경을 임의로 되돌리지 말고 사람에게 보고하세요." >&2
  diff <(printf '%s\n' "$BEFORE") <(printf '%s\n' "$AFTER") >&2 || true
  exit 3
fi

if [ "$RC" -ne 0 ] || [ "$EMPTY" = 1 ]; then
  REASON="종료 코드 $RC"; [ "$EMPTY" = 1 ] && REASON="빈 응답"
  echo "리뷰어 unavailable: $CLI ($REASON). 산출물에 기록했습니다: $OUT_FILE" >&2
  exit 4
fi

echo "완료: $OUT_FILE"
exit 0
