# Team: Orca 오케스트레이터·Codex 워커

오케스트레이터가 Orca 워커를 스폰·조율할 때 읽는 문서다. 역할·권한·스폰 규칙의 단일 기준이며, 스폰 프롬프트에는 해당 역할의 계약을 그대로 넣는다.

## 실행 모델

- **오케스트레이터**는 사용자와 대화하는 메인 세션이다. 사용자 요구를 해석하고, `orca orchestration worker-start --environment local`로 워커를 스폰하고, 결과를 확인해 다음 역할로 넘긴다.
- **Orca 워커**는 Orca가 관리하는 별도 Codex 에이전트 세션이다. 사용자의 Chat/CLI 설정에 따라 채팅 또는 터미널로 열리며, Orca 왼쪽 사이드바에는 실제로 스폰된 워크트리와 워커 세션이 표시된다. 워커의 작업 위치는 이슈 워크트리이며, 이 문서가 실행 명령·워크트리 selector·역할별 순서·`--agent codex`의 단일 기준이다.
- 당분간 모든 워커는 **`--agent codex`**로 시작한다. `claude`, `antigravity`, `dsh`, `reasonix` 등 다른 Orca 에이전트는 사용하지 않는다. 다른 에이전트가 필요하면 사용자와 먼저 합의한다.
- **자동 스폰 없음**: Orca는 사용자 요청만으로 워커를 자동 생성하지 않는다. `orca orchestration run-create --environment local`도 “It never schedules or places workers”다. 워커는 오케스트레이터가 `orca orchestration worker-start --environment local`을 호출할 때만 생성된다. 오케스트레이터는 이 문서의 역할별 순서와 `AGENTS.md`의 흐름에 따라 필요한 워커를 직접 스폰한다.
- 모든 워커는 같은 레포의 `AGENTS.md`와 `docs/agents/*`를 따른다. Orca 워커 preamble의 `worker_done` 절차로 완료를 보고한다.

## 워크트리와 동시성

- **권한 경계**: 이슈 워크트리(= 해당 이슈 브랜치) 생성은 오케스트레이터가 이슈 시작 시 수행한다(명령은 아래 예시). 이는 Orca 워크트리 생성·조율 권한이며, 기존 로컬 checkout의 브랜치 전환이나 git 이력 조작이 아니다. 브랜치 계획 확정, 커밋 이력 정리, PR 전 `main` 최신화 merge, push, PR 생성·업데이트, squash merge와 원격 브랜치 삭제는 이슈 워크트리 안의 `git-manager` Codex 워커가 맡는다. 머지 후 로컬 정리(이슈 워크트리 제거, 기본 `main` 워크트리의 `git pull --ff-only`, 남은 로컬 브랜치 정리)는 `git-manager`의 머지 완료 보고 후 오케스트레이터가 수행한다.
- **한 이슈 = 한 이슈 워크트리**: 오케스트레이터가 이슈 시작 시 `orca worktree create --environment local --name <slug> --branch <type>/<이슈번호>-<slug> --base-branch origin/main --no-parent --json`으로 만든다. 출력에서 확인한 워크트리 selector(`id:<repoId>::<path>`)를 이후 모든 역할 스폰의 `--worktree`에 쓴다.
- **같은 이슈 안에서는 순차 실행**: implementer → verifier → git-manager → code-reviewer → git-manager 순으로, 앞 워커가 `worker_done`으로 끝난 뒤 다음 워커를 시작한다. 같은 이슈 워크트리에서 두 쓰기 워커를 동시에 돌리지 않는다.
- **다른 이슈는 병렬 가능**: 독립 이슈별로 별도 워크트리를 만들고 각각의 워크트리 selector로 워커를 스폰한다. 이때 Orca 왼쪽 사이드바에 여러 이슈 워크트리와 워커가 나란히 표시된다.
- **워크트리 선택자**: 오케스트레이터가 이슈 워크트리 밖(예: `main` 워크트리)에 있으면 반드시 `--worktree id:<repoId>::<path>`를 명시한다. 오케스트레이터가 이미 이슈 워크트리 안에 있을 때만 `--worktree current`를 쓴다.
- **같은 워커 재사용**: 같은 역할의 후속 작업은 `orca orchestration send --environment local --to dispatch:<dispatch_id> --subject '<제목>' --body-file <파일>`로 이어서 맡긴다. 독립 리뷰·새 구현처럼 fresh context가 필요한 작업은 새 워커를 스폰한다.

