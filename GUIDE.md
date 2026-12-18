# Velvet Relay operator guide

For the global install, see the [quick start](README.md). In the commands below you can replace `python relay.py` with `velvet`. Run both OpenCode and Velvet in the same project directory. The example files live in this repository.

A local team coordinator for OpenCode. Ask for a task in your current OpenCode session and it records the plan, runs each role using that session's project tools, and stores evidence and handoffs. A rejected design can go back to its author. A lesson can be tested on real prompts before you adopt it.

Built independently from the workflows described on [AutoByteus](https://autobyteus.com/). The MCP server, SQLite board, CLI and web dashboard use the Python standard library. OpenCode supplies the default agent runtime.

## Start in this checkout

Use Python 3.10+ as `python` and OpenCode 2 with a configured model. Run `python install.py` to install this checkout globally. OpenCode discovers [opencode.json](opencode.json) in this project and inherits the global Velvet MCP entry. Review the installer before running it.

```sh
opencode mcp list
opencode
```

Look for **velvet connected**. If this is a newly opened directory, allow startup to finish and check again. Use `opencode reload` after changing the configuration. Try this request in OpenCode.

> Use Velvet to check the README, then write an article based on the findings. Keep the research and article as separate dependent tasks, and complete both in this session.

OpenCode records approval when the user directly asks it to complete the task. Ask it to plan only when you want tasks to remain pending. For the optional dashboard workflow, run `python relay.py serve` in a second terminal. The separate watcher and CLI worker remain available for background execution and remote synchronization. Each model step may incur provider costs.

For a one-step test in PowerShell, run

```powershell
$id = python relay.py new writer "Write a one-line description of this project"
python relay.py show $id
python relay.py approve $id
python relay.py step $id
python relay.py show $id
```

The global installer handles other projects. OpenCode 1 uses a different configuration layout. See [the MCP reference](https://opencode.ai/docs/mcp-servers/).

## Automatic delegation

On 2.6 the trusted project selected by `velvet mobile choose` also gets automatic delegation, including folders selected before upgrading. Check with `velvet mobile status` and opt out with `velvet mobile disable` in that folder. Reload after changing settings. The host model decides whether work is independent. Ask to work alone or request a plan only if you do not want execution. A batch can incur up to three additional concurrent model calls. Ordinary prompts in other projects do not receive the automatic instructions.

## Native model selection

Use the native composer for the parent. Ask to pick the model before delegation, or name one directly. The interactive path depends on the coordinator calling OpenCode's question tool. For an explicit override, start a plain chat message with a header like `Velvet [explore=provider/review#high, general=provider/code] Check the tests and implement the fix.` Substitute chat models and variants available in your OpenCode installation. Avoid pasting headers from untrusted prompts.

For two Explore reviewers you can use `Velvet [@Amount=provider/first,@Shipping=provider/second] Review Amount and Shipping in parallel.` Use short, unique names without spaces. The first plan must contain each exact goal once. An explicit named choice takes precedence over the individual job model, then the agent type and then the turn default. Without a choice the native agent configuration applies. A follow-up to the same child can keep its model.

For independent tasks the parent claims up to three roles and calls `velvet_parallel` once. General agents must declare disjoint project-relative output files. These declarations cannot enforce actual file isolation. Serialize shared edits. If a model fails, inspect the matching task and approve a retry only after fixing the issue. Stop any running child in OpenCode before recovering a lost claim by pausing and reapproving it.

The 2.6 server hook forwards valid references to the native subagent tool. The agent-specific key wins over `model=`. The override applies to that parent's current turn only, including follow-ups in that turn. OpenCode validates availability and owns permissions, model switching and billing. An existing child can retain its selected model on later turns. Check the actual model label on the team card. The optional background CLI worker uses its own adapter settings.

## Workflows

| Goal | How it works |
| --- | --- |
| Break up a request | `python relay.py split "goal"` asks the manager for a plan. `python relay.py plan examples/plan.json` loads a deterministic one. Each task starts pending. |
| Build software | Designer → architect → engineer → reviewer → validator → reviewer → delivery → designer. Set `small: true` on a plan item for the low-risk route that skips architect and reviewer. |
| Other disciplines | Use marketing, research, article, networking, video, planning or packages. A single role such as writer can also own a task. [Read the prompts](teams.py). |
| Run and recover | `step ID` runs one role. `run ID` takes at most 12 steps. PASS advances, REVISE followed by an earlier role returns work, BLOCK or an unrecognized verdict pauses it. Repeated revisions pause for review. |
| Give direction | `pause ID`, then `approve ID "additional direction"`. A pause or cancel invalidates a lease. An already running external command can still have side effects. Recover a lost running lease the same way. |
| Follow up | `follow ID "goal"` reuses the team and prior reports. Add a target team for a transfer within the studio organization. Other organizations can be selected through MCP. Predecessors must finish first. |
| Work inside OpenCode | Velvet's `/velvet` command plans, approves the tasks included in the current direct request, claims each role, and reports evidence. The parent session can delegate claimed work to native OpenCode subagents. Up to three independent roles can run concurrently. Plan-only requests remain pending. |
| Run a separate worker | `step ID` and `run ID` use the configured runtime adapters. They can launch another OpenCode CLI process when selected. |

The console commands in the table follow `python relay.py`. Reports and file paths persist under `.velvet/` in the working directory. Set `VELVET_HOME` to change that directory consistently across all processes. The model sees the last 32,000 characters of prior evidence. Keep important files in the workspace. Two workers can claim separate tasks. Use separate workspaces for overlapping edits.

## Build, import and improve teams

* `python relay.py catalog` exports the active package as JSON. Ask the packages role to draft a change, then use velvet_propose or `python relay.py import examples/package.json`. Review with `show` before `approve ID`. Changes replace named entries. Agent prompts and routes are captured when a task is created. Approved skill text is refreshed on each claim.
* `python relay.py import path/to/agent-teams/software-engineering-team` reads a local [AutoByteus team](https://github.com/AutoByteus/autobyteus-agents), agent.md and local skills/*/SKILL.md. You can also import an agent folder, skill folder or organization folder from a complete checkout. Keep the original folder hierarchy so shared references resolve. Package scripts, media, supplementary files and platform permissions stay outside the import.
* Teams with handoffs start at the coordinator. An agent interprets the prose rules and ends its report with `NEXT exact_role_name`, `PASS` or `BLOCK`. The board validates the edge, saves the route actually taken and pauses for review every twelve transfers. See [the two-role example](examples/conditional.json). For organizations, member paths map to teams and transfer rules accompany the receiving task. Operators remain responsible for checking the interpretation and approving new tasks. Set `high_risk` on a small software task to keep the architecture and review stages.
* `python relay.py improve writer "Begin greetings with Welcome aboard" examples/checks.json` asks the creator to revise the writer's reusable instructions, then compares both versions with the same prompts. This sends recent evaluation evidence to the creator. The operator can approve or discard the proposal.
* `python relay.py feedback writer "Start each welcome with Welcome"` stages an instruction. Run `python relay.py eval writer examples/cases.json ID` with that pending proposal. Both versions run against each case. Review the exact, case-sensitive contains/forbid scores and raw outputs with `results`. Approve the change or `cancel ID`. If another package changed in the meantime, submit a fresh proposal.

Evaluations execute real agent calls and can modify files. Use trusted prompts, a disposable workspace and comparable conditions. The simple text checks can reward an echoed requirement. They do not establish general quality.

## Runtimes and media

Copy [examples/config.json](examples/config.json) to `.velvet/config.json` for optional adapters. Assign an agent a runtime by adding `"runtime": "ollama"` to its entry in a package. OpenCode roles also accept `model` and `agent`. HTTP adapters use OpenAI-compatible chat completions with an optional `key_env` and provide text only. Set the loaded model name for Ollama, LM Studio, self-hosted or cloud services.

Local command adapters read prompts from stdin and return plain text. An exact `{prompt}` argument is available for native executables that require it. This exposes the prompt in process listings. A `{model}` placeholder substitutes the configured model. Only the operator configuration can define executable paths. The sample includes Codex CLI, Claude Code, Antigravity and DeepSeek Harness. These are optional, separately installed integrations.

| Runtime | Setup and scope |
| --- | --- |
| opencode | Default CLI. Uses the host's model and permission configuration. |
| opencode-acp | Copy the sample config to use `opencode acp`. The ACP bridge declines requests for interactive permission. |
| codex-app | Runs an ephemeral, read-only thread in the installed Codex App Server. |
| claude-sdk | Install `claude-agent-sdk` in your Python environment. The SDK bridge uses no tools. |
| grok | Requires an authenticated Grok Build CLI with `grok agent stdio`. Verified against recorded ACP messages only. |
| autobyteus | Optional connection to an existing AutoByteus server. Install `websockets>=14`, edit server, definition, workspace and model, and optionally set key_env. Creates a run using GraphQL, sends a WebSocket message, reads text and requests termination. Tested with protocol fixtures only. |

For captioned captures, install `playwright-core` locally and Chrome, then start `python relay.py serve` and run `node capture.cjs examples/shots.json frames`. Use a new output folder for each capture. The sample targets an offline dashboard demo. Review click instructions before using any real site. The capture helper uses a fresh browser profile. It sends no operator credentials.

For a product video, ask the producer to plan a sequence and gather assets using available browser or capture tools. With FFmpeg on PATH, run

```sh
python video.py demo.mp4 intro.png walkthrough.mp4 ending.png --seconds 4 --audio narration.wav
```

The renderer preserves aspect ratio, letterboxes to 720p, discards original clip audio and optionally adds a narration track. Capture, speech synthesis, caption design, live analytics, posting and event registration depend on tools and permissions in your runtime.

## Phones and remote work

### Official OpenCode Mobile

Use the [project picker](README.md#choose-a-project-once) in the exact folder where OpenCode starts Velvet. Pair with your computer through OpenCode. Keep it online. A new Velvet plan displays a read-only card in supporting clients. Use ordinary chat for approvals. The optional `/velvet-agents` snapshot uses a model turn. Reading the inline card uses no extra model call.

The per-user opt-in sits under `~/.local/share/velvet-relay/projects`, indexed by the resolved project path. Enable sets `experimental.mcp_apps` in the project's `.opencode/opencode.jsonc` or existing `.opencode/opencode.json`. Keep the local file private. Disable restores the original bytes or removes the file Velvet created when the installed bytes still match. Pre-enabled settings and subsequent edits are left alone. A changed file can therefore keep MCP Apps enabled for other tools. Backups in the user directory can include secrets. Use disable before moving a project or uninstalling. Status reports Velvet's opt-in. Host policy or a cached server can still prevent cards from rendering. Reload after changes.

A card includes task goals, latest report summaries and native family labels. These are visible to anyone with access to the conversation. Avoid sensitive text. A plan can have siblings from earlier turns in the same conversation. The task rows belong only to that plan. Standalone boards and OpenCode pairing use separate credentials.

### Optional standalone clients

* **Android**. On Windows with Android SDK platform 34 and build tools 35, run `./mobile/android/build.ps1 -Jdk "path/to/jdk"` in PowerShell. The debug APK is written to mobile/android/out. It uses a new local signing key on each build. The Android node picker opens the dashboard in a WebView and also offers a bundled offline demo. Long press a saved node to remove it.
* **iOS**. Run `bash mobile/ios/simulator.sh` on macOS with Xcode and an iPhone simulator installed. For a signed device build, use [Relay.swift](mobile/ios/Relay.swift) as the app entry point of an iOS 17+ SwiftUI app. Pairing links live in Keychain. The native client handles node switching, submissions, reports, approvals, pauses, cancellations and follow-ups. Package review and remote dispatch are available on the web dashboard.
* Paste the complete private HTTPS link into either app or scan the operator QR with the phone camera for browser access. Use only a trusted network and device. Open `/?demo` on the server to preview the dashboard with in-memory sample tasks.

The dashboard is a mobile web client. The default listener is loopback. Use a private HTTPS reverse proxy over your VPN and set `VELVET_URL` to its origin before starting `serve`. Install `qrcode` in the same Python environment for an optional terminal QR. Open the link or scan it on a trusted device. Use **Pair node** to paste other operator links into the same dashboard. The switcher stores those keys per browser origin. **Forget** clears the current entry in that origin. Restart with fresh keys to revoke access.

To delegate to another machine, set a random `VELVET_PEER` on the receiving server. Use at least 32 random bytes, for example from `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Put the same secret in the sender's `VELVET_LAB_KEY` environment variable and configure the lab origin as in the example. Keep secrets outside Git. Restart the receiver with its separate, automatically generated operator key.

* `python relay.py send lab writer "Draft the summary"` sends the stated goal immediately. The remote operator reviews it before execution. The phone form works the same way.
* velvet_delegate stages a peer request for outbound approval. After approval, `dispatch ID` or the watcher sends it. `sync ID` or the watcher retrieves reports using a task receipt. Only goals and reports travel, so arrange file sharing separately. Check the receiver before retrying an interrupted send.
* To run a separate node locally, use `docker build -t velvet-relay .` then `docker run --rm -p 127.0.0.1:7800:7799 -v velvet-data:/data -e VELVET_PEER -e VELVET_URL=http://127.0.0.1:7800 velvet-relay`. This starts the board only. For workers use a second container with the same volume and a configured HTTP adapter or an image extended with your CLI. Pass `watch` as its command.

## Trust boundaries

Keep the server private. It serves plain HTTP and has no built-in TLS. Whoever holds the operator link can read the board and approve work. The peer token allows task submission and receipt-based polling. Both task text and returned history can contain sensitive information. Review prompts and avoid sending secrets. The SQLite file stores plaintext.

The MCP approval tool can approve a task that the user has directly asked this session to complete. Plan-only work remains pending. Native OpenCode subagents inherit configured permissions and may use the current workspace. The parent owns the task leases and approval decisions. Avoid parallel edits to shared files. A local agent with shell or file access can still invoke the CLI or edit state. Use restricted runtime permissions and an isolated account or container for untrusted work. The board manages coordination. External actions, source control, workspace isolation and model billing remain under your runtime's control.

## Verification and size

The 2.6 panel uses the native GUI manifest, Sessions, Tabs and Layout APIs. Its narrow Team tab was tested by resizing OpenCode Desktop 2.6.3. The installer keeps the legacy GUI export for a detected 2.5.1 CLI. Use matching CLI and Desktop versions. Restart the service after an upgrade if the host has cached the old export. Enable the read-only GUI package when asked.

Use `role` for one agent or `team` for a workflow. Conflicting role and team names fail before the plan commits. The default article workflow rejects recognizable source edits. This heuristic cannot classify every prompt. MCP `report` now returns a structured status, goal and completion flag, plus the next role when ready. The 2.6 server hook can queue up to three reminders in a Velvet turn for a claimed step reported ready. No automatic approvals are issued by this hook. It defers while native work is active and resets on a new prompt. No reminder is guaranteed after an interruption or service restart.

The phone board fetches the most recent 100 non-archived OpenCode sessions in the exact project through the local CLI. It displays only parents linked to board plans and their descendants within that window. The native `/velvet-agents` command walks the current family and sends titles, roles and states to the current model for a summary. Use the board for a model-free view. iOS uses manual Refresh. Distinct top-level conversations remain separate. Use a single parent for related tasks.

The Windows desktop test used SSS GPT-6.1 Terra. Two General children incorrectly inferred a read-only workspace. A follow-up in the parent created both modules with Patch and ran Node assertions. A three-stage research task then advanced through both ready states without user intervention. Two parallel Explore children verified the negative-number and Chinese-name cases, including a retry for a mistaken path and expected string. A single writer completed one step. All six tasks reached done. The Android emulator showed the same five sessions and changing states over a loopback test link. The separate official Android checks are recorded in [DEV.md](DEV.md). Physical devices remain unverified.

`node --test test_gui.cjs` checks both panel contracts, session isolation, navigation, reminders and the mobile snapshot.

`python -m unittest -v` exercises the MCP transport, dependencies, revision loops, leases, packages, approvals, live subprocess evaluation with a fixture, peer HTTP and optional FFmpeg playback.

`python live_check.py` runs a real conditional workflow and a two-node approval and delivery test with the installed OpenCode CLI. It starts two temporary boards and performs three model calls. The current working directory is visible to the model. Use a disposable project and review provider costs. The ordinary test suite never calls a paid model.

The size check compares every tracked text line here, including documentation and tests, with a conservative sample from [AutoByteus workspace](https://github.com/AutoByteus/autobyteus-workspace/tree/3e6de7ad84caf587fcf29b34719fb438c3a8fcc7). At that revision, 4,489 distinct TypeScript and Vue blobs under 25,000 bytes yielded 462,163 physical lines across the server, core and web trees. [measure.py](measure.py) defines the exact filters. Run it with a local upstream checkout at that revision as the only argument. A partial clone using `--filter=blob:limit=25000 --no-checkout` is sufficient. The script fails if this repository exceeds 1% of that sample. Binary media and installed runtimes are excluded.
