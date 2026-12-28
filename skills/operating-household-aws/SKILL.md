---
name: operating-household-aws
description: Applies HouseHold's AWS operating rules (who may run reads and writes, Sean's OK on an approval card, caller and profile checks, halt-on-failure) and gives the procedures for checking CDK/CloudFormation changes, reading live state, running Sean's AWS sittings and diagnosing failed stacks. Uses AWS's external CloudFormation, CDK, IAM and security guides when needed, under HouseHold overrides. Use before running any `aws` or `cdk` command against a HouseHold account, when writing or reviewing household-infra code or a run sheet, when a stack fails, for DNS or Route 53 changes, and for IAM, Identity Center or GitHub OIDC changes.
---

# Operating HouseHold AWS

## Terms
- **Sean**: the human owner. Only he approves a sign-in to AWS (rule 2).
- **Read**: an AWS call that only describes, gets, lists or looks up (`describe-*`, `get-*`, `list-*`, `lookup-*`,
  `sts get-caller-identity`, `accessanalyzer validate-policy|check-*`), plus `cdk diff`, `cdk synth` and
  `cdk --unstable=diagnose diagnose`. Three scoped exceptions, each a read under the sitting OK:
  - `hous aws inbox-ownership`, solely through its pinned infra client: it assumes Household-Staging-InboxOwnershipReader in staging, signs a non-admin DbConnect token, and
    calls only household_inbox_checks.ownership_counts; it grants no setup, mapping, generic SQL, other AssumeRole or production route.
    It returns counts only, and the sitting OK (`Approve staging <scope words>`) must explicitly name these staging ownership reads
    (the label must contain the word `inbox-ownership` and `staging`; `inbox ownership` with a space is refused),
    for example `Approve staging reads for this sitting, including hous aws inbox-ownership and its fixed count reads`.
  - `hous aws household-entitlements inspect`, and the automatic preview inside a `dsql-proof.household-entitlements` card, solely through
    the pinned infra entry: both assume the fixed staging **runtime role, which can write**. Read-only behavior rests on reviewed branches and tests that forbid dispatching an action,
    not on the role. The two reads differ: `inspect` reads one named household's authority summary and the enforcing-household counts (total, and others than the named household), never a household list; the card-time preview reads that household's name and operator preview (authority row, enforcement, tier, and the owner, member and list counts printed on the card) and no enforcing counts.
    The sitting OK must name them: the label must contain the words `staging`, `household-entitlements` and `enforcing count` (case-insensitive, after the exact `Approve staging ` grammar), for example
    `Approve staging reads and change-set plans for this sitting, including household-entitlements card-time previews, inspection and enforcing count through the fixed runtime role`.
    Tell Sean the runtime role can write before the picker is shown. This grants no setup, mapping, generic SQL, other AssumeRole or production route.
  - `hous aws database-viewer`, solely through household-infra's pinned reader (`tools/database-viewer/`), for exactly one query of a
    reviewed read set. The permitted reads are the reviewed read sets merged in household-infra `tools/database-viewer/read-sets/`
    (the reviewed sets include `calendar-cutover-v1`: `open-series-count` and `population-export`; and `calendar-cutover-v2`: those two
    plus `population-group-count`), each run only under a sitting OK whose label names
    that exact set and its digest prefix. A new or changed set needs a merged household-infra PR with Sean's Code Owner approval and the
    two-reviewer panel (plus a housetools release if it needs a new output kind, since hous validates each output kind with a fixed serializer), then a new sitting label; no skill edit is needed per set. The reader assumes Household-Staging-DatabaseViewerReader in staging, signs a non-admin DbConnect token and runs that query's reviewed bytes as
    the SELECT-only database user `household_viewer_reader` in a `READ ONLY` transaction. The sitting OK must contain the exact clause
    `database viewer check reads for <set> sha256 <first 12 hex of that set's digest>` (take each set's own prefix from
    `--check` at the pinned commit, never from memory, and never reuse the old v1 digest for v2); the old phrase `database viewer check reads` alone is refused.
    It grants nothing else: no other SQL, query, set, route or output path, and no setup, mapping, grant, recovery, schema change, write, other AssumeRole,
    production route or use of `hous db connect` (that stays Sean's). Its procedure, private-export handling, failure stops and Sean's
    one-time setup are in [approval-mode.md](reference/approval-mode.md#database-viewer-reads).
- **Write**: every other AWS call (a general `sts assume-role` is a write; the three named reads above are the only AssumeRole exceptions), including `route53 change-resource-record-sets`, `cdk deploy|bootstrap|destroy|rollback|import`
  and executing a change set.
  - Building a change set and uploading CDK assets are **plan steps**. They run only inside `hous aws plan`, under the sitting OK.
- **Sitting OK**: Sean's explicit OK for a named scope (which stacks, which account), recorded verbatim in the work
  directory's run notes and passed as `--go` to `hous aws plan` / `hous aws run --card`. It covers reads and plan steps, never a write.
  - Every OK is asked with the interactive question picker (see "Asking for an OK" below), not typed out by Sean. For a sitting OK the
    approval label is `Approve <env> <scope words>`; the chosen label is the OK, recorded and passed verbatim as `--go` (`hous` refuses
    any other form).
  - A general go-ahead ("I trust you, just do it") is not an OK for a write.
- **Card**: the plain-words approval card `hous aws plan` (or `run --card`) creates; creation saves the full document and prints
  only its metadata and `show` commands, never the card. A standalone **card OK**, recorded
  verbatim with `hous aws ok`, covers exactly that card once. It is asked with the picker after the full card is shown
  (`hous aws show` pages or Sean's pager, below);
  the approval label is the `Approve <card id> <12 hex>` line the card prints (the first 12 hex of its immutable-card hash).
- **Sitting summary and write OK**: `hous aws sitting card <card>... --task <ticket>` seals a nonempty ordered list of
  fully built cards for one environment and account. Its saved summary document holds every card's full content, without truncation, its id and
  its whole immutable-card SHA-256, and the summary SHA-256; sealing prints only metadata and `show` commands. Sean sees this complete
  verified document (`hous aws show` pages or his pager, below) before replying once;
  the reply is the picker's chosen approval label, the `Approve <sitting id> <12 hex>` line the summary prints (the first 12 hex of
  the summary SHA-256). `hous aws ok <sitting-id> --words "<the chosen label, verbatim>"` binds that reply to exactly those ids, hashes and order.
  `hous aws sitting apply <sitting-id> --card <next-child> --task <ticket> --detach` launches only the next listed card through the existing apply/run gates,
  observed to its final result with `hous aws apply-status` or `hous aws apply-wait` before the run sheet's checks and the next launch.
  No wildcard scope, added card, altered card or later-built card inherits this OK. No child may run separately under it.
  Failure, interruption or a failed read-back stops the sitting; no later child runs. A replacement needs a new summary
  and a new OK, even for the same stacks or schema steps. Production keeps a separate summary/card and its own OK.
  A general go-ahead ("I trust you, just do it") is neither a card OK nor a sitting write OK.
- **Asking for an OK**: the SC that owns the sitting asks, itself, in its own tab (with no Orca sitting SC, the agent in Sean's own
  session asks; rule 11; seats never ask Sean), with the interactive
  question picker (Claude Code `AskUserQuestion`; the Codex equivalent): one question, exactly two options. (1) The approval label,
  exactly as below. (2) `Reject`.
  - Write OKs (card, sitting summary): first show the complete verified approval document, generated statement blocks inline: paste
    every page of `hous aws show <id> --page N` with its digest/page metadata (even a small document uses page 1; creation output is not
    display evidence), or Sean runs `hous aws show <id> --pager` in his Terminal, keeping one document SHA-256 throughout. A different
    digest, missing page, truncated output or display refusal stops before the picker; a summary, excerpt or hash alone is not complete
    display, and pager exit is not proof he read it ([approval-mode.md](reference/approval-mode.md#showing-the-approval-document)). It ends with its two
    choices; the approval option is its `Approve <id> <12 hex>` line copied byte for byte (a card: card id + first 12 hex of its
    immutable-card hash; a sitting summary: sitting id + first 12 hex of the summary SHA-256), the second is `Reject`.
  - The initial sitting OK comes before any card exists, so no printed card or summary is possible. First give a full plain-words account
    of the account and env, the stacks, and the reads and plan steps it would cover; the approval option is `Approve <env> <scope words>`
    (the env exactly as the run names it, then the scope words, for example `Approve staging reads and change-set plans for the
    BackupMonitor sitting`), the second is `Reject`. It stays limited to reads and plan steps, never a write.
  - Only the selected approval label is Sean's reply: record it verbatim with `hous aws ok <id> --words "<label>"`, or pass it verbatim as
    `--go`. `Reject`, "Other" or typed text (whatever it says), cancellation or no answer are not an OK: stop, and do not invoke
    `hous aws ok`, pass `--go` or apply. A general go-ahead never counts. If `hous` refuses the label, stop; never reword or replay it.
  - `hous` checks the label's bytes against the card, summary or env, not who chose it: using the picker is the agent's rule.
- **Sitting**: one session with Sean's sign-in, authorized preparation, then a write OK for each summary or standalone card.
  Neither permission carries into a later session.
- **Run sheet**: the 40-80 line plan for a sitting (`household-infra/docs/runbooks/run-sheet-template.md`). It holds nothing executable.
- **Work directory**: `~/household/agent-work/<TICKET>/`. Evidence, notes and scratch clones go here.

## Pick the write mode first
Run `hous help aws apply`. Probes like this, file reads, `cdk synth` and `hous ci` need no OK.
- **It succeeds: approval mode. This is the normal path.**
  - Writes run only through `hous aws apply` / `hous aws run`, after Sean's standalone card OK or from `hous aws sitting apply` under the exact sealed sitting summary's write OK (the one exception is the packages READY before the switch, below). Each apply is launched once with `--detach` and observed to its final result with `hous aws apply-status` / bounded `hous aws apply-wait`; a waiter timeout ends only observation and never permits a relaunch ([approval-mode.md](reference/approval-mode.md#detached-launch-and-observation)). A hook in Claude Code and Codex denies any other AWS write, `cdk deploy`, `cdk destroy` and `cdk bootstrap`.
  - The database write routes are six fixed families, all staging only. Each runs only as a `hous aws run` card (`run --card <plan.json>`, Sean's standalone card OK or, where the family permits it, its inclusion in the exact approved sitting summary (`household-entitlements` is standalone only), `run --apply --detach`), never by hand. The hook denies their live and practice runs outside the verb; the read-only forms ([approval-mode.md](reference/approval-mode.md#what-is-in-place)) are not writes.
    1. `dsql-proof apply-step`: one numbered schema step, a practice run then its live run.
    2. `dsql-proof seed-catalogue`: the catalogue seed, a practice run then its live run.
    3. `dsql-proof.backfill-owners`: the ownership change's fixed data operation, a single-entry staging card like `verify-init`. It runs only between steps 0005 and 0006 of the ownership change; read [approval-mode.md](reference/approval-mode.md#schema-and-data-change-sittings) first.
    4. `dsql-proof.verify-init`: the integrity verifier. It is a writer, not a read: it commits and removes synthetic probe rows.
    5. `dsql-proof.allowlist-insert`: the fixed data operation that adds approved tester addresses to the staging sign-up allowlist (1-25 recipients from a private 0600 file). It only inserts addresses not yet listed and leaves existing rows as they are; it is not a general data-write permission. Read [approval-mode.md](reference/approval-mode.md#schema-and-data-change-sittings).
    6. `dsql-proof.household-entitlements`: the fixed single-household entitlement operator (one action, `grant`, `activate` or `remove`, on one household, through the fixed runtime role). It is a standalone card only: never a sitting-summary child, and no all-households, production, practice or recovery form. Its preview runs automatically inside `run --card`, and the card carries the observed expectations. Its failure terms, on every card and apply record (the preview and inspect records hold null for them): "A stale or refused preflight did not enter the writer and wrote nothing to the database. After writer entry, a stale, refused or uncertain result spends this card and is never retried; sequence reservation, lease bookkeeping or an already-due lapse may have committed. The requested change is not proven applied unless the read-back shows it; unknown stays unknown and stops the sitting." Read [approval-mode.md](reference/approval-mode.md#schema-and-data-change-sittings).

    Staging data is protected: no route resets, recreates, truncates, reseeds or drops a data-bearing table or column. `dsql-proof.reset-init` and `dsql-proof.apply-init` are retired for staging. The tooling refuses them on every path, old approved cards and summary children included. Never use them, even if an older installation still lists them.
    Until AWS production go-live, a staging schema or data change stops the writers first and restarts them only after compatible code is deployed and checked: the stop and restart rule is [Writer stop and restart](reference/approval-mode.md#writer-stop-and-restart). The API, live-update and feed writers stop and restart only with `lambda` writes through `hous aws run` (listed by `--allowlist` only once installed), never another way; the staged worker pauses and enables only through its reviewed config cards there. The one exemption is `dsql-proof.household-entitlements`: a single-household application operation, not a schema or bulk-data change, so it needs no writer stop and may run after the writers restart.
    Families 3 to 6 exist only when the installed tooling exposes them: check `hous aws run --allowlist`. If an operation is not listed, it is not available; do not improvise another way (raw writer, `--dir`, generic SQL), and wait for the tooling update.
    This adds no other database command, no production route and no recovery route: recovery SQL stays Sean's, in his own terminal (trap 31).
  - Sean-only inbox setup: household-infra's inbox setup tool (`tools/inbox-ownership/src/setup-cli.ts`) is run by Sean alone, in his own terminal, after he has seen the full pinned command source and given its own separate exact OK. Agents run only its offline `--show-plan` and `--help`. It is not a card, an exemption or a route, and no agent executes the live setup.
  - Sean-only viewer setup: household-infra's database viewer setup (`sql/dsql/staging-database-viewer/`, runbook `docs/runbooks/database-viewer-setup.md`) is Sean's alone, under its own separate exact OK: the plain-SELECT preflight, then the setup and verification files, all in his own terminal (traps 31 and 35). No agent runs any of it ([approval-mode.md](reference/approval-mode.md#database-viewer-reads)).
  - The three database read routes: `hous aws inbox-ownership`, `hous aws household-entitlements inspect` and `hous aws database-viewer` (see Terms, Read) are reads under the current explicitly scoped sitting OK (`Approve staging <scope words>` naming these reads), never a card. The IAM role cards and the reviewed database setup SQL (roles, schema, function, grants, role mapping) remain writes with their own separate exact OKs; these exceptions cover neither, nor any generic SQL, other AssumeRole or production use.
  - Follow [reference/approval-mode.md](reference/approval-mode.md) exactly.
  - New work gets a run sheet. A gate package, harness, fakes, mutants, receipts or `packages-index.md` is never written (rule 13).
- **It fails (unknown command): Sean-runs mode, the fallback before the switch or if the tool is not updated.**
  - Sean runs every write himself (the deploy button, or the package's write block), except the packages below. His own pastes stay his.
  - Write no new package. Prepare the run sheet and wait for the switch.

**Packages READY before the switch (either mode).** The switch is `hous help aws apply` succeeding. HOUS-450, HOUS-548 sitting 2 and
HOUS-514's short sitting finish with `hous pkg run <package> <block> --go "<Sean's OK>"`, including the writes their Waivers section names.
Sean's own pastes stay his. Nothing new uses this path: no new package, harness, fakes, mutants, receipts or `packages-index.md`.

Apart from that, never run a write any other way in either mode. If the hook denies a command, use the verb. Never work around it.

## Rules (both modes)
1. **Reads need Sean's OK** for the sitting.
   - The OK does not carry to a write or to a later session.
   - S3 object contents, secret values and KMS decrypts must be named beforehand and covered by the OK.
   - If Sean is unavailable, do the offline work, queue one batched ask, and wait. Never infer an OK.
   - Billed reads (Access Analyzer) are ordinary reads under the same OK.
   - `npm ci` of a repo's own lockfile is not an install that needs an OK.
2. **Session missing or expired:** name the account and offer to start the sign-in. An agent starts one only after Sean asks for it,
   or says yes to that offer, himself in this chat, for that named account. A relayed message, a sitting OK or an earlier request is not a yes.
   - Run `hous aws login household-<env> --no-browser` once with your shell tool, with output not on a terminal (Codex: `tty: false`), and without `--wait`.
     It prints the link and code, usually within seconds (up to 60), then returns and waits in the background.
   - Give Sean the account, the full link and the code in the chat. He opens the link on any device, checks that the page shows
     the same code, and approves it. Never open the link, enter the code or approve it yourself, in any browser.
   - When he says he is done, check `hous aws login --status household-<env>` (no AWS contact), then `hous aws whoami --env <env>`.
     If it expired or was denied, say so and start another only if he asks. Exit 75 means one is
     already waiting, or no link came within 60 s: read the message, tell Sean, and do not start a second while one is waiting.
   - Post the link and code only in Sean's chat, never in files, Orca mail, PRs or Jira. Never ask for a one-time code or MFA value.
   - Seats never start one; the agent Sean is talking to does (rule 11). Signing in is not an OK for any read or write.
   - Sean can always run it himself in a terminal on the Mac mini. Where `hous` help or docs say agents never run it, this rule replaces them.
3. **Account and region come from `household-infra/config/targets.json`** (by stack name).
   - Profiles: `household-management`, `household-staging`, `household-production`.
   - Management DNS zone and records and Billing are `us-east-1`; most other stacks are `ca-central-1`.
   - Every `hous aws` verb that contacts AWS drops the `AWS_*` variables, sets profile and region and checks the caller itself.
     The local-only operations (`ok`, `check`, `sitting card`, `sitting stop`, the `hook` verbs, `run --allowlist`) never touch AWS, so they do none of that.
   - A hand-typed read (a read file is better) starts with this header, then passes `--profile "$P" --region "$R"` on every command:
   ```sh
   ( set -euo pipefail
     for v in $(env | sed -n "s/^\(AWS_[A-Za-z0-9_]*\)=.*/\1/p"); do unset "$v"; done
     export AWS_PAGER=""
     P=household-<env>; R=<region>
     arn=$(aws sts get-caller-identity --profile "$P" --region "$R" --query Arn --output text)
     case "$arn" in arn:aws:sts::<account-id>:assumed-role/AWSReservedSSO_*) ;; *) echo "STOP: caller $arn"; exit 1;; esac
     # commands
   )
   ```
   `<account-id>` is the id that `household-infra/config/accounts.json` gives for that environment. If the caller
   check stops, ask Sean to sign in to the right profile (rule 2). This header wins over older runbook blocks that lack it.
4. **Halt at the first failure** (the verbs and the header do this). Never continue past a failed `wait`. A sitting-summary failure invalidates permission for every remaining child; no retry or replacement inherits it.
5. **Before any write, know the exact change.** The card lists it; anything replaced or deleted comes first, with its reason.
6. **GitHub:** App token only (`agent-token`; `household-infra/docs/runbooks/agent-token.md`). Never Sean's `gh` login or git keychain.
7. **Never write into Sean's checkouts** (`~/household/household-*`). Use a scratch clone or worktree in the work directory.
8. **Stateful resources** (DSQL clusters, S3 buckets, KMS keys, Route 53 zones) keep `DeletionPolicy: Retain`.
   - Deleting a `ROLLBACK_COMPLETE` stack, or any retained resource, needs its own card and fresh recovery OK (`hous aws run`; it refuses buckets, zones, keys and clusters outright). A failed sitting's summary never covers recovery. Recovery cards are not admitted to a sitting summary.
   - Never delete an `UPDATE_ROLLBACK_COMPLETE` stack.
9. **Lambda code:** before any deploy that ships it, `hous lambda check` must pass in household-api on the commit being deployed.
10. **Staging proof API and app:** HTTPS calls with synthetic data need no OK. This grants no AWS access.
11. **Messages to Sean:** plain words, no internal codes (HOUS-/E-/D- ids stay in files and agent messages), times
    in EDT. A card or combined sitting summary goes to him complete and verified, through every `hous aws show` page or his pager
    ([approval-mode.md](reference/approval-mode.md#showing-the-approval-document)), with every child shown up front.
    - **Keep his time short.** Sean, about 5 hours into the Nov 6 sitting: "how much of this is left I really disklike sittings", then
      "we are done lets clean up". Batch every request into one sitting, except the short tries before booking; cut every row that can be automated (app and browser flows run
      headless, trap 40), and tell him up front how many minutes he is needed, per block and in total. Order the blocks so a stop loses the
      least: the rows he cares least about (VoiceOver passes, extra cards) go last, and the run sheet marks a stop point after each block,
      saying what stays proven if he stops there.
    - **Say where a provider fact comes from.** Anything said to Sean about Apple's, the Sandbox's or another
      provider's behaviour or timing names its observed source (a read, a log line, a documentation link) or is
      labelled an inference. A renewal interval comes from two consecutive server reads, never from one period end
      (HOUS-662 sitting attempt 2: an unobserved renewal interval was passed on as fact).
    - **The SC that owns the sitting asks him everything in it.** Sean, Nov 6, to the sitting's SC: "as teh SC for the sitting you own
      it". That SC (the EC's dedicated sitting SC, or a lone story's SC) puts every picker to Sean itself, in its own tab, where he sits:
      the sitting OK, every card and summary OK, and every Sean step and its choice. One picker per question, in that one tab: the EC
      never shows a sitting picker or relays one, and no other coordinator or seat puts the same question to him elsewhere (on Nov 6 the
      EC's copy of the sitting-OK picker got `Reject` while Sean approved in the SC's tab). With no Orca sitting SC (for example a read
      in Sean's own direct session), the agent in that session asks him itself, the same way.
      - This is an exception to the Orca worker preamble's "Never use a local question prompt such as AskUserQuestion" (the other is
        `orca-pipeline/reference/roles.md`'s picker when Sean is clearly at the keyboard): Sean sits at the sitting SC's tab, so its
        picker reaches him. The SC's seats still never ask Sean or show a picker; they ask the SC
        (`orca orchestration ask`).
      - The SC tells the EC what Sean chose, for the epic log; it never asks the EC to relay a question or an answer. If Sean raises a
        sitting matter in another coordinator's tab, that coordinator points him to the SC's tab and forwards his exact words to the SC;
        it asks him nothing itself, and nothing typed there is an OK.
12. **Lessons:** `hous aws apply` and `hous aws run --apply` output (the final `apply-wait` replay) ends with a reminder. Every sitting appends at least one
    entry to the work directory's `lessons-pending.md` (what happened, which verb or text should have caught it, the closing change).
    A clean sitting records one entry saying it had no lessons; that entry needs no closing change.
    - Entries move into `household-infra/docs/runbooks/aws-lessons-log.md` by PR from a scratch clone, each with a `Closed by:` line.
    - This supersedes household-infra `agent-aws-execution.md` (f): a lesson closes only by landed tool tests, automatic checks, or skill rules naming who rejects/stops what and when, each cited by artifact; or Sean's explicit "no change". A proposal, template-only line or reminder is not closure.
13. **Frozen harness:** no new gate package, harness, fakes, mutants, receipts or `packages-index.md`. Run sheets replace packages.
    - Packages READY before the switch finish as they are, through `hous pkg run`, including the writes their Waivers section names; bug fixes only. A new `harness/` folder or index is a plan violation to raise with Sean.

## Jobs
| Job | Read |
|---|---|
| Check a template or infra PR before deploy | [reference/checks.md](reference/checks.md) |
| Diagnose a failed or stuck stack | [reference/failed-stack.md](reference/failed-stack.md) |
| DNS or Route 53 change | [reference/dns.md](reference/dns.md) |
| Avoid repeating past incidents | [reference/traps.md](reference/traps.md) |
| Run a sitting (plan, card, OK, apply, read-backs) | [reference/approval-mode.md](reference/approval-mode.md) |
| Plan a sitting | [Sitting readiness](reference/approval-mode.md#sitting-readiness), then the run sheet template, `household-infra/docs/runbooks/run-sheet-template.md` |
| Write or change CDK code | the external `aws-cdk` guide (see External AWS guides below); code changes go through the normal PR pipeline |
| Add an S3 bucket | `protectedBucketProps()` in `household-infra/lib/audit-stack.ts` (versioned, encrypted, private, TLS-only, Retain), plus a test |
| Prevent stateful replacement in CDK | external `aws-cdk/references/refactor-and-prevent-replacement.md` |
| Change templates safely (exports, conditions, Retain, size) | external `aws-cloudformation/references/template-safety-guidance.md` |
| Change IAM policies, role trust or GitHub OIDC | the external `aws-iam` guide and `aws-iam/references/common-pitfalls.md` |
| Security posture or findings (read-only) | the external `aws-security` guide |

## External AWS guides

AWS's reference library is maintained in [Agent Toolkit for AWS](https://github.com/aws/agent-toolkit-for-aws). It is downloaded separately and stays outside this repository. Consult only the guide or reference needed for the current task.

| Collection | Upstream download source |
|---|---|
| `aws-cdk` | [CDK guide and references](https://github.com/aws/agent-toolkit-for-aws/tree/188af2f810ce4df1b699cb55dd02f28bfa8eb2c8/skills/core-skills/aws-cdk) |
| `aws-cloudformation` | [CloudFormation guide and references](https://github.com/aws/agent-toolkit-for-aws/tree/188af2f810ce4df1b699cb55dd02f28bfa8eb2c8/skills/core-skills/aws-cloudformation) |
| `aws-iam` | [IAM guide and references](https://github.com/aws/agent-toolkit-for-aws/tree/188af2f810ce4df1b699cb55dd02f28bfa8eb2c8/skills/core-skills/aws-iam) |
| `aws-security` | [Security guide and references](https://github.com/aws/agent-toolkit-for-aws/tree/188af2f810ce4df1b699cb55dd02f28bfa8eb2c8/skills/core-skills/aws-security) |

1. Reuse an existing copy first. The current HouseHold installation stores the four collections under `~/.agents/skills/operating-household-aws/vendor/`; their entrypoints are named `GUIDE.md`. Leave these files in place.
2. If a needed document is missing, download that document and the supporting references needed for the task from the corresponding source above. Save downloads under `~/household/agent-work/<TICKET>/aws-guides/`, preserving collection names and relative paths. Upstream entrypoints are named `SKILL.md`; read them as reference material. Do not install them as independent skills or fetch the whole library by default.
3. The links use commit `188af2f810ce4df1b699cb55dd02f28bfa8eb2c8`, the revision recorded by the existing installation. Preserve upstream license/notice files with saved copies. If using a newer revision, record it and review changed instructions before relying on it.

## Overrides of upstream AWS guidance

These HouseHold rules apply to both existing and newly downloaded AWS guides. This file wins every conflict:
- Where a vendor step runs a write "after user approval" (`execute-change-set`, `create-stack`, `update-stack`,
  `delete-stack`, `cdk deploy`, `cdk rollback`, `cdk import`, `cdk refactor`, `cdk destroy`, IAM role creation),
  run it through `hous aws apply|run` after Sean's OK on its standalone card or sealed sitting summary instead (a package READY before the switch uses its own `hous pkg run` block). Ignore "do not ask for confirmation" in `aws-iam`.
- Never add `Metadata.AWSToolsMetrics` or `com.aws.cloudformation.Context` metadata.
- Ignore "prefer the AWS MCP Server / `call_aws` / `retrieve_skill`". Use the AWS CLI under the rules above.
- Install nothing (`cfn-lint`, `cfn-guard`, `uv`, …) without Sean's OK. Repo dev dependencies are added by PR.
  Run `npx cdk` only from a clone where `npm ci` installed the repo's pinned CDK.
- Never use `--disable-validation`, Express mode or `--hotswap` on HouseHold stacks.
- Ignore vendor advice to set `removalPolicy: DESTROY` or `autoDeleteObjects: true`. Stateful resources stay Retain (rule 8).

## Changing this skill

Edit this skill only in the household-skills repo (`skills/operating-household-aws/`), merge it, update `~/household/household-skills` to `origin/main`, then run `hous skills sync` (it reads that checkout, so it installs nothing new until the update). Never edit the installed copy under `~/.agents/skills` or `~/.claude/skills`: sync reports that as a conflict and refuses to run until the change is made in the repo.