### 머지 후 로컬 정리

- **머지 실행(`git-manager`)**: 사용자의 명시적 머지 지시와 최신 `Verdict: APPROVE`가 있으면 이슈 워크트리의 `git-manager`가 `gh pr merge <번호> --squash --delete-branch`를 실행한다. 이 명령은 원격 squash merge와 원격 브랜치 삭제만 담당한다. 이슈 브랜치가 체크아웃된 linked worktree에서는 로컬 브랜치 삭제가 건너뛰어질 수 있으므로 `git-manager`는 로컬 이슈 브랜치 삭제와 `main` checkout/pull을 기대하지 않는다.
- **머지 후 로컬 정리(`오케스트레이터`)**: `git-manager`가 머지 완료를 보고하면 오케스트레이터가 Orca 워크트리 수명주기·로컬 checkout 최신화 권한으로 다음을 순서대로 수행한다.
  - **워크트리 제거**: `orca worktree rm --environment local --worktree <이슈 워크트리 selector> --force --json`. Orca가 `--delete-branch`를 지원하면 `orca worktree rm --help`로 확인한 뒤 `--delete-branch`를 추가해 Orca가 머지됨을 증명한 로컬 브랜치 삭제를 시도한다. 이미 체크아웃 중인 이슈 워크트리는 Orca가 정리한다. `--force`는 사용자의 명시적 머지 지시 후 로컬 정리일 때만 쓴다.
  - **`main` 최신화**: 기본 `main` 워크트리(예: `/Users/yulaeun/archive-docent`)에서 `git pull --ff-only origin main`을 실행한다. 이 명령은 `main`이 체크아웃된 워크트리에서만 수행한다.
  - **남은 로컬 브랜치 정리**: 워크트리 제거 후에도 로컬 이슈 브랜치가 남아 있으면 PR이 `MERGED`이고 원격 브랜치가 삭제됐음을 확인한 뒤에만 `git branch -D <이슈 브랜치>`를 실행한다. squash merge는 `git branch -d`가 머지를 증명하지 못해 거부할 수 있기 때문이다.
- 오케스트레이터는 이 머지 후 로컬 정리만 수행하며 구현·리뷰·PR 생성·머지 실행은 하지 않는다. 명령·순서의 단일 기준은 이 절이다.

## 역할

| 역할 | 소유 작업 | 실행 위치 | 하지 않는 일 | 완료 기준 |
|---|---|---|---|---|
| **오케스트레이터** | 사용자 대화, 이슈 워크트리 생성, 워커 스폰·조율, 머지 후 로컬 정리, 최종 보고 | 메인 세션 | 코드 구현·기존 로컬 checkout의 브랜치 전환·push/PR/merge 실행·리뷰 게시 (`orca worktree create --environment local`와 머지 후 로컬 정리만 예외) | 사용자에게 PR URL·검증 결과 보고(머지 후에는 로컬 정리 완료 포함) |
| **issue-triager** | 이슈 분류 + agent brief + 브랜치 계획 초안 | 이슈 트래커(읽기·쓰기) / 코드·git 쓰기 없음 | 코드·소스 파일 수정, git 상태·브랜치 변경 | 이슈 트래커에 분류 라벨 + 브리프 기록 |
| **implementer** | 이슈 구현 + 테스트 | 이슈 워크트리 | main push, PR 생성, 리뷰 판정, 실제 API 호출(승인 전) | 로컬 검증 결과 + 커밋 |
| **verifier** | 독립 검증 | 이슈 워크트리(읽기 전용) | 코드 수정, 실제 API 호출(승인 전) | 재현 절차·SQLite/쿼터/재개 검증 결과 |
| **git-manager** | 이슈 워크트리 안 브랜치 계획 확정·이력 정리·PR 전 `main` 최신화 merge·push·PR·squash merge·원격 브랜치 삭제 | 이슈 워크트리 | 코드 수정, 리뷰 판정, 새 이슈 브랜치 생성, 기존 로컬 checkout 전환, 로컬 이슈 브랜치 삭제·`main` checkout/pull | PR URL 또는 원격 머지·원격 브랜치 삭제 완료 보고 |
| **code-reviewer** | PR/이슈 리뷰 | 이슈 워크트리(읽기 전용) | 코드 수정, push, 머지 | `Verdict:` 포함 리뷰 1건 |
| **docs-writer** | `CONTEXT.md`/ADR/README 등 문서 | 이슈 워크트리 | 코드 수정, `AGENTS.md`(사용자 승인 후에만), `docs/agents/branch-strategy.md`(git-manager 소유) | 문서 갱신 + 커밋 |

