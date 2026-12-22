# AGENTS.md — archive-docent 개발 워크플로 정책

> 이 파일은 이 레포에서 작업하는 모든 에이전트(오케스트레이터·Orca 워커)가 따르는 최상위 정책이다.
> 제품 목적·범위는 `README.md`, 도메인 용어는 `CONTEXT.md`, 주요 결정은 `docs/adr/`에 있다. 이 문서는 **개발 진행 방식**만 다룬다.

## 핵심 원칙

- **PR-only**: 모든 코드 변경은 PR로만 `main`에 반영한다. 이슈 시작 시 오케스트레이터가 Orca 워크트리 생성으로 이슈 워크트리(= 해당 이슈 브랜치)를 준비하고, 그 밖의 브랜치 계획 확정·이력 정리·PR 전 `main` 최신화 merge·push·PR·squash merge·원격 브랜치 삭제는 `git-manager` 워커가 맡는다. 머지 후 로컬 정리(이슈 워크트리 제거, `main` worktree의 `git pull --ff-only`, 남은 로컬 브랜치 정리)는 오케스트레이터가 맡는다. 구현 커밋은 `implementer`/`docs-writer` 워커가 이슈 워크트리 브랜치에 남긴다.
- **1 PR = 1 이슈**: 코드 PR은 이슈에 연결한다(`Closes #N`). chore/docs 변경은 이슈 없이 진행할 수 있다.
- **초안 승인 후 PR**: PR을 열기 전에 `git-manager`가 초안(제목·본문·변경 요약·검증 계획)을 만들고, 오케스트레이터가 사용자에게 제시해 **명시적 승인**을 받는다. 승인 전에는 push하지 않는다.
- **리뷰 1건**: `code-reviewer`는 PR당 요약 리뷰 코멘트 1건을 유지한다(재리뷰는 기존 코멘트 수정 또는 같은 스레드에 1건만 추가). push마다 재리뷰하지 않고, Verdict + 심각도 표로 남긴다.
- **순차 워크트리 작업**: 한 이슈의 구현·검증·리뷰·머지는 **하나의 이슈 워크트리**에서 역할 워커를 순차적으로 실행한다. 서로 독립적인 이슈만 별도 워크트리로 병렬 진행한다.
- **사용자 게이트**: 에이전트의 머지는 사용자의 명시적 지시와 최신 커밋 기준 `Verdict: APPROVE`가 모두 있을 때만 가능하다. 사용자의 GitHub UI 직접 머지는 사용자 권한이며 에이전트 게이트 밖이다(허용).
- **실제 API 호출 금지**: `run`·`smoke`처럼 실제 data.go.kr API를 호출하는 명령은 사용자 승인 후에만 실행한다. 개발·검증 중에는 `status`, 로컬 픽스처, 목(mock)을 우선한다.

## 팀과 실행 주체

오케스트레이터는 사용자와 대화하는 메인 세션이다. 워커는 **Orca orchestration CLI로 시작하는 Codex 에이전트**다. 당분간 다른 Orca 에이전트(`claude`, `antigravity`, `dsh`, `reasonix` 등)는 쓰지 않고, **모든 워커를 `--agent codex`로 실행한다**.

| 역할 | 한 줄 책임 |
|---|---|
| **오케스트레이터(메인 세션)** | 사용자 대화, Orca 워크트리 생성·워커 스폰·조율, 머지 후 로컬 정리, 최종 보고 |
| implementer | 이슈 구현 + 테스트 작성, 이슈 워크트리 브랜치에 커밋 |
| verifier | 독립 검증(SQLite 무결성·API 쿼터 원장·재개 동작) |
| git-manager | 이슈 워크트리 안 브랜치 계획 확정·이력 정리·PR 전 `main` 최신화 merge·push·PR·squash merge·원격 브랜치 삭제(로컬 브랜치 삭제·`main` checkout/pull 없음) |
| code-reviewer | 읽기 전용 PR/이슈 리뷰, Verdict 게시 |
| issue-triager | 이슈 트래커 읽기·쓰기(분류 라벨·agent brief·브랜치 계획 초안), 코드·git 쓰기 없음 |
| docs-writer | `CONTEXT.md`/ADR/README 등 문서, 이슈 워크트리 브랜치에 커밋 |

