# Velvet Relay development guide · 0.10.0

Reviewed on 2026-12-18 against [AutoByteus](https://autobyteus.com/), the [sampled workspace](https://github.com/AutoByteus/autobyteus-workspace/tree/3e6de7ad84caf587fcf29b34719fb438c3a8fcc7) and [OpenCode project configuration](https://opencode.ai/docs/config/). [中文交接摘要](docs/CHAT_SUMMARY.md)

## Feature comparison

Verified covers the specific workflow in the evidence column. Partial means there is a functioning subset. Untested means there is an implementation without a live check of that environment. Missing means no equivalent is shipped. The last four rows track Velvet-specific requirements.

| Capability | Implementation and owner | Status | Evidence | Limit or next check |
| --- | --- | --- | --- | --- |
| Delegate a goal to specialists | OpenCode parent and native children, Velvet MCP plan and claim | Verified | test_mcp_in_session_lifecycle | Multi-agent delegation depends on model and permissions |
| Task dependencies, approval, review and rework | board.py transitions and leases | Verified | test_dependencies_revision_and_recovery | Recover lost leases manually |
| Software design through delivery | teams.py full route, OpenCode native tools | Partial | test_high_risk_and_stale_lease | Short routes skip some review, delivery needs project-specific checks |
| Product, content and marketing teams | teams.py roles and imported packages | Partial | test_routes | No identical roster or per-team applications |
| Cross-team task handoff | board.py organization edges | Verified | test_org | Configure allowed routes first |
| Branching workflows | teams.py named destinations | Partial | test_conditional_route | Repeated roles share rules |
| Feedback and skills | Velvet proposal, approval, next claim | Verified | test_skill_eval_and_approval | Explicit adoption |
| Compare before and after | worker.py prompt fixtures and scoring | Partial | test_skill_eval_and_approval | No full benchmark UI |
| Build and import packages | creator.py and packages.py | Partial | test_package | Selected formats and fields only |
| Different runtimes per role | worker.py and bridges.py subprocess, HTTP and ACP adapters | Partial | test_http_runtime | Named third-party runtimes need separate end-to-end verification |
| AutoByteus protocol | bridges.py adapter | Partial | test_autobyteus_protocol | Fixture coverage only |
| Peer delegation on private networks | node.py authenticated transfers and receipts | Partial | test_phone_and_peer | No file transfer, configure private transport separately |
| Isolated Docker node | Dockerfile and operator guide | Untested | Dockerfile | Repeat container-to-container test |
| Remote phone operation | Native pairing plus optional browser board | Partial | test_mobile_session_scope | Check physical devices and official iOS |
| Video and captions | video.py and local FFmpeg | Partial | test_mp4 | Browser recording needs separate setup |
| Vertical apps and SDK including Lead Radar and Proofline | No bundled equivalent | Missing | README.md | Requires dedicated product workflows and SDK |
| Live team and human chat summary | OpenCode MCP Apps, team.html and report summaries | Verified | test_summary_scope | Plan-scoped inline view, no persistent mobile sidebar |
| Project selection | project.py, local OpenCode configuration and private user state | Verified | test_project_choice | CLI verified, Tk picker requires a graphical environment |
| Select a child model | OpenCode question and subagent tools, 2.6 input hook | Verified | test_gui.cjs | One provider tested live, multi-provider routing uses fixtures |
| Parallel native reviewers | OpenCode 2.6 subagent executor plus SQLite lease reservation | Verified | check_parallel.py | Two or three claimed jobs per batch, tested with Explore |
| Keyword-free dispatch | Project marker and parent step hook | Verified | test_gui.cjs | Coordinator chooses task boundaries, extra model calls possible |

## Implementation

On OpenCode 2.6.3 the development route uses a General proposal, native Patch under the parent context, a test command with a successful exit and a fresh Explore review. The host checks the engineering lease before Patch. Report `current` resolves against this turn and task. SQLite rejects expired reports. The test detector recognizes common runner names. The coordinator judges coverage and review findings. Review the diff and test output before deployment.

The Windows check used the installed 2.6.3 server in an isolated profile with CLAUDE.md discovery disabled. One session command in Chinese requested queue repair. All five sessions used SSS GPT-6.1 Terra. The parent made 25 successful tool calls with no additional user input. Explore caught missing initialization before first enqueue. The second implementation raised the suite from four to seven passing tests. The final board state was done. The Desktop video replays those imported sessions. Android footage is from 0.9.0.

In a separate check just one of twelve contenders claimed a job. Recovery issued a fresh token and rejected stale and repeated acknowledgements. A repeated enqueue key created another row. The sample guarantees neither key deduplication nor exactly-once external effects. Earlier runs stalled on guessed permissions, patch context mismatch or the revision limit. The final run demonstrates one successful case. A model can still stop prematurely.

1. The OpenCode 2.6 server hook attaches the parent session to each plan. The MCP server creates the tasks and stores a random read capability for this plan in one SQLite transaction.
2. OpenCode owns child execution, permissions and chat. The coordinator owns leases, outcomes and a short public result per step. A successful child can still leave work paused. Only a final accepted role marks a task done.
3. A selected project advertises an MCP App on plan. The client passes its resource URI in tool metadata. The card uses the host bridge to read only this plan and the current native session family. The server filters the most recent 100 unarchived sessions to the exact directory. Older sessions may disappear from the roster.
4. The summary combines counts with natural-language goals and explicit result sentences. It never extracts chain of thought or full role history. Summary text is model-authored and must be checked against the evidence. A new approval clears the prior blocker. Without a summary the card shows goal and state. Chinese goals select Chinese labels.
5. The visible app requests updates after one second for running tasks and three seconds for other open states, retries delayed reads and stops after tasks close and no visible member is active. Disabled projects reject resource reads. The host can retain old rendered content. Treat the capability and conversation as private.

## Project automation and recorded checks

The 2.6 plugin reads the same canonical directory hash as project.py under the user's home directory. Existing card selections opt in on upgrade. The parent receives instructions on the first step. Native children skip automatic dispatch. Named choices remain available and optional. A question about free shipping used no tools. A receipt with two calculations and no keyword or model hint used two Terra children with 3,866 ms shared busy time. Task decomposition depends on the model. Each batch has deterministic launch and lease checks.

Windows Desktop 2.6.3 and official Android 0.9.11 on API 35 shared one parent. A natural request asked for three calculations and model choices. Android answered the native questions. The session exports matched each child's title and assistant model. Terra checked the subtotal, Sol the discount and Astra the shipping rule. The first run started within 126 ms with 3,797 ms overlap. An independent repeat started within 89 ms with 4,359 ms overlap. Both emulators exited during execution. The video uses only the first conversation and shows the recovered summary after reconnecting. The two clients can refresh at different times.

The separate Desktop case used cents and two deliberate defects in a disposable module. Two reviewers identified flooring and a pre-discount shipping check. The parent wrote three failing Node tests but inferred a write restriction without attempting the implementation patch. Codex changed the implementation locally to round subtotal × 4 / 5 and charge 800 cents below 24,000 discounted cents. Three suites of assertions passed. Two more reviewers verified the boundaries. A third pair compared thresholds of 240 and 230 yuan on 100 orders each at 287.49, 287.50, 294 and 300. Shipping revenue fell from 2,400 to 800 yuan. Net profit cannot be inferred. The coordinator retried one miscopied lease after a reminder. The release adds a matching-claim check before submission. The three pairs overlapped by 24,098 ms, 24,481 ms and 32,180 ms respectively.

## Parallel review check

OpenCode 2.6.3 [creates a child and checks its model and permissions](https://github.com/anomalyco/opencode/blob/v2.6.3/packages/core/src/tool/plugin/subagent.ts). Its [job service](https://github.com/anomalyco/opencode/blob/v2.6.3/packages/core/src/session/subagent-job.ts) resumes the child in the background. The 0.7.1 order review used separate assistant messages. The second message waited 19,777 ms for its first token. Its child started 16,010 ms after the first child went idle.

In 0.8.0 the parent still plans, approves and claims. A single `velvet_parallel` call checks distinct claims and declared writes, then reserves all leases in one transaction. Each new claim clears its prior reservation. The plugin calls the registered native executor for every job with the original parent context before awaiting the group. Native model resolution, agent permissions and depth checks apply. Other plugins that only hook individual tool calls may see just the batch. No separate worker runs. Background results and report leases match by session and task, independent of completion order.

The coordinator still has to identify independent work. Explicit parallel reviewer plans guard against premature solo launches. A lost connection after reservation requires inspection and manual lease recovery. Cancelling a board task invalidates late reports. Stop running children in OpenCode separately. Path checks compare declared names and cannot resolve symlinks or enforce edits.

Windows OpenCode 2.6.3 service tests used synthetic orders in empty directories. All successful batches received one native result per child and accepted every report. Each row measures the latest start minus the earliest start and the earliest idle minus the latest start. A positive shared interval proves overlapping native sessions. Provider hardware scheduling is outside this measurement.

- First pair with Terra and Sol started 44 ms apart and shared 6,539 ms.
- First trio with Sol, Terra and Astra started within 83 ms and shared 1,876 ms.
- Two reviewers inheriting Terra started 44 ms apart and shared 6,937 ms.
- Release build with Terra and Sol started 97 ms apart and shared 4,667 ms.
- Release build with Astra, Sol and Terra started within 85 ms and shared 3,154 ms.

An additional unavailable-model test produced one completed Terra review and one paused task. No substitute child started. The live checks used the installed service API. GUI and phone checks below are from earlier releases.

For a fresh single-batch session try the Prices and Shipping example in the README. After both reports, run `python check_parallel.py SESSION Prices=sss/gpt-6.1-terra Shipping=sss/gpt-6.2-sol` with your actual ID and model choices. This reads local OpenCode exports, compares child and assistant model IDs, parentage, outcomes and completion messages, then fails on zero or negative overlap. Use a new session without follow-ups or retries.

## Reproduce the mobile check

Use a disposable trusted project, OpenCode 2.6.3 and [official Android 0.9.11](https://github.com/anomalyco/opencode-mobile/releases/tag/android%2Fv0.9.11). Run `velvet mobile enable`, reload OpenCode and pair once. The Android API 35 emulator reached the host loopback via 10.0.2.2. No public tunnel was used.

- Ask for two independent reviews with short names. Verify the [in-progress card](docs/mobile-live.png) and native child sessions. Confirm a plan-only request remains pending.
- Interrupt a review, reconnect, then inspect the [conversation summary](docs/mobile-summary.png). An unavailable source should leave a clear blocker. Supply the missing evidence and verify the final task states. Confirm a different project has no Velvet card metadata.
- Windows checks used SSS GPT-6.1 Terra. Android 0.8.30 showed simultaneous native agents. On 0.9.11 a request sent from the emulator hit incorrect child file paths. Re-pairing recovered the paused summary. A second native session received source excerpts via the host API while open on Android. Both checks completed after the missing context was supplied. The emulator exited intermittently. Treat these as separate observations.
- Prior Desktop 2.6.3 evidence and remaining permission limitations are in [the guide](GUIDE.md#verification-and-size). The iOS simulator job covers the optional client only.

## Release checks

In 0.7.1 the Android 0.9.11 picker offered native defaults and three SSS models. Selecting Terra produced an Explore call with the explicit model, a matching child record and a [completed card](docs/mobile-summary.png). The card includes the current plan and the whole conversation roster. Earlier checks in the same parent ran in separate child sessions without overlapping. One report retried after a bad outcome. The MCP schema now enumerates allowed values. The follow-up passed on the first report. Header settings are scoped by session and reset on a new prompt. The UI preserves manual collapse during polling. Desktop uses the native session model fields and was checked with a host fixture in this patch.

Update this table and the human handoff when changing behavior. Run `python -m unittest -v` and `node --test test_gui.cjs`. The documentation test checks release versions, matrix coverage and referenced evidence. Stage the intended files and run `python measure.py PATH_TO_SAMPLE` before publishing. CI caps tracked text at 4,621 lines. Build with `python install.py --build dist/install.py`. Publish only reviewed assets with checksums. Never ship upstream mobile binaries, configuration backups or pairing links.