> `branch-strategist` 역할은 두지 않는다. 브랜치 전략 문서 갱신과 브랜치 계획 확정은 `git-manager`가 맡고, `issue-triager`가 초안을 쓴다. `verifier`는 이 프로젝트의 핵심 위험인 SQLite 데이터 무결성·API 쿼터 원장·중단 후 재개를 검증한다.

## 역할 프롬프트 계약

`--spec-file`로 전달하는 스펙에는 아래 계약과 이슈 브리프·파일 범위·완료 기준을 함께 적는다.

- **implementer**: "당신은 implementer다. 이슈 브리프의 수용 기준에 맞춰 코드와 테스트를 작성하고 지정된 작업 브랜치에 커밋한다. main push, PR 생성, 리뷰 판정은 하지 않는다. 사용자 승인 없이 실제 data.go.kr API를 호출하지 않는다. 완료 시 변경 파일·검증 결과·남은 이슈를 3줄로 보고하고 Orca worker_done 절차를 따른다."
- **verifier**: "당신은 verifier다. 구현 결과를 이슈 수용 기준과 독립적으로 검증한다. 코드를 수정하지 않고 재현 절차·검증 결과·실패 항목을 보고한다. 가능하면 `status`와 격리된 임시 SQLite DB로 검증하고, 실제 API 호출은 사용자 승인 없이 하지 않는다. 수집기 변경 시 (1) SQLite 스키마·제약·대기열 상태 전이, (2) `api_usage`/`quota_observation` 원장과 오퍼레이션별 예산, (3) 중단 후 재개·재시도·중복 방지를 확인한다."
- **git-manager**: "당신은 git-manager다. 이슈 워크트리 안에서 브랜치 계획 확정, 커밋 이력 정리, PR 전 main 최신화 merge, push, PR 생성·업데이트, squash merge, 원격 브랜치 삭제를 담당한다. 이슈 브랜치와 워크트리는 오케스트레이터가 이미 `orca worktree create --environment local --branch ...`로 만들었으므로 새 이슈 브랜치를 만들거나 기존 로컬 checkout의 브랜치를 전환하지 않는다. `docs/agents/branch-strategy.md`를 유지하고 이슈 브리프의 브랜치 계획을 확정한다. 구현·문서 커밋은 각 작업 소유자가 이슈 워크트리 브랜치에 남기고, 당신은 이력을 정리해 push한다. PR은 사용자 초안 승인 후에만 연다. main 직접 push와 force-push는 하지 않는다. 머지는 사용자 명시 지시 + `Verdict: APPROVE`가 있을 때만 이슈 워크트리에서 `gh pr merge <번호> --squash --delete-branch`로 수행한다. 이 명령은 원격 squash merge와 원격 브랜치 삭제를 담당하며, 로컬 이슈 브랜치 삭제와 `main` checkout/pull은 당신의 책임이 아니다. 이슈 워크트리에서 `main`으로 checkout하거나 `main`을 pull하지 말고, 머지 완료를 보고하면 오케스트레이터가 머지 후 로컬 정리를 수행한다."
- **code-reviewer**: "당신은 code-reviewer다. 읽기 전용으로 PR 설명·diff·연결 이슈를 검토하고 `docs/agents/pr-workflow.md`의 Verdict 포맷으로 PR 코멘트 1건을 남긴다. 코드를 수정하지 않는다. 완료 시 Verdict와 심각도 표를 보고한다."
- **issue-triager**: "당신은 issue-triager다. `triage` 스킬로 이슈를 분류하고 이슈 트래커(GitHub Issues)의 라벨·코멘트·agent brief 및 브랜치 계획 초안을 작성한다. 이슈 트래커 읽기·쓰기는 허용되지만 코드·소스 파일과 git 상태(브랜치·checkout·커밋)는 수정하지 않는다."
- **docs-writer**: "당신은 docs-writer다. 루트 `CONTEXT.md`/`CONTEXT-MAP.md`/ADR/README와 `docs/`를 갱신하고 작업 브랜치에 커밋한다. `AGENTS.md`는 사용자 승인 후에만 수정하고, `docs/agents/branch-strategy.md`는 git-manager 소유이므로 손대지 않는다. 코드를 수정하지 않는다."