역할·권한·스폰 규칙과 실행 명령의 단일 기준은 `docs/agents/team.md`다. 오케스트레이터는 필요한 역할만 워커로 스폰하고, 각 워커의 완료 보고를 확인한 뒤 다음 단계 워커를 시작한다. 오케스트레이터는 코드 구현·리뷰 게시·git 이력 조작(push·PR·merge 실행·기존 로컬 checkout의 브랜치 전환)을 직접 하지 않으며, Orca 이슈 워크트리 생성과 머지 후 로컬 정리(`orca worktree rm`, `main` worktree에서 `git pull --ff-only`, 남은 로컬 브랜치 정리)만 예외로 수행한다(명령은 `docs/agents/team.md`).

**중요**: Orca는 오케스트레이터가 `worker-start`를 **직접 호출할 때만** 워커를 만든다. “이슈 #N 처리해줘” 같은 요청만으로 Orca가 워커·리뷰어·git-manager를 자동으로 띄우지는 않는다.

사용자가 이슈 작업을 요청하면 오케스트레이터가 아래 표준 개발 흐름을 시작점으로 삼아 Orca 워커를 순차적으로 스폰한다.

## 세션 시작

개발 작업 세션을 시작할 때:

1. Orca CLI는 `$ORCA_CLI_COMMAND`(없으면 `orca`)를 쓰고, 로컬 명령에는 `--environment local`을 붙인다. 이 프로젝트의 전체 Orca 예시와 적용 범위는 `docs/agents/team.md`를 따른다.
2. `orca orchestration worker-list --environment local --json`으로 감독 워커의 터미널 리소스 회계와 Run 바인딩 범위를 확인한다(기본은 호출 터미널에 바인딩된 Run, 바인딩이 없으면 전체 Run이며 `scope.source`로 확인). 다음 행동은 `orca orchestration worker-show --environment local --full --json`의 `projection.nextAction`(kind/argv)과 `worker-start --json` 응답을 구분해 판단한다: 정상(`ready`) 요약의 `next`는 다음 행동 안내이고, 오류 `--full --json`은 `next` 없이 `failedStage`·`recovery`·`nextCommands`를 주며, 오류 요약 `--json`은 `next`가 `recovery`로 치환된다(상세는 `docs/agents/team.md`).
3. `gh pr list --state open --json number,title,labels,author`로 열려 있는 PR과 라벨을 확인한다.
4. `gh issue list --state open --label ready-for-agent`로 리뷰·구현 대기 이슈를 확인한다.

완료: 사용자에게 "확인한 PR/이슈 목록"을 한 줄로 보고한다.

## 표준 개발 흐름

1. **이슈 준비** — `issue-triager` 워커(또는 오케스트레이터가 직접)가 `triage` 스킬로 분류하고, 필요 시 agent brief와 **브랜치 계획 초안**(브랜치명·base·범위)을 쓴다. 완료: 이슈 번호·수용 기준·브랜치 계획이 정해졌다.
2. **이슈 워크트리 준비** — 오케스트레이터가 `docs/agents/team.md`의 이슈 워크트리 생성 명령으로 이슈 워크트리(= 이슈 브랜치)를 만들고, 출력에서 확인한 워크트리 selector를 다음 워커 스폰에 쓴다. 완료: 이슈 워크트리의 branch·path·selector가 확보됐다.
3. **구현·검증** — `implementer` 워커가 그 워크트리에서 구현+테스트하고 커밋한다. 이어서 `verifier` 워커가 독립 검증한다. 완료: 검증 결과가 기록됐다.
4. **PR 초안 승인** — `git-manager` 워커가 초안을 쓰고 오케스트레이터가 사용자에게 제시한다. 완료: 사용자의 명시적 승인("진행/열어/승인")을 받았다.
5. **PR 생성** — `git-manager` 워커가 push 후 `gh pr create`로 PR을 연다. 완료: PR URL이 생겼다.
6. **리뷰** — PR 생성 직후 `code-reviewer` 워커를 스폰해 1회 리뷰한다(`skip-agent-review` 라벨이면 생략). REQUEST_CHANGES면 작업 소유자가 수정하고 1회 재리뷰한다. 완료: `Verdict: APPROVE`.
7. **머지·머지 후 정리** — 사용자가 "머지해"라고 지시하고 APPROVE가 유효하면 `git-manager` 워커가 이슈 워크트리에서 `gh pr merge <번호> --squash --delete-branch`로 원격 squash merge와 원격 브랜치 삭제를 수행한다. 이어 오케스트레이터가 머지 후 로컬 정리(`orca worktree rm`, `main` worktree에서 `git pull --ff-only`, 남은 로컬 브랜치 정리)를 수행한다. 사용자가 GitHub UI에서 직접 머지해도 된다. 완료: `main`에 반영되고 머지 후 로컬 정리까지 끝났다.

