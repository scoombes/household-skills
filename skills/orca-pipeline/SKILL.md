---
name: orca-pipeline
description: Runs Sean's per-story Orca pipeline (investigate, plan, implement, PR panel review, merge) with his seat model/effort rules, merge gates, panel review rules, cleanup gates and test standard. Use whenever the orchestration skill is engaged or any `orca orchestration` command is about to run; it is the mandatory companion to `orchestration`, which owns the raw command surface.
---

# Orca Pipeline

Load `orchestration` first and run `orca skills get orchestration` for the version-matched commands.
This is the per-story pipeline. For an epic with 2+ stories, load `coordinating-epics` first: one Epic
Coordinator (EC), one Story Coordinator (SC) per story, each SC running this pipeline. Never run a
multi-story epic from one coordinator.

Coordinators: if Sean, your brief or your coordinator says night mode is on, load `night-mode`
(`~/.agents/skills/night-mode/SKILL.md`). Every new SC or PC brief names the current on/off state; seats
receive the rules their job needs in their brief.

Terms: **coordinator** = EC, PC or SC; this pipeline is run by an SC. **Seat** = one agent launched for
one job (investigator, plan author, plan reviewer, implementer, fix, astra analysis, baseline check,
panel reviewer, verification). **Head** = the PR's current commit sha. **Work dir** = `~/household/agent-work/<TICKET>/`.

Reference files (read when the stage needs them; give seats the path):
- [reference/roles.md](reference/roles.md): EC/PC/SC differences, what every role hands back,
  planning via a PC, replacing a coordinator that does seat work.
- [reference/panel-review.md](reference/panel-review.md): reviewer rules: inputs, evidence, scope,
  severity, finding format. Give reviewers this path.
- [reference/panel-coordinator.md](reference/panel-coordinator.md): outcomes, proportion, disagreement,
  CRITICAL halt, round checklist.
- [reference/test-standard.md](reference/test-standard.md): what makes a test count.
- [reference/hous-commands.md](reference/hous-commands.md): the `hous` commands seats use instead of their own
  helpers (test output, gate logs, mutant lists, exit 74 and 75); which parts are for coordinators only.
- [reference/repo-testing.md](reference/repo-testing.md): the eight repos' proof and full-evidence lanes,
  counts, time, historical proof, mutation tool selection and status (Stryker for API, `hous mutantkit` for iOS), evidence
  retention, and the policy version (testing-guidance-v1) with its adoption and transition procedure.

## Coordinators never do the work

A coordinator reads, decides, launches and releases seats, and reports. Everything that produces work
goes to a seat.

A coordinator may:
- Read code, logs, PRs and plans, only enough to brief seats and decide on their results.
- Write its own files: briefs, ledger, `status.md`, handover, decision notes.
- Post decision comments on PRs; mark PRs ready; merge with `hous pr merge` (SC only).
- Message Sean directly (plain text, per [roles.md](reference/roles.md)).

A coordinator may not:
- Edit, create or delete repo files; commit, push or rebase; edit PR content. Not even one character.
- Run tests or `hous ci` as evidence.
- Write plans, investigations, reviews, findings, packages or docs.
- Take over a stalled or failed seat's work. Launch a fresh seat instead.

Why: work a coordinator does itself skips cross-vendor review, logs, the test budget and the panel,
and it burns the coordinator's context.

Self-check before any tool call that writes outside your own files or runs a test: this is a seat's
job; launch one. Seats never message Sean. Role differences and the drift procedure:
[reference/roles.md](reference/roles.md).

## Product, architecture and UX decisions

Sean: "I dont always want the reccommended I want the best decsion for the product long term not the simplest becasue I know its common for agents to try and pick the easy route.. I would rather pay the cost penalty now and make the correct product decision, that includes archetecture decisions and UX decisions we should be sure we are always going with the best UX decision. Even if its not an option you can decide that its whats best."

Choose the best long-term product, architecture and UX option. Challenge a recommended label; it is not a
reason. You may choose an option that was not offered. When bringing options to Sean, recommend the best
long-term choice and explain the trade-off. Proportion governs review churn: test requests, implausible
edge cases and extra machinery. It is not a reason to leave a UX residual just because that is cheap.