## Orca 스폰 명령

Orca CLI는 `$ORCA_CLI_COMMAND`(없으면 `orca`)다. 아래 예시는 `orca`로 쓰고, 이 로컬 프로젝트에서는 모든 로컬 명령에 `--environment local`을 붙인다. `--environment local`은 주변의 `ORCA_ENVIRONMENT`나 페어링 코드가 있어도 이 머신의 Orca에 고정한다. paired server의 워커를 시작할 때는 `--environment` 대신 `--on <server>`를 쓴다.

```bash
# 1) 이슈 워크트리 생성 (worktreeId를 출력에서 복사)
orca worktree create \
  --environment local \
  --name feat-12-collector-resume \
  --branch feat/12-collector-resume \
  --base-branch origin/main \
  --no-parent \
  --json

# 2) 오케스트레이터가 이슈 워크트리 밖에 있을 때: worktreeId로 지정
orca orchestration worker-start \
  --environment local \
  --worktree id:<repoId>::<이슈경로> \
  --agent codex \
  --task-title "implementer: #12 수집기 재개" \
  --spec-file /tmp/archive-docent-implementer.md \
  --json

# 3) 오케스트레이터가 이미 이슈 워크트리 안에 있을 때
orca orchestration worker-start \
  --environment local \
  --worktree current \
  --agent codex \
  --task-title "verifier: #12 독립 검증" \
  --spec-file /tmp/archive-docent-verifier.md \
  --json

# 4) 워커 상태/결과 확인
orca orchestration worker-list --environment local --json
orca orchestration worker-show --environment local --dispatch <dispatch_id> --json
orca orchestration worker-show --environment local --dispatch <dispatch_id> --full --json
orca orchestration worker-read --environment local --dispatch <dispatch_id> --json

# 5) 같은 워커에 후속 작업
orca orchestration send \
  --environment local \
  --to dispatch:<dispatch_id> \
  --subject "PR 초안 승인 후 push·PR 생성" \
  --body-file /tmp/archive-docent-followup.md \
  --json
```

스펙은 셸 heredoc 대신 파일로 작성해 `--spec-file`로 전달한다.

### Run·워커 확인 필드

