# Branch Strategy

`git-manager` Codex 워커가 유지하는 문서다. 이슈 워크트리를 운영하거나 PR을 열기 전에 읽는다. 변경은 PR로만 한다.

## 모델: 트렁크 기반

- `main`은 항상 배포 가능한 단일 trunk다. `develop`/`release` 상시 브랜치는 두지 않는다.
- 모든 작업은 `main`에서 만든 수명 짧은 작업 브랜치에서 한다.
- 머지는 squash 1커밋. 원격 브랜치는 `git-manager`가 머지 시 `gh pr merge --squash --delete-branch`로 삭제하고, 로컬 워크트리·브랜치와 `main` 최신화는 오케스트레이터가 머지 후 정리한다.

## 브랜치 네이밍

`{type}/{이슈번호}-{kebab-slug}`

| type | 용도 | 예 |
|---|---|---|
| feat | 기능 | `feat/12-collector-resume` |
| fix | 버그 | `fix/34-quota-ledger-reset` |
| chore | 설정·잡일 | `chore/5-setup-ci` |
| docs | 문서 | `docs/7-agent-team-policy` |
| refactor | 리팩터링 | `refactor/21-window-split` |
| test | 테스트 보강 | `test/18-fetch-queue-state` |

- 이슈가 없는 chore/docs는 `{type}/{slug}`를 허용한다. 코드 PR은 이슈 번호가 필수다.
- 한 이슈에 PR이 여러 개 필요하면 `{type}/{이슈번호}-{slug}-{part}`를 쓴다.

## 이슈 워크트리

- 한 이슈는 하나의 Orca 워크트리(= 해당 이슈 브랜치)에서 진행한다. 오케스트레이터가 이슈 시작 시 Orca 워크트리 생성 권한으로 만든다. 이는 기존 로컬 checkout의 브랜치 전환이 아니며, 생성 명령·selector 사용법은 `docs/agents/team.md`를 단일 기준으로 따른다.
- `git-manager` Codex 워커는 그 이슈 워크트리 안에서 브랜치 계획을 확정하고, 커밋 이력 정리·PR 전 `main` 최신화 merge·push·PR 생성·업데이트·squash merge·원격 브랜치 삭제를 담당한다. 머지는 `gh pr merge <번호> --squash --delete-branch`로 수행하며, 이슈 워크트리에서 `main`으로 checkout하거나 `main`을 pull하지 않고 로컬 이슈 브랜치 삭제도 시도하지 않는다. 새 이슈 브랜치를 만들거나 다른 로컬 checkout으로 전환하지 않는다.
- 머지 후 로컬 정리(이슈 워크트리 제거, `main` worktree의 `git pull --ff-only`, 남은 로컬 브랜치 정리)는 `git-manager`의 머지 완료 보고 후 오케스트레이터가 수행한다. 명령·순서는 `docs/agents/team.md`를 단일 기준으로 따른다.
- 서로 독립적인 이슈는 별도 Orca 워크트리에서 병렬로 진행할 수 있다. 생성 명령과 selector는 `docs/agents/team.md`를 따르며, 같은 워크트리나 같은 파일을 두 쓰기 워커가 동시에 수정하지 않는다.

## 이슈별 브랜치 계획

`issue-triager`가 `ready-for-agent` 브리프를 쓸 때 아래 블록을 **초안**으로 포함한다.

```markdown
**Branch plan**
- branch: `feat/12-collector-resume`
- base: `main`
- scope: `scripts/collect_data_go_kr.py`, `tests/**`
- 머지 기준: 로컬 검증 통과, 리뷰 APPROVE
```

`git-manager` Codex 워커가 이 초안이 전략과 맞는지 확인·수정해 확정한다.

## 커밋

- Conventional Commits: `<type>(<scope>): <한국어 설명>`. 예: `feat(collector): 목록 윈도우 분할 재개 추가`
- 커밋은 논리 단위로 나누고, WIP 커밋은 PR 전에 정리한다.
- 커밋 메시지에는 변경 이유를 적는다.

## PR과 머지

- PR 제목도 Conventional Commits 형식을 따른다.
- base는 `main`. PR 전 `main` 최신화는 `git-manager`가 **merge**로 처리한다(force-push 금지). 머지 후 기본 `main` 워크트리의 `git pull --ff-only origin main`은 오케스트레이터가 수행한다.
- 머지: squash. `main` 직접 push는 금지한다. 브랜치 강제 삭제(`git branch -D`)는 머지 후 로컬 정리에서 PR `MERGED`와 원격 브랜치 삭제를 확인한 오케스트레이터만 한다. force-push는 모든 브랜치에서 금지한다(`docs/agents/github-settings.md`).
- PR 크기: 400 changed lines/20 files 이하 권장. 넘으면 분할을 검토한다. 문서 전용 변경은 400줄을 넘어도 분할 의무가 없다(권고).

## 직렬화

- 한 이슈 워크트리에서는 한 번에 하나의 쓰기 워커만 실행한다. 앞 워커가 `worker_done`으로 끝난 뒤 다음 역할 워커를 스폰한다. 역할 순서·스폰 명령은 `docs/agents/team.md`를 따른다.
- 오케스트레이터는 이슈 워크트리 생성과 머지 후 로컬 정리 외에 push·PR·merge 실행·기존 로컬 checkout의 브랜치 전환 등 git 이력 조작을 하지 않는다.