## Every seat brief includes

- Do NOT send heartbeats. Message the coordinator only for ask, escalation or worker_done. Pass this down.
- No `pkill`/`killall`/kill-by-pattern; stop only PIDs you started.
- Use housetools (`hous --help`; guide `~/household/housetools/AGENTS.md`): `hous test|up|down` for
  local checks, `hous pr status|wait|merge|logs --task <id>` for merge gates (App token only), `hous worker
  start|status` for seats. `hous ci` is not one rule for every repo: in a repo with a pull-request
  workflow it is local debugging parity, not merge evidence (the evidence is GitHub CI on the head);
  household-translations and household-site run it natively as their local gate; housetools and ios-e2e
  refuse it, so housetools' gate is the full host `hous test` plus the documented specialized suites that
  apply, and ios-e2e's is its local `hous test` gate plus any explicit `hous e2e run <suite>` its proof table
  names ([repo-testing.md](reference/repo-testing.md)).
- Use the `hous` commands in `~/.agents/skills/orca-pipeline/reference/hous-commands.md` instead of writing
  your own helper. Seats still end their turn after an ask; that file is not how a seat waits for a reply.
- PRs open as DRAFT and stay draft until both reviewers APPROVE. GitHub CI runs on every push to the draft
  (household-api, household-infra, household-ios, household-web). household-translations, household-site,
  housetools and ios-e2e have no pull-request workflow: their evidence is the local full gate for the head
  ([repo-testing.md](reference/repo-testing.md); log requirement below). ios-e2e has no GitHub workflow at all,
  so its journeys never run in a GitHub check or `hous ci`.
- A finite proof table: for each changed risk, the actual caller, the cheapest faithful layer, any UI/live
  fidelity and its cost, the evidence and its owner ([test-standard.md](reference/test-standard.md) item 1),
  the plan's separate counts of lower-layer changed rules and UI/live scenarios plus expected actual new
  tests, and the time authority ([repo-testing.md](reference/repo-testing.md), Counts, time and authority).
  Each brief also names the testing policy version in force: testing-guidance-v1 or a pinned older snapshot
  (repo-testing.md, Adoption and transition). A
  fix-round brief adds proof only for a changed risk or a demonstrated gap; another round is not a reason
  to rerun or add proof.
- Any seat that touches AWS, household-infra code, a gate package or DNS: load the `operating-household-aws`
  skill first; it owns every AWS rule.
- Never print a private state file, even masked: read named fields only. Cookies live in a separate 0600
  file from the ids other seats read.
- Never `pgrep -f` a pattern your own wait loop contains. No plain `git fetch/pull/push/ls-remote/clone`: wrap
  every git network command and every `gh` call in `agent-token run`.