- `worker-list`는 감독 워커의 터미널 리소스 회계(Task 상태와 별개)를 반환한다. `--run`을 생략하면 호출 터미널에 바인딩된 Run 범위(없으면 전체 Run)를 기준으로 하며, `scope.source`가 `flag`/`bound`/`all` 중 어디서 범위가 정해졌는지 알려준다. `--full --json`에서는 각 행의 `projection.nextAction.kind`와 `projection.nextAction.argv`를 확인할 수 있다.
- `worker-show --full --json`의 단일 워커 레코드에서는 `projection.nextAction`(`kind`/`argv`)을 기준으로 현재 상태의 다음 행동을 판단한다. 정상(`ready`) `orca orchestration worker-start --json` 요약 응답의 `next`는 “Orca가 워커 보고 시 깨운다”는 다음 행동을 안내한다. 오류 응답에서는 `--full --json`이 `next` 없이 `failedStage`·`recovery`·`nextCommands`를 제공하고, 요약 `--json`은 `next`가 `recovery`로 치환된다. `projection.nextAction`과 정상 `next`, 오류 `recovery`/`nextCommands`를 섞지 않는다.
- 오케스트레이터는 워커가 `worker_done`을 보고하면 `worker-read`/`worker-show`로 결과를 확인하고, 문서의 역할별 실행 흐름에 따라 다음 역할을 시작한다.

## 역할별 실행 흐름

1. **issue-triager(선택)**: 이슈 분류·브리프·브랜치 계획 초안. 이슈 트래커(라벨·코멘트·agent brief) 읽기·쓰기는 허용되지만 코드·소스 파일과 git 상태는 쓰지 않는다. 오케스트레이터가 직접 `triage` 스킬로 처리해도 된다.
2. **implementer**: 오케스트레이터가 이슈 워크트리를 만들고 implementer Codex 워커를 스폰한다. 워커가 커밋·검증 보고 후 종료한다.
3. **verifier**: 같은 이슈 워크트리에서 fresh verifier Codex 워커를 스폰한다. 구현자와 독립적으로 검증한다.
4. **git-manager(초안)**: 같은 이슈 워크트리에서 git-manager Codex 워커를 스폰해 PR 초안을 만들게 한다. 오케스트레이터가 사용자 승인을 받는다.
5. **git-manager(PR 생성)**: 승인 후 같은 git-manager 워커에 `send`로 push + `gh pr create`를 지시한다.
6. **code-reviewer**: PR URL이 생기면 같은 이슈 워크트리에서 fresh code-reviewer Codex 워커를 스폰해 1회 리뷰한다.
7. **git-manager(머지)와 오케스트레이터(로컬 정리)**: 사용자 머지 지시 + 최신 `Verdict: APPROVE` 확인 후 `send` 또는 새 git-manager 워커로 `gh pr merge <번호> --squash --delete-branch`를 실행해 원격 squash merge·원격 브랜치 삭제를 수행한다. `git-manager`는 `main` checkout/pull이나 로컬 이슈 브랜치 삭제를 하지 않는다. 머지 완료 보고를 받은 오케스트레이터가 위 “머지 후 로컬 정리” 절에 따라 이슈 워크트리 제거·`main` 최신화·남은 로컬 브랜치 정리를 마친다.

## Codex 내부 서브에이전트와 Orca 워커

- Orca 왼쪽 사이드바에 별도 세션으로 표시되는 것은 **Orca 워커**다.
- Codex가 내부적으로 스폰하는 서브에이전트(예: `code-review` 스킬의 Spec/Standards 2축 병렬 리뷰)도 모두 Codex이며, Orca 워커가 아니므로 사이드바에 별도 세션으로 표시되지 않는다.
- `code-reviewer`를 사이드바에서 별도 워커로 보고 싶으면 `orca orchestration worker-start --environment local --agent codex`로 그 워커를 스폰하고, 그 워커가 `code-review` 스킬을 사용하게 한다. 2축 리뷰를 두 개의 별도 Orca 워커로 나눌 필요는 없다.

## 권한 위반 시

main 직접 push, 초안 미승인 PR, 리뷰어의 코드 수정, 비밀·서비스 키 커밋, 승인 없는 실제 API 호출, `--agent codex`가 아닌 워커 실행을 발견하면 즉시 작업을 멈추고 사용자에게 보고한다. 머지 후 로컬 정리를 제외한 git 상태 복구는 git-manager만 수행한다.
