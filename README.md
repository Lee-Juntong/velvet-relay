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

Restart OpenCode. In your project session, ask for work directly, for example **"Use Velvet to add a compact welcome section to the README and run the relevant checks."** OpenCode plans the team, records approval for the task you just requested, and runs every role in that same session using its normal file and terminal tools. Ask **"Use Velvet to plan a migration, but don't run it yet"** to leave the proposal pending for review.

The Velvet task history keeps role instructions, evidence, review findings and handoffs. The parent session stays in your OpenCode conversation and can run up to three independent roles concurrently in native OpenCode child sessions. Tasks with dependencies wait their turn. No separate worker or dashboard is needed for ordinary work. Use `/velvet status` to inspect the board. Start `velvet` only when you want the optional visual task board, mobile approvals, or remote-node features.

[![OpenCode coordinates two Velvet roles, launches built-in subagents, and records the results in the same project session](docs/opencode-session.png)](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay-demo.mp4)

## See your agents in OpenCode Desktop

**Velvet Team** is an integrated side panel for **OpenCode Desktop 2.5.1**. It opens when native subagents start. Use the command palette's **Toggle Velvet team** entry, `/velvet-team`, or Ctrl+Alt+Y to toggle it. The panel lists the coordinator and native descendants, updates their execution and permission states, and opens their original OpenCode sessions when clicked. **Refresh team** reloads cached session metadata.

The design borrows AutoByteus's visible team organization. OpenCode supplies execution, authenticated session data, permissions, navigation and the reactive UI runtime. The panel starts no additional server and sends no data to another service. It scopes the list to the current session family.

**Finished** describes a native session's outcome. Velvet tasks have separate approvals and acceptance results, available through `/velvet status`. A child can finish with a finding that pauses its Velvet task.

The GUI plugin interface is experimental and changed after 2.5.1. This release's panel is tested only with 2.5.1 and does not claim compatibility with 2.6+. The MCP server and `/velvet` command remain the integration for other OpenCode clients.

The demo uses real Display 1 captures of OpenCode Desktop with SSS GPT-6.1 Terra. It shows two native Explore agents reviewing source in one session, followed by a separate code task where two native General agents create independent modules. The parent reads the files, passes Node assertions and records Velvet reports. A follow-up was needed to finish the remaining workflow stages after the model first stopped at `ready`. Both tasks then reached `done`. Captions identify the sessions and the edit removes waiting and provider retries.

<details>
<summary>Open the original child session from a team card</summary>

![The actual OpenCode General child with its Patch and Read calls and the created module](docs/opencode-child.png)

</details>

## Work from a phone

**Use [OpenCode Mobile](https://opencode.ai/mobile) for remote coding sessions.** Run `opencode pair --remote` on your computer, review its network prompt and scan the one-time QR in the official app within five minutes. Your computer runs the sessions and must stay online. The [remote connection](https://opencode.ai/docs/cli/web/) exposes your OpenCode server through an encrypted tunnel. Installing Velvet never enables it.

In a paired session, ask OpenCode to use Velvet to complete work on the connected computer. OpenCode's permission prompts still govern file and terminal actions. Velvet records approval for the task the user explicitly asked it to perform. Plan-only requests remain pending.

**The [optional Android APK](https://github.com/Lee-Juntong/velvet-relay/releases/latest/download/VelvetRelay.apk) is a dedicated board for approvals.** You can also open the board in a phone browser. The APK supports Android 8+ and has a **Try demo** button. For live use, open a [private HTTPS connection to the board](GUIDE.md#phones-and-remote-work) and use the Velvet operator link. OpenCode pairing codes belong in OpenCode Mobile. Never share either link.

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