- Implementer and fix seats: follow test-standard.md, and include the log requirement for the repo's lane,
  with the real path filled in. For a PR in any repository whose proof table requires a `hous e2e run`
  journey, also include this journey rule, which applies in either lane:
  > ios-e2e journeys are separate from the repo's gate. Run one only when the PR's proof table requires it, by an
  > explicit `hous e2e run <suite> --task <TICKET>` (never `hous ci`, never a GitHub workflow, never a hidden
  > child of `hous test`). The refs are fetched from GitHub, so push first and pass the exact pushed head
  > (`--e2e-ref <40-hex sha>` for an ios-e2e PR, likewise `--ios-ref` and `--api-ref`); the default is `main`.
  > Report the run's `~/household/agent-work/ios-e2e/<run-id>/` path (`report.json`, `report.md`, safe
  > `logs/` and `attachments/`) and its three resolved SHAs in worker_done and on the PR. Exit 0 means every
  > selected method passed and cleanup completed; a nonzero exit or a skipped or missing method is incomplete
  > evidence (exit 75: the simulator lock or load was busy and nothing started). The journey report is bound to
  > the versions it names, whatever the PR's repository; only an ios-e2e PR also needs ios-e2e's full local
  > gate. The repo's own gate (its CI run, or its full local gate) is always at the current head; a report for
  > another head counts only with the complete historical-proof record
  > ([repo-testing.md](reference/repo-testing.md), Historical targeted proof), and is rejected if any input
  > changed or is uncertain. Never copy a raw result bundle or private state into the PR, and never delete a run
  > folder (retention: [repo-testing.md](reference/repo-testing.md), Evidence capture and retention).

  The log requirement for the repo's lane:
  > Repos with a pull-request workflow (household-api, -infra, -ios, -web). Before worker_done: `git fetch`
  > and rebase onto the tip of `origin/main`, push the draft PR through the App, then run
  > `hous pr wait <n> --task <id> --ci-only --timeout 3600`. Exit 1 with a `failing job:` line (red):
  > fix, commit, push, wait again; every new head needs its own green run. Exit 3 (timed out): wait again
  > once; a second timeout: escalate with the pending or not-run checks it lists (or its timeout detail). Exit 1 without a
  > `failing job:` line: escalate. Any other exit: escalate. Exit 0 (green): run
  > `hous pr logs <n> --task <id> --out ~/household/agent-work/<TICKET>/logs/<40-hex head sha>/` (one file per
  > job, each starting with `command:`, `commit:`, `exit code:` (the job's conclusion, `success` when green),
  > `start:`/`end:`, the run and job URLs, `source:`). Post one line per job on the PR: sha, job, conclusion,
  > test count (read from the runner summary in that job's log; `n/a` where the job runs no test runner).
  > Report the log folder path and the run URL in worker_done. Never run `hous ci` as the evidence here; it is
  > a local parity check for debugging. A gate log is for exactly that head: it never carries over from an old
  > head, including across a rebase.

  > Repos with no pull-request workflow (household-translations, household-site, housetools, ios-e2e). Before
  > worker_done, run the repo's full local gate on your final commit (every fix round too; a new commit needs
  > new logs): household-translations `hous ci --web <checkout> --ios <checkout>` (record both client SHAs),
  > household-site `hous ci`, housetools the full host `hous test` plus the documented full specialized suites
  > that apply (housetools has no `hous ci` capability), ios-e2e its local `hous test` (the tooling gate:
  > manifest check, host tests and build-for-testing of its one UI target, zero journeys; ios-e2e has no `hous
  > ci`). Pass `--task <TICKET> --suite <suite>` to `hous test` and
  > `hous ci`: each run's complete output, untrimmed, goes to
  > `~/household/agent-work/<TICKET>/logs/<40-hex sha>/<suite>.log`, starting with `command:`, `commit:`,
  > `exit code:` (the command's exit code, `0` when green), `start:`/`end:` (UTC). It refuses to overwrite: a
  > rerun at the same head takes a new `--suite`; keep both logs, and name the deciding log and the failed
  > log's reason on the PR line. A failed log still needs that reason; a rerun is not a way to bury a real
  > failure. A dirty worktree lands in `<sha>-dirty/`, which is not evidence for the head: commit first.
  > housetools' `test:docker` and `selftest` have no log flag: save their output to that same path with that
  > same header by hand. Post one line per suite on the PR: sha, test count, pass/fail, exit code. Report the
  > log folder path in worker_done. Never keep private state in a log; evidence that cannot be made safe is
  > incomplete.

  Include these two paragraphs verbatim:
  > Keep working until everything the task asks for is done, and only stop to ask when you can't go on
  > without the coordinator or before a risky step. Never end a turn with a summary that announces the
  > next step; do the step. End only with worker_done, an ask, or an escalation.
  >
  > When the work the task asks for is done and checked, stop and report. Don't add features, tests,
  > files, docs or refactors that weren't asked for. If you think one would help, mention it in your
  > report instead of doing it.
- Reviewer seats: follow panel-review.md (give the full path).
- The Orca preamble says not to post to GitHub. If the task needs a push or draft PR, say so explicitly.

## Stages

Copy and track:
```
Story <id>:
- [ ] 1 Investigate -> investigation.md
- [ ] 2 Plan -> plan.md (approved; includes the risk table, both counts and the new-test estimate)
- [ ] 3 Implement -> draft PR + logs for head
- [ ] 4 Baseline check (parallel with 3)
- [ ] 5 PR panel -> two APPROVE verdicts on head
- [ ] 6 Untested paths resolved or on end-of-epic list
- [ ] 7 Merge + cleanup sweep
```

One Run, all Tasks created upfront with deps, one shared worktree unless files conflict.

1. **Investigate** (Claude). Live repro with real evidence before discussing fixes. Open every screenshot;
   measure frames; characterize triggers. Output `investigation.md`: root cause (file:line), mechanism,
   constraints any fix must respect. First search past sessions for the symptom, error text or file name:
   `orca search "<words>" --scope conversation --limit 10`. A hit is a lead, not evidence:
   confirm it against current code, and name the session in `investigation.md` if you used it.
2. **Plan.** Launch a PC (roles.md, Planning). It runs author `gpt-6.3-astra` (explicit effort, high unless the
   coordinator says otherwise) and a single reviewer Claude `opus` (high) until approved, gets Sean's answers
   to all open questions first (in `night-mode`, use the marked EC answers and routing in roles.md), and hands back the final `plan.md`: TDD-ordered tasks, acceptance criteria,
   the risk-to-layer table and counts ([test-standard.md](reference/test-standard.md) item 1,
   [repo-testing.md](reference/repo-testing.md)), the estimated count of new tests. The author verifies the
   investigation's claims against the code.
3. **Implement** (Claude). For an actual defect, the red regression test is committed first, then the fix
   (test-standard.md item 11). Plan deviations only when empirically forced, documented with evidence. `git fetch` and rebase onto the tip of
   `origin/main` (resolve conflicts, re-run the tests they touch), push the draft PR, wait for GitHub CI at the
   head (`hous pr wait --ci-only`), fix on red, and on green save the run's logs (`hous pr logs`). Repos with no
   PR workflow: the repo's full local gate on that commit (see the log requirement above), logs, then push and
   open the draft PR. Hand off only with the green full gate for the head. Do not merge.
4. **Baseline check** (separate seat). Independently verify every "pre-existing" or "unrelated" failure
   claim against main. A real failure on main is fixed or escalated, never waved through.
5. **PR panel.** Follow [reference/panel-coordinator.md](reference/panel-coordinator.md). Fresh Claude (`opus`,
   high) + fresh Codex (`gpt-6.2-sol`, high/xhigh) reviewer, every round; max 3 rounds per cycle; `night-mode` alone permits its one astra
   analysis and second cycle, then parks the PR.
   A required fix round addresses all retained findings from both reviewers, including non-blocking
   items. Collect remaining non-blocking review follow-ups only after both reviewers APPROVE; they
   never trigger another round. Relabeling or replanning never creates a fourth day-mode round.
   Review preparation may overlap the exact-head CI run, but no final verdict until the current-head full
   evidence and mandatory proof exist (repo-testing.md).
6. **Untested paths.** Missing critical local proof blocks merge even when no check was scheduled:
   auth, tenant, privacy, identity, destructive-operation, wrong-database, rollback, data, draft and
   pending-write proof, and any unknown-outcome write. Retain the essential UI continuity proof where
   lower layers cannot establish it. Never merge past a queued or running check, and answer "what's the
   holdup" with that check. A gap that only an environment or platform can close (device, staging, phone)
   may be a release row with an owner, the reason, the exact version set and PASS/FAIL/PENDING status;
   missing critical proof blocks the release, so the epic stays incomplete and the blocker goes to Sean.
   Other noncritical local gaps go on the end-of-epic live-verification list. Live verification runs once
   per epic, with one integrated sweep covering shared rows once: a seat exercises each listed path on the
   final head and reports PASS/FAIL per path. At night, run permitted verification that needs neither live
   AWS nor Sean; put AWS and phone rows on the final-sitting list in `coordinating-epics`. Deferred
   verification stays visibly pending, never PASS.
7. **Merge** when: both APPROVE verdicts are bound to the head, the head contains current main, GitHub CI
   passed at the head (`hous pr status` ci gate), or, for translations, site, housetools and ios-e2e, the full
   local-gate logs for the head ([repo-testing.md](reference/repo-testing.md); `hous pr status` may say "no
   remote CI configured" and cannot check those logs, so the SC does; for any PR whose proof table requires a
   `hous e2e run`, also the report of each such run), and no more pushes are planned. Main moved after the approvals: a fresh
   seat rebases onto `origin/main`. With conflicts, it is a fix round (green GitHub CI at the new head,
   `hous pr logs`; no-workflow repos: the full local-gate logs for the new head; new panel round). Without conflicts the seat pushes and posts one PR comment whose first
   line is exactly `Rebase carry-over @ <40-hex new head> from <40-hex approved head>`. After several
   rebases, still name the commit both seats approved, not the previous rebase's head: verdicts live only
   on the approved commit, so naming another head carries nothing and the PR waits for a new panel. No new
   panel. For repos with a pull-request workflow, GitHub CI on the new head is the check; no `hous ci`
   is needed. For translations, site, housetools and ios-e2e (no pull-request workflow), run the full local gate on
   the new head and save the new head's complete logs as above; a required `hous e2e run` journey report is targeted proof; it
   counts for the new head only with the complete historical-proof record, and is rejected if any input changed or is uncertain
   ([repo-testing.md](reference/repo-testing.md), Historical targeted proof). `hous pr merge` carries the approvals
   only if the change (files, added and removed lines) is identical, and otherwise asks for a new panel
   round. Then mark the PR ready (this starts no run; `hous pr merge` reuses the draft's green run at the
   head). If it needs Sean's Code Owner approval, request it with
   `hous pr status <n> --task <id> --request-review` (App token; never `gh` under Sean's login outside
   housetools). Merge with `hous pr merge <n> --task <id> --delete-branch` once zero checks are pending.
   An infra PR's merge deploys nothing: the AWS change happens in a sitting from a run sheet, with Sean's OK on
   the card.

Docs-only work (prose, guides, evidence) skips this pipeline: one medium-effort Codex reviewer checks
accuracy against raw output and reviews consistency and resource links, with no tests and no staged
red/green commits, batched per milestone; agents merge after that approval (Code Owner paths still need
Sean). Code, executable command blocks in runbooks/gate packages, and owned files get the full pipeline.
Translation JSON and site HTML are shipped data and behavior, not prose.

## Review rules

- The two-seat panel is used ONLY for the PR merge gate. Every other review (plan, spot check, artifact)
  gets exactly one reviewer.
- Always cross-vendor. Implementers are Claude, so single reviewers are Codex; plan authors are Codex, so the
  plan reviewer is Claude.
- Every round, review or fix, uses brand-new seats. Never reuse a terminal across rounds or roles.

## Seat models

Every launch names model AND effort explicitly; defaults drift. Orca rejects any effort for `haiku`
(1.4.224: "does not support effort"), so Claude seats use `sonnet` at `medium` instead. Confirm what applied
(`hous worker status`, or `launch.effective` under `result.worker.startOptions` in `orca orchestration
worker-show --dispatch <id> --json --full`; Orca 1.4.246's default concise `--json` view omits it) before relying on the seat.
State each seat's model+effort in the kickoff status.

| Tier | Claude | Codex |
|---|---|---|
| Frontier (`gpt-6.3-astra` is the plan author; otherwise Sean's opt-in is required (`night-mode` opts in only for its astra analysis seat)) | `fable` (claude-fable-5-2) | `gpt-6.3-astra` |
| Heavy (automated ceiling) | `opus` (claude-opus-5-6) | `gpt-6.2-sol` high/xhigh |
| Balanced | `sonnet` (claude-sonnet-5-6) | `gpt-6.2-sol` low/medium (fallback `gpt-6.1-terra`) |
| Fast | `haiku` (claude-haiku-5-5; not launchable as a seat, see above) | `gpt-6-luna` |

Model IDs per Anthropic's [model configuration](https://code.claude.com/docs/en/model-config): the Anthropic API
aliases `opus` and `sonnet` resolve to `claude-opus-5-6` and `claude-sonnet-5-6` on Claude Code 2.1.354 or later;
`haiku` (5.5) and `fable` (5.2) are unchanged. A seat's requested alias is not its resolved ID:
- Run `claude --version` before relying on 5.6. Older builds resolve the same alias to 5.5.
- `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL` and the other `ANTHROPIC_DEFAULT_*_MODEL`
  variables remap what an alias resolves to. A full model ID (`--model claude-sonnet-5-5`) bypasses aliases.
- When the seat's `worker_done` carries `workerSettings.runtime.model`, treat that as the resolved ID and compare
  it with the configured alias; a mismatch (for example configured `sonnet`, runtime `claude-sonnet-5-5`) means
  the alias did not resolve to the table's ID.

Claude effort (HouseHold policy):
- Never above `high` for Claude seats. At `xhigh`/`max` Sonnet starts its own review rounds and extra
  fixes, which is the over-engineering this pipeline pushes back on; Opus thinks much longer per
  turn there for gains only worth paying for when measured.
- Never `low` for implementer or fix seats: Sonnet at `low` can skip verifying its change.
- `opus`: `medium` by default; `high` for panel reviewers,
  investigators and hard or long implementation.
- `sonnet`: `medium` for well-specified tasks; `high` for harder or longer ones.

Assignment:
- PR panel reviewers, every round: `opus` (high) + `gpt-6.2-sol` (high/xhigh), regardless of diff size.
- Implementer: `sonnet` (`medium`) when the plan contains the complete code or the fix is single-file
  mechanical; `sonnet` (`high`) for multi-file/integration/debugging or prose specs; `opus` for design judgment.
- Single (non-panel) reviewers: at least balanced tier; scale to diff risk.
- Stuck fix loop: next fix seat goes one tier up (and from `medium` to `high`). At the Claude ceiling
  (`opus` high) use a fresh seat, never higher effort or frontier. Codex seats may raise effort. The `night-mode` astra
  seat analyses; a normal fix seat implements.
- Prefer fewer turns over cheaper tokens: cheap models often take 2-3x the turns on multi-step work.
- Codex: `gpt-6.2-sol` defaults to LOW effort, so always pass it. Efforts: low, medium, high, xhigh, max,
  ultra (luna tops at max). Never use hidden slugs (`gpt-reserve`, `codex-auto-review`). If the lineup
  looks stale, re-check `~/.codex/models_cache.json`.

## Launch mechanics

- Default: `hous worker start --run <run> --task <task>|--spec <text> --worktree <selector> --agent
  <claude|codex> --model <id> --effort <level> --role <role> --name <name> --seats <abs path outside any
  repo>`. It wraps `orca orchestration worker-start`, records the seat, verifies what was applied, and
  handles the Codex update prompt. `hous worker status --seats <path>` reconciles seats with Orca. Flags:
  `~/household/housetools/docs/commands.md` (`hous help worker start` is a summary).
- **Keep every seat open**, yours and any PC or SC you launch. `hous worker start` does this by default: it
  reads Orca's own record of the seat and, if the seat is not kept, exits 1 with the exact command to run. Never
  pass `--no-keep-open`. `hous worker status` shows it in the KEEP column (`kept`). A raw `worker-start` needs
  `--keep-open`. Orca closes finished workers on its own otherwise. After a power cut, seats with auto close on
  were lost and every seat with it off survived (Sean, 2026-11-03).
- It needs an existing worktree. To make one: `orca worktree create --name <n> --repo name:<repo>
  --base-branch main --no-parent`, then pass `--worktree path:<path>` (record it in the ledger).
- Custom argv only when `hous worker start` can't express it:
  - Codex: `codex --yolo -c mcp_servers={} -m <model> -c model_reasoning_effort="<effort>"`. Stuck on
    "Starting MCP servers" for 2-3 min = dead: `terminal close`, relaunch.
  - Claude: `claude --dangerously-skip-permissions --model <alias> --effort <level>`. Fresh worktrees may
    show a folder-trust prompt; send `--enter`.
  - Sequence: `terminal create` -> `terminal wait --for tui-idle` -> read the screen and confirm the home
    prompt (input during startup is silently dropped) -> `dispatch --inject` -> read back to confirm the
    task landed. On these seats `worker-release`/`worker-read` return `dispatch_not_found`; use
    `terminal close`/`terminal read`.

## Coordinator loop

- **Don't wait; end your turn.** When every open item is with a seat or with Sean, end your turn. Orca wakes
  you with each `question`, `handoff`, `escalation` and `worker_done`, and sends an `escalation` itself when a
  seat stops without reporting (tested on 1.4.319 with a killed Claude seat and a killed Codex seat). Never
  run `hous worker check --wait`, `orca orchestration check --wait` or any other mail waiter: a command that
  takes your mail hides it from you, and Orca then has nothing to wake you with.
- Read the full wake, or the full output of the `check` command it names (run it directly, nothing piped after
  it). If output was lost, replay the same request with its printed recovery command. Otherwise read the full
  inbox for the exact mailbox (`orca orchestration inbox --terminal run:<run_id> --limit 50 --full`, which takes
  nothing), increasing the limit until the last fully reconciled checkpoint is present. Process recovered mail in
  order and use message IDs to identify actions already handled. Record each handled message ID and action in
  the ledger. If an earlier action may have taken effect, reconcile its receipt or current state before
  retrying; if the checkpoint cannot be recovered, report the gap before advancing.
- Every wake is a checkpoint: act on the message, read `hous worker status --seats <path>`, then run the
  cleanup sweep. In a CRITICAL halt, skip the sweep for everything the halt covers: nothing there is closed.
- **A seat reported stopped** may still be alive. Read `worker-show` and follow its next action. Start a
  replacement only after `worker-show` reports liveness `exited`, or a successful `worker-stop` receipt confirms
  `state=stopped` and `processAction=closed_agent_terminal` for that agent. Treat `stopping`, `stop_unknown`,
  `lost`, `unverifiable` and fencing without confirmed exit as unresolved; report to your launcher, or Sean if
  you have none.
- **A coordinator waiting only on Sean** has no report to give, so Orca may tell its launcher it stopped
  without reporting. Tell your launcher first, with one escalation naming the wait. A launcher that gets
  Orca's notice reads `worker-show`: still live means resting, so leave it open; exit confirmed means replace it
  as above, and hand the pending Sean question and its open seats to the replacement.
- Don't count on `status` mail to wake anyone. Send whatever the recipient must act on, coordinator to
  coordinator too, as `--type question` or `--type handoff`.
- **One stall timer.** (Coordinators are always Claude, because this timer needs its background Bash.) A seat that hangs without dying sends nothing. While any seat is running, also while you
  hold an ask for Sean, keep exactly one `hous worker wait --seats <path> --timeout 3600` going via Bash
  `run_in_background` with a tool timeout of 3900000 ms. It reads seat state, never mail. However it ends
  (done, failed, timed out, cancelled, or exit 1 because the seat table could not be read), treat it as a
  checkpoint, not as news: read `hous worker status`, act once per dispatch, and ignore its closing advice to run
  `hous worker check`. On a timeout, look at the running seats with `worker-read` or git state. Then start the
  next timer if a seat is still running.
- Steer a running seat with `orca orchestration send --to dispatch:<id>`: a chat can take it mid-turn, otherwise it
  waits for the turn to end. Add `--interrupt` only when the seat must stop what it is doing now; the receipt
  says whether it did.
- Status to Sean at each stage transition: brief, verdict first, plain words (no internal codes), times
  in EDT. At night, routine notices also go in the wake-up report; only the waits named in `night-mode`
  stop affected work.
- Put exactly one Sean step to him at a time; parallel seats' Sean asks queue; never re-ask Sean a fact he
  already reported. In a sitting, the SC that owns it puts every Sean step and picker to him itself, in its own
  tab, never through another coordinator (`operating-household-aws` rule 11).

## Workspace card

Sean reads story progress from the Orca sidebar, so the coordinator that owns a workspace keeps its card
true. These are Orca labels, not repo changes. A failed update is not a blocker; carry on.
- At creation, on every worktree of the story: `orca reference add HOUS-xxx --worktree path:<path>`. When a
  PR opens, add its URL to that worktree the same way.
- At each stage change: `orca worktree set --worktree path:<path> --workspace-status <id> --comment '<line>'`.
  `in-progress` until the PR panel starts, `in-review` during the panel, back to `in-progress` for a fix
  round, `completed` when the PR is merged and only cleanup is left.
- The comment is one plain-words line saying what is happening now, with no internal codes. When the story
  waits on Sean, say what for and add `--unread`; use `--read` once he has answered.

## Cleanup (gates, not reminders)

Clean up only what you created. Never touch a worktree or terminal you didn't create: Sean leaves some
open on purpose.

- **Ledger.** Record every worktree and terminal you create in `<work dir>/ledger.md` when you create
  it. The ledger is the only list you may clean.
- **Settlement includes cleanup.** Record each Run and Dispatch ID, owned resource and workspace in the ledger at
  launch. For each settled ledger Dispatch run `worker-release`, then read its row in `orca orchestration
  worker-list --run <run>` and account for it: released; confirmed transferred to a follow-up, or no owned
  resource; or preserved for `user_kept` or `user_takeover` (Sean is using that chat: leave it). Record the reason
  and workspace for each preserve and include it in the final sweep as accounted for. Follow the release
  recovery for `release_pending` or `release_unknown`, and keep the item open until resolved. For an idle
  custom-argv terminal you created, confirm its exact handle, close it, then verify it is gone. Most seats are
  chats and never appear in `terminal list`. Kept-open seats don't close when they finish, so this step is never
  skipped; `worker-release` also clears the keep-open. Leave any workspace containing a preserved or
  still-active session in place: `worktree rm` stops the sessions in it.
- **Sweep before every launch and at every wake:** do the step above for every settled ledger Dispatch not yet
  accounted for (`worker-list` pages: follow `nextCursor` to the end), and close idle custom-argv ledger terminals
  with no running dispatch.
- **Remove ledger worktrees when their job ends**, except one holding a preserved or still-active session: the PR worktree when its PR merges. Panel reviewers
  are read-only and run in the PR worktree; they need no worktree of their own. Before removing one, run
  `git status --ignored` in it and read the ignored list: a tracked-file diff can't see ignored files, and
  that is how a merged PR's fixtures were lost (a `*.log` rule ignored them, so its gate passed only in that
  worktree). Dependencies and build output are expected there. Never remove one with uncommitted or
  unpushed changes, or an ignored file the work depends on; report it instead.
- **Never close a working seat.** Read the screen first.
- **Don't finish with open items.** An SC's `worker_done` includes its final sweep showing every ledger
  item closed, removed or accounted for as preserved, except named worktrees kept for an open PR. The EC checks this before launching
  the next SC, then removes the SC's own workspace, except a retained parked PR's or one holding a preserved or live session. In `night-mode`, an SC
  waiting only on Sean stays open with its ledger current instead of handing back a final sweep.
- **Not on your ledger** (Sean's, or left by a dead coordinator): leave it, and mention it once in your
  next status to Sean.

## Artifacts

- Work dir (`~/household/agent-work/<TICKET>/`): briefs, `ledger.md`, `status.md`, `investigation.md`,
  `panel-*.md`, `verification.md`, `logs/<sha>/`, opened-screenshot folders. Every seat can reach it. The
  SC owns `logs/<sha>/` until closeout and keeps its safe evidence under the retention rule in
  [repo-testing.md](reference/repo-testing.md) (Evidence capture and retention); it never deletes safe logs
  on its own.
- `~/household/epics/<TICKET>/`: `plan.md` and final reports.
- Never in the root of `~/household`. Never commit throwaway probe UITests; keep copies next to the
  reports. After both panel reviewers APPROVE, put remaining durable review follow-ups into PR bodies
  and the follow-up list before the story ends. Return them to the EC, or to Sean for a standalone
  story; do not start another round for them.

## iOS simulator host limit

Around 15+ consecutive xcodebuild/simulator cycles leak CoreSimulatorService processes (load avg 400+).
Watch `uptime` on sim-heavy runs. Recovery needs `killall CoreSimulatorService`, which agents may not
run: pause the seat between runs and escalate to Sean; never interrupt a running xcodebuild. Treat odd
simulator/launch errors right after recovery as environmental, not code defects.

## Changing this skill

Edit this skill only in the household-skills repo (`skills/orca-pipeline/`), merge it, update `~/household/household-skills` to `origin/main`, then run `hous skills sync` (it reads that checkout, so it installs nothing new until the update). Never edit the installed copy under `~/.agents/skills` or `~/.claude/skills`: sync reports that as a conflict and refuses to run until the change is made in the repo.