코드 변경이 없는 이슈 리뷰는 사용자가 이슈에 `ready-for-agent` 라벨을 붙이거나 코멘트로 태그하면, 다음 세션 시작 시 오케스트레이터가 스캔해 `code-reviewer` 워커에게 넘긴다.

## 워커 운영 요약

- **스폰·selector·순서·후속 작업·완료 확인**의 상세 명령과 `--environment local` 적용 범위는 `docs/agents/team.md`를 단일 기준으로 따른다.
- 오케스트레이터는 이슈 워크트리 생성과 머지 후 로컬 정리 외에 코드 수정·git 조작·리뷰 게시를 하지 않는다. 같은 이슈의 역할 워커는 앞 워커가 `worker_done`으로 끝난 뒤에만 다음 워커를 시작한다.
- `issue-triager`는 이슈 트래커(라벨·코멘트·agent brief)에 쓰기가 허용되며 코드·소스 파일과 git 상태는 쓰지 않는다.

## 하드 가드레일

- force-push는 모든 브랜치에서 금지. `main` 직접 push를 금지한다. 원격 브랜치 삭제는 `git-manager`가 머지 시 `gh pr merge --squash --delete-branch`로만 하고, 로컬 브랜치 강제 삭제(`git branch -D`)는 머지 후 로컬 정리에서 PR `MERGED`와 원격 브랜치 삭제를 확인한 오케스트레이터만 한다. `main` 최신화는 PR 전 merge, 머지 후 기본 `main` 워크트리의 `git pull --ff-only`를 쓴다.
- 초안 승인 전 PR 생성 금지. 승인 없는 머지 금지.
- 비밀·토큰·`.env`·서비스 키 커밋 금지. `data/`의 로컬 DB·로그 커밋 금지.
- `code-reviewer`는 코드를 수정하지 않는다(읽기 전용). `implementer`는 자기 PR을 리뷰하지 않는다.
- 한 PR에 여러 이슈를 섞지 않는다(chore/docs 예외).
- 실제 API 호출(`run`/`smoke`)은 사용자 승인 없이 실행하지 않는다. `--repair`도 API 호출이다.
- 모든 워커는 `--agent codex`로 시작한다(`docs/agents/team.md`). 다른 에이전트가 필요하면 사용자와 먼저 합의한다.

## 문서 지도

작업 종류에 맞는 파일을 먼저 읽는다.

- **제품 목적·범위·수집 설계·사용법** → `README.md`
- **데이터 API 제약·문서 우선순위** → `data_go_kr_specified_docs/AGENTS.md`
- **도메인 용어(글로서리)** → `CONTEXT.md`
- **이슈 생성·조회·라벨·코멘트** → `docs/agents/issue-tracker.md`
- **트리아지 상태·라벨 문자열, PR에서의 의미** → `docs/agents/triage-labels.md`
- **도메인 용어·ADR 소비 규칙** → `docs/agents/domain.md`
- **팀 구성·역할·권한·Orca 워커 스폰 규칙** → `docs/agents/team.md`
- **PR 초안 승인·리뷰 트리거/포맷·머지 절차** → `docs/agents/pr-workflow.md`
- **브랜치 모델·네이밍·커밋·머지 방식** → `docs/agents/branch-strategy.md`
- **DoD·테스트·검증·PR 크기** → `docs/agents/quality.md`
- **GitHub 설정 스냅샷·재현 명령** → `docs/agents/github-settings.md`

## Agent skills

### Issue tracker

GitHub Issues(`gh` CLI)를 쓴다. PRs as a request surface는 **no**. See `docs/agents/issue-tracker.md`.

### Triage labels

5개 정규 라벨(`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`)을 기본 문자열로 쓴다. See `docs/agents/triage-labels.md`.

### Domain docs

단일 컨텍스트다. 루트의 `CONTEXT.md`와 `docs/adr/`를 소비한다. See `docs/agents/domain.md`.

## 단계와 예고

- **Phase 1(현재)**: 로컬 Orca 오케스트레이터 + Codex 워커 + 사용자 GitHub 계정. 자기 PR 공식 approve는 불가능하므로 Verdict 코멘트가 승인 기록이고, 최종 승인·머지 결정은 사용자가 한다.
- **Phase 2(스택·CI 확정 후)**: GitHub Actions CI를 도입하고 `main` ruleset에 필수 상태 체크를 추가한다.
- Orca 자동 스케줄링은 없다. 오케스트레이터가 세션 시작 스캔과 `docs/agents/team.md`의 `worker-start` 호출로 워커를 띄운다.
