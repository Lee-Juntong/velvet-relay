# Velvet Relay

**Give OpenCode a team, review the plan, and see what each agent delivered.** Velvet Relay adds task tracking, human approvals and handoffs to your existing OpenCode projects, using OpenCode's built-in subagents for independent role work.

[Watch Desktop + Android](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4) · [Watch the multi-round checkout investigation](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-checkout.mp4) · [Operator guide](GUIDE.md) · [Developer guide and feature comparison](DEV.md) · [中文摘要](docs/CHAT_SUMMARY.md) · [Release downloads](https://github.com/Lee-Juntong/velvet-relay/releases/latest)

## Install once for every project

You'll need [OpenCode 2](https://opencode.ai/) with a working model, Python 3.10+ and curl. Run one command in your normal terminal.

**Windows PowerShell**

```powershell
curl.exe -fsSL https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/install.py | python -I -
```

**macOS or Linux**

```sh
curl -fsSL https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/install.py | python3 -I -
```

This runs the [installer](install.py) from the latest release under your user account. It adds a global MCP server, a `/velvet` command, a desktop team panel and a launcher in `~/.local/bin`. It backs up existing settings before changing them. No repository checkout, pip packages, npm dependencies or administrator access needed. To inspect the download first, save `install.py` and compare its SHA-256 with the release checksums.

## Your first task

Restart OpenCode and enable **Velvet Team** when Desktop asks. In your project session, ask for work directly, for example **"Use Velvet to add a compact welcome section to the README and run the relevant checks."** OpenCode plans the team, records approval for the task you just requested, and coordinates each role in that conversation using its normal file and terminal tools. Ask **"Use Velvet to plan a migration, but don't run it yet"** to leave the proposal pending for review.

The Velvet task history keeps role instructions, evidence, review findings and handoffs. The parent session stays in your OpenCode conversation and can run up to three independent roles concurrently in native OpenCode child sessions. Tasks with dependencies wait their turn. No separate worker or dashboard is needed for ordinary work. Use `/velvet status` to inspect the board. Start `velvet` only when you want the optional visual task board, mobile approvals, or remote-node features.

[![OpenCode coordinates two Velvet roles, launches built-in subagents, and records the results in the same project session](docs/opencode-session.png)](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4)

## Let the project dispatch work

On OpenCode 2.6 run `velvet mobile choose` once and select a trusted folder. Reload OpenCode. This enables both automatic delegation and the conversation card there. Projects already selected for cards inherit automatic delegation on upgrade. Independent jobs can use extra model tokens. Select the folder again to disable both features. Elsewhere, invoke Velvet explicitly.

Try **“Check the subtotal, discount and shipping on this order. Let me pick the models. Two $60 items, 20% off, free shipping from $100 after discounts, otherwise $8.”** Omit the model request to use native defaults. The coordinator decides when the work can be split. Single questions stay in chat by design.

[![Three native reviewers working in the same Desktop and Android conversation](docs/parallel-live.jpg)](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4)

[Watch the phone handoff](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4) · Choose Terra, Sol and Astra in the official mobile client. Overlapping work is shown at half speed. The emulator exited during the run. The last shot shows the same conversation after reconnecting.

[![Third review round in the checkout investigation](docs/checkout-live.jpg)](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-checkout.mp4)

[Watch the longer case](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-checkout.mp4) · Six reviews in three batches diagnose two checkout bugs, verify regression tests and evaluate a new shipping threshold across 400 simulated orders. OpenCode wrote the tests. Codex edited the sample locally after the coordinator stopped. The final report needed a retry. Both videos are edited screen recordings with Chinese dialogue and English captions.

## Run independent reviews together

In OpenCode 2.6 ask **“Use Velvet to check prices and shipping in parallel. Let me choose a model for each reviewer first.”** OpenCode can ask one question per task. Both reviewers can be Explore with different models.

For a precise choice, use unique task labels and model IDs from your own catalog.

```text
Velvet [@Prices=sss/gpt-6.1-terra,@Shipping=sss/gpt-6.2-sol] Run two independent Explore reviews in parallel. Prices checks the total for two $60 items. Shipping checks free delivery at $100. Use only these facts.
```

Velvet groups two or three claimed tasks into one launch. OpenCode runs each child in its own session. Dependencies and shared edits should run in sequence. [Test results and reproduction](DEV.md#parallel-review-check)

## Choose the model

Pick the coordinator in OpenCode's normal model menu. To choose a reviewer, ask **“Use Velvet to review my changes. Let me choose the Explore model first.”** The coordinator can use OpenCode's native question picker to offer available models. With no selection, new children use their configured agent model or inherit the parent. Review the provider before sending sensitive code.

For an exact choice, start a normal message with `Velvet [explore=sss/gpt-6.1-terra] Review the checkout flow`. Replace the example with an available chat model from `opencode models`. On OpenCode 2.6, `model=` targets all child calls in this turn. Use `explore=` and `general=` for separate choices. The [guide](GUIDE.md#native-model-selection) covers variants and follow-ups.

## See your agents in OpenCode Desktop

**Velvet Team** uses OpenCode Desktop 2.6's native panel, tabs and session events. Open it with **Ctrl+Alt+Y**, **Toggle Velvet team** or `/velvet-team`. It opens automatically for active child sessions on desktop. In a narrow window, select **Team** beside **Session**. Choose any card to inspect the original conversation. Children stay grouped under their coordinator, including when viewing a child. Unrelated conversations are excluded.

Try **“Use Velvet to check negative numbers and Chinese greetings in parallel. Report each check by name.”** The plugin asks for natural-language titles and keeps internal identifiers in tool calls. A named agent like `writer` handles one step. A team like `research` runs a multi-step workflow. Intermediate reports identify the next role. On 2.6 a bounded idle reminder helps the parent continue unfinished steps. Use `/velvet status` for acceptance. **Idle** describes a native session and **done** confirms a Velvet workflow.

Tested on Windows with **OpenCode Desktop 2.6.3** and SSS GPT-6.1 Terra. The installer retains the previous Desktop 2.5.1 panel when it detects that CLI version. Rerun installation after upgrading. If only the server plugin appears, finish active work and run `opencode service restart` to clear the old GUI loader cache.

The 24-second recording shows the actual Desktop session after verification, opening a child, returning to the parent and toggling the team panel. [See the verification notes](GUIDE.md#verification-and-size).

<details>
<summary>Explore a child and the narrow layout</summary>

![OpenCode Explore child checking negative inputs](docs/opencode-child.png)

<img src="docs/opencode-narrow.png" width="350" alt="OpenCode Desktop narrow window with the native Team tab selected">

</details>

## Work from a phone

**Use [OpenCode Mobile](https://opencode.ai/mobile) for remote coding sessions.** Run `opencode pair --remote` on your computer, review its network prompt and scan the one-time QR in the official app within five minutes. Your computer runs the sessions and must stay online. The [remote connection](https://opencode.ai/docs/cli/web/) exposes your OpenCode server through an encrypted tunnel. Installing Velvet never enables it.

### Choose a project once

Run **`velvet mobile choose`** on the computer. Pick a trusted project folder, confirm, then reload OpenCode in that folder. Pick an enabled folder again to turn automatic delegation and cards off. If Python has no Tk folder picker, use the terminal instead.

```sh
velvet mobile enable
opencode reload
velvet mobile status
```

Use **`velvet mobile enable "path/to/project"`** to select a different folder, or **`velvet mobile disable`** in the current one. The installer leaves mobile cards off by default. Opting in lets **all MCP servers in that project** display experimental apps. Global OpenCode settings and other projects keep their existing choices. [How settings are restored](GUIDE.md#phones-and-remote-work).

### Read the result in the conversation

Ask **“Use Velvet to review the checkout and refund flows in parallel. Tell me what needs my decision.”** In the official Android app, scroll to the plan tool call. **Chat summary** shows task names, progress, findings and blockers. **Your agent team** follows the coordinator and native child sessions. The visible card requests updates every second during active work and every three seconds otherwise. No separate Velvet APK, recurring command or operator link is required.

<img src="docs/mobile-summary.png" width="330" alt="Official OpenCode Android conversation showing the selected model, verified result and native team">

Tap the team heading to fold the roster and keep the findings visible. The colored segments follow task states. Labels and symbols distinguish active, blocked and accepted work. Each member shows the model reported by OpenCode when available.

The card belongs to that plan and can scroll out of view. A child finishing does not guarantee task acceptance. Tested on the official Android client in an API 35 emulator. Physical phones and official iOS remain unverified. Clients without MCP Apps still get the normal chat reply. The optional [standalone board](GUIDE.md#phones-and-remote-work) supports manual approvals and remote nodes.

## What the team does

![A completed writing task and a software plan awaiting approval](docs/board.png)

| Choose | What happens |
| --- | --- |
| `writer` | One agent drafts a result. |
| `software` | Design, architecture review, implementation, review, validation and delivery. A reviewer can send work back for revision. |
| `research` or `article` | Turn a question into evidence, then route the findings to a writer and editor. |
| `marketing`, `networking` or `video` | Prepare campaign drafts, event plans or a captioned demo using your available tools. |

<details>
<summary>See the same report on desktop and mobile</summary>

<img src="docs/report.png" width="72%" alt="Desktop report with the approval note and writer response"> <img src="docs/phone.png" width="23%" alt="Phone browser showing the writer report and Follow up button">

</details>

Each project stores its own tasks in `.velvet/`. Keep this folder out of Git. The board contains plaintext task history and may include sensitive material. Run workers only in trusted projects. A shell-enabled agent has the permissions of its local account.

OpenCode's parent session owns Velvet approvals and reports. OpenCode's built-in `general` and `explore` subagents carry out claimed roles. Independent tasks can run concurrently, with a maximum of three child sessions. Tasks that share files or depend on earlier work remain sequential. If subagents are unavailable or denied by the OpenCode permission settings, the parent completes the role itself.

## Troubleshooting and removal

- **Missing tools** — Run `opencode mcp list` from the project and look for `velvet connected`. Give OpenCode a few seconds after startup. Check for a project configuration overriding the global entry.
- **Launcher unavailable** — Add `~/.local/bin` to PATH or use the full path printed by the installer. On PowerShell, run `& "$HOME\.local\bin\velvet.cmd"`.
- **Update** — Run the install command again. The installer stops if another program owns a conflicting entry.
- **Remove** — Run `python "$HOME/.local/share/velvet-relay/uninstall.py" --remove` on Windows or `python3 "$HOME/.local/share/velvet-relay/uninstall.py" --remove` on macOS/Linux. This keeps project history, version files and backups.

See the [operator guide](GUIDE.md) for custom teams, skill evaluations, Docker, mixed runtimes, remote nodes and local development. Velvet Relay is an independent project inspired by [AutoByteus](https://autobyteus.com/).
