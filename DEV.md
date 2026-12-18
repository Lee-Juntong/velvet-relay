# Velvet Relay development guide · 0.7.1

Reviewed on 2026-12-18 against [AutoByteus](https://autobyteus.com/), the [sampled workspace](https://github.com/AutoByteus/autobyteus-workspace/tree/3e6de7ad84caf587fcf29b34719fb438c3a8fcc7) and [OpenCode project configuration](https://opencode.ai/docs/config/). [中文交接摘要](docs/CHAT_SUMMARY.md)

## Feature comparison

Verified covers the specific workflow in the evidence column. Partial means there is a functioning subset. Untested means there is an implementation without a live check of that environment. Missing means no equivalent is shipped. The last two rows track Velvet-specific requirements.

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

## Implementation

1. The OpenCode 2.6 server hook attaches the parent session to each plan. The MCP server creates the tasks and stores a random read capability for this plan in one SQLite transaction.
2. OpenCode owns child execution, permissions and chat. The coordinator owns leases, outcomes and a short public result per step. A successful child can still leave work paused. Only a final accepted role marks a task done.
3. A selected project advertises an MCP App on plan. The client passes its resource URI in tool metadata. The card uses the host bridge to read only this plan and the current native session family. The server filters the most recent 100 unarchived sessions to the exact directory. Older sessions may disappear from the roster.
4. The summary combines counts with natural-language goals and explicit result sentences. It never extracts chain of thought or full role history. Summary text is model-authored and must be checked against the evidence. A new approval clears the prior blocker. Without a summary the card shows goal and state. Chinese goals select Chinese labels.
5. The visible app polls every three seconds while work is open, retries delayed reads and stops after tasks close and no visible member is active. Disabled projects reject resource reads. The host can retain old rendered content. Treat the capability and conversation as private.

## Reproduce the mobile check

Use a disposable trusted project, OpenCode 2.6.3 and [official Android 0.9.11](https://github.com/anomalyco/opencode-mobile/releases/tag/android%2Fv0.9.11). Run `velvet mobile enable`, reload OpenCode and pair once. The Android API 35 emulator reached the host loopback via 10.0.2.2. No public tunnel was used.

- Ask for two independent reviews with short names. Verify the [in-progress card](docs/mobile-live.png) and native child sessions. Confirm a plan-only request remains pending.
- Interrupt a review, reconnect, then inspect the [conversation summary](docs/mobile-summary.png). An unavailable source should leave a clear blocker. Supply the missing evidence and verify the final task states. Confirm a different project has no Velvet card metadata.
- Windows checks used SSS GPT-6.1 Terra. Android 0.8.30 showed simultaneous native agents. On 0.9.11 a request sent from the emulator hit incorrect child file paths. Re-pairing recovered the paused summary. A second native session received source excerpts via the host API while open on Android. Both checks completed after the missing context was supplied. The emulator exited intermittently. Treat these as separate observations.
- Prior Desktop 2.6.3 evidence and remaining permission limitations are in [the guide](GUIDE.md#verification-and-size). The iOS simulator job covers the optional client only.

## Release checks

In 0.7.1 the Android 0.9.11 picker offered native defaults and three SSS models. Selecting Terra produced an Explore call with the explicit model, a matching child record and a [completed card](docs/mobile-summary.png). The card includes the current plan and the whole conversation roster. Earlier checks in the same parent ran in separate child sessions without overlapping. One report retried after a bad outcome. The MCP schema now enumerates allowed values. The follow-up passed on the first report. Header settings are scoped by session and reset on a new prompt. The UI preserves manual collapse during polling. Desktop uses the native session model fields and was checked with a host fixture in this patch.

Update this table and the human handoff when changing behavior. Run `python -m unittest -v` and `node --test test_gui.cjs`. The documentation test checks release versions, matrix coverage and referenced evidence. Stage the intended files and run `python measure.py PATH_TO_SAMPLE` before publishing. CI caps tracked text at 4,621 lines. Build with `python install.py --build dist/install.py`. Publish only reviewed assets with checksums. Never ship upstream mobile binaries, configuration backups or pairing links.
