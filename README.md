# Velvet Relay

**Give OpenCode a team, review the plan, and see what each agent delivered.** Velvet Relay adds task tracking, human approvals and handoffs to your existing OpenCode projects, using OpenCode's built-in subagents for independent role work.

[Watch the OpenCode session demo](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4) · [Operator guide](GUIDE.md) · [Release downloads](https://github.com/Lee-Juntong/velvet-relay/releases/latest)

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

On a paired client that exposes server commands, use **`/velvet-agents`** to request a snapshot in the current conversation. It uses a model turn and may incur provider charges. The server command was verified on Desktop. The official mobile app was not tested on a physical device.

For live updates, the **Velvet phone board** groups agents by parent and refreshes every three seconds while visible. Run `velvet serve` in the same project and open its private operator link over [private HTTPS](GUIDE.md#phones-and-remote-work). New plans created through the 2.6 plugin link the board to the native parent. The Android board was tested against live sessions on an API 35 emulator.

In a paired session, ask OpenCode to use Velvet to complete work on the connected computer. OpenCode's permission prompts still govern file and terminal actions. Velvet records approval for the task the user explicitly asked it to perform. Plan-only requests remain pending.

**The [optional Android APK](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay.apk) is a dedicated board for teams and approvals.** You can also open the board in a phone browser. This debug APK uses a new signing key. An older debug build may require removal, which clears saved pairing data. The APK supports Android 8+ and has a **Try demo** button. For live use, open a [private HTTPS connection to the board](GUIDE.md#phones-and-remote-work) and use the Velvet operator link. OpenCode pairing codes belong in OpenCode Mobile. Never share either link.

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
