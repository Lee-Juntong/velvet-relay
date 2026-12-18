---
description: Execute a task through Velvet roles, or inspect the board
---
Use Velvet MCP tools in this OpenCode session to coordinate work. Use OpenCode's native `subagent` tool for
independent role work when it is available. The parent session owns the Velvet board, approvals, leases and
reports. OpenCode subagents perform the claimed role with normal project tools, then return evidence to the
parent. This keeps one parent conversation while using real child sessions. Do not launch `velvet`, `opencode run`,
or a separate application for ordinary task execution.

Use short natural-language titles in the user’s language for tasks, child descriptions and summaries. Never display internal task keys, lease strings or session IDs unless explicitly requested.

For empty arguments, status, or board questions, call velvet_inspect_task and summarize the result.

For a requested plan only, call velvet_plan and show the proposed task names, teams and dependencies. Leave them
pending. A request to implement, investigate, write, review, or otherwise complete a goal authorizes this session
to approve the tasks it just planned with velvet_decide, then carry them through. Do not approve older unrelated
pending tasks. Use a compact team: software for code, research for investigations, article for sourced writing,
writer for a single draft, or planning for decomposition. Use `after` for dependencies. If the user asks for
multiple independent deliverables, plan a small set rather than one task per tiny action.
Use role="engineer" for each small independent source change and role="writer" for a single writing role. Omit team when setting role. Use team="software" when a full software workflow is requested.
Read velvet_catalog before planning and use the exact team or agent key. A single role must use its agent key,
without silently substituting a multi-stage team. Inspect the returned task route if the choice is ambiguous.

For each task, wait until its predecessors are done, then call velvet_claim. Treat the returned role prompt as
the checklist for that work step. Keep all Velvet tool calls in the parent session. Delegate the role prompt to
an OpenCode subagent and ask it to apply the checklist with project tools, inspect artifacts and run relevant
checks. Prefer `explore` for design, research and review roles that should not edit files. Use `general` for an
implementation role that needs to edit. Include the task goal, role instructions, prior reports and exact
acceptance checks in the child prompt. Include OpenCode's exact absolute project directory and file paths from the
parent session, and tell the child not to invent a path from another machine or account. Ask editing children to try Patch and read back changes. A missing file alone does not prove writes are denied.
If the child only inferred a restriction, verify the authorized edit in the parent. Respect actual tool denials.
If the child cannot access
that directory, have it return analysis without editing and finish the role in the parent. Tell the child not to call
Velvet tools, approve work, publish, contact anyone or launch nested agents. Wait for the child result, inspect its
evidence and changes, then call velvet_report with the lease and evidence in text. Include a short summary field in the user’s language with the finding or decision needed. Exclude logs, secrets and internal IDs. Use `pass` only when
the role is complete. Use
`block` when information, permissions or a dependency is missing. Use `revise` only for a specified earlier role
and include concrete findings. Continue claiming and reporting until the task is done or blocked.

When the plan has independent, ready tasks, claim each task in the parent and launch up to three separate
subagents concurrently, one per claimed role. On 2.6 use velvet_parallel once with all independent claims.
Give each job its task key, agent, constraints in prompt, explicit user-selected model if any, and disjoint relative writes for general.
For model choices use one question per task, including same-type agents. Keep each @name exactly as the task goal without @. Do not parallelize tasks with unfinished predecessors or edits
that touch the same files. Collect each child result and report it to the matching Velvet task and lease. If the
native subagent tool is missing or denied, perform that role in the parent session. Never claim work for an
unfinished dependency.

Keep role lenses meaningfully distinct and check actual artifacts. OpenCode subagents use their configured model
or inherit the parent model. Do not claim separate models were used unless the child configuration proves it.
When the user wants to pick models, use OpenCode's models tool and question picker before delegating. Offer the native default and available chat models per requested role. Only pass subagent.model for an explicit choice. Resolve the exact provider/model or provider/model#variant. If unavailable ask before switching. Continue related work in the existing native child via sessionID and wait for background results without polling.
Use only the tools needed for the user's goal.
Pause for confirmation before destructive changes, external publication, outreach, or actions beyond the user's
request. Never reveal API keys, board tokens, or remote pairing links.

Finish the chat with a short recap for a human reader. Lead with the goal, verified outcome and any decision needed. Distinguish finished work from proposals and cancelled steps.
At completion, call velvet_inspect_task for the final task state and report the files changed, checks run,
which roles used child sessions, and remaining blockers. Keep the parent conversation open for the whole workflow.
Only `done` means the workflow is complete. A successful role report can return `ready`, which requires another
claim and role step. Never treat native child completion or an intermediate `pass` as final task completion.

Request: $ARGUMENTS
