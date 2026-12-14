# cross-llm-pipeline

[English](README.md) | 한국어

## 스킬 소개

여러 LLM으로 계획을 검토하거나 개발 작업을 진행한다. 사용 중인 세션이 작업을 조율하고 계획을 작성한다. 다른 모델은 독립적으로 검토하거나 승인된 계획을 구현한다.

기존 산출물을 검토하고 완성하려면 단건 협의를 선택한다. 계획·계획 검토·구현·구현 검토가 필요하면 전체 파이프라인을 선택한다. 워크플로와 승인 게이트는 [SKILL 본문](SKILL.md)을 따른다.

CLI 어댑터는 Claude Code·Codex·Antigravity CLI·Hermes를 지원한다. 외부 CLI 참가자는 해당 CLI가 설치되어 있고 선택한 모델을 사용할 수 있어야 한다. 읽기 전용 요청과 git 검사는 완전한 격리를 제공하지 않는다. 권한 한계는 [CLI 어댑터](references/cli-adapters.md)를 확인한다.

현재 환경에서 위임하는 방식은 [네이티브·CLI 선택](references/cli-adapters.md#delegation-method)을 확인한다.

## 설치법

### 준비 사항

POSIX 환경에서 Python 3.9 이상을 사용한다. 사용할 코딩 앱은 별도로 설치한다. Hermes를 연결하려면 기존 프로필과 설치기를 실행할 Python 환경의 PyYAML이 필요하다.

설치기는 영문 스킬 파일과 두 언어의 README를 `~/.agents/skills/cross-llm-pipeline/`에 배치한다. Codex는 그 폴더를 직접 발견하고 Claude·선택한 Hermes 프로필은 그 폴더에 연결한다. 설치 과정에서 로그인하거나 모델을 호출하지 않는다.

### 릴리스 받기

태그 릴리스를 내려받아 압축을 풀거나 설치 폴더 밖에 독립 저장소를 복제한다. v0.7.0 릴리스를 복제한다:

```bash
git clone --branch v0.7.0 "https://github.com/transoverdrive/cross-llm-pipeline.git" "$HOME/.local/share/cross-llm-pipeline/source"
cd "$HOME/.local/share/cross-llm-pipeline/source"
```

릴리스 압축 파일을 풀었다면 대신 `SKILL.md`와 이 README가 있는 디렉터리로 이동한다. 이 원본 디렉터리와 `~/.agents/skills/cross-llm-pipeline/`은 분리한다.

### Codex·Claude Code 설치

대상을 미리 보고 출력을 확인한 뒤 적용한다:

```bash
python3 scripts/install-links.py --host codex --host claude
python3 scripts/install-links.py --host codex --host claude --apply
```

사용할 앱만 선택한다. 기존 설치본이나 충돌하는 경로가 있으면 아래의 백업 보존 업데이트 명령을 사용한다.

### Hermes도 연결

설치기를 실행할 Python에 PyYAML이 없다면 외부 원본 디렉터리에서 격리 환경을 만든다:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install PyYAML
```

세 앱과 기존 Hermes 기본 프로필을 연결하려면 실행한다:

```bash
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default --apply
```

이름 있는 프로필은 `default`를 기존 프로필 이름으로 바꾼다. 여러 프로필을 연결할 때는 `--hermes-profile`을 반복한다. Hermes가 선택한 프로필의 `skill-set` 디렉터리를 읽어야 하며 [Hermes 로딩 설정](references/installation.md)을 따른다. 설치기는 이 설정을 확인하며 설정을 바꾸거나 프로필을 생성하지 않는다.

### 업데이트·확인

외부 원본 디렉터리에서 선택한 새 릴리스를 받는다. 그 디렉터리에서 같은 앱·프로필 선택으로 미리보기와 업데이트를 수행한다. Codex·Claude Code 예시:

```bash
python3 scripts/install-links.py --host codex --host claude
python3 scripts/install-links.py --host codex --host claude --replace-with-backup --apply
python3 scripts/install-links.py --host codex --host claude --check
```

Hermes 링크도 갱신할 때는 위 Hermes 옵션을 포함한다. 교체 시 스킬 검색 경로 밖에 백업을 두고 설치된 `FEEDBACK.md`를 보존한다.

`--check`는 설치 파일 해시와 링크 대상을 확인한다. 앱의 새 세션을 열어 스킬이 보이는지 확인한다. 파일 검사만으로 실제 로딩이 확인되지는 않는다. 최초 모델·역할 설정은 [온보딩](references/onboarding.md)을 따른다. 백업 위치·선택적 원장 연동·실패 롤백은 [설치 참조](references/installation.md)를 확인한다.

## 사용법

설치 후 스킬을 읽는 앱에서 프로젝트를 열고 스킬 이름으로 요청한다.

```text
cross-llm-pipeline으로 <등록한 참가자>와 상의해서 docs/plan.md를 확정해주세요.
```

```text
cross-llm-pipeline으로 이 기능을 계획하고 구현해주세요.
```

각 환경에서 처음 실행하면 스킬이 [온보딩](references/onboarding.md)을 안내한다. 단건 협의에는 참가자 설정이 필요하며 전체 파이프라인은 역할 배정을 추가한다.

다른 LLM을 호출하기 전에 조율하는 세션이 워크플로를 설명하고 사용자 승인을 받는다. 설정된 발동 조건만으로 모델 호출을 승인하지 않는다. [시작 승인](references/consultation.md)을 따른다.

참가자 이름·별칭·저장된 워크플로 프로필은 [설정 계약](references/configuration.md)을 확인한다. 이름은 등록한 모델로 해석되어야 한다. 온보딩을 다시 요청한다. 예를 들어 `파이프라인 재설정`이라고 말할 수 있다.

특정 프로젝트 변경에서 워크플로를 자동 제안하게 하려면 온보딩에서 프로젝트 발동 조건을 설정한다. [프로젝트 지침](references/onboarding.md)을 따른다.

위임한 LLM 작업에는 경과 시간 제한이 없으며 명시적으로 취소할 수 있다. 취소 동작과 입력 제한은 [실행 경계](references/cli-adapters.md)를 확인한다.

## 저장소 구성 안내

아래 경로는 영문 정본 스킬 디렉터리 기준이다.

| 경로 | 역할 |
|---|---|
| [README.md](README.md) | 영문 소개·설치·사용 안내 |
| [README.ko.md](README.ko.md) | 국문 소개·설치·사용 안내 |
| SKILL.md | 진입 지침·역할·워크플로·승인 게이트·프롬프트 인계 |
| references/onboarding.md | 첫 실행 설정·프로젝트 발동 조건 |
| references/configuration.md | 참가자·별칭·프로필·환경 설정 |
| references/consultation.md | 단건 협의·시작 승인 |
| references/installation.md | 공용 파일 설치·하네스 링크·업데이트 |
| references/cli-adapters.md | CLI 호출·권한 한계 |
| references/validation.md | 검증 기준·독립성·폴백 |
| references/artifacts.md | 계획·검토 기록 |
| scripts/check-auth.py | 원문을 노출하지 않는 CLI 인증 상태 확인 |
| scripts/install-links.py | 설치 미리보기·파일 배포·하네스 링크·확인 |
| scripts/run-reviewer.sh | 리뷰어 호출 래퍼 |
| scripts/reviewer-runner.py | 리뷰어 입력 검사·프로세스 정리 |
| scripts/run-implementer.sh | 구현자 호출 래퍼 |
| scripts/codex-wait-loop.py | Codex 실행·선택적 핸드오프·재개 |
| evals/evals.json | 평가 시나리오 |
