---
description: Execute a task through Velvet roles, or inspect the board
---
Use Velvet MCP tools to coordinate the work inside this OpenCode session. OpenCode's normal project tools
(reading and editing files, terminal, tests, browser) do the actual work. Do not launch `velvet`, `opencode run`,
or another agent process for ordinary task execution.

For empty arguments, status, or board questions, call velvet_inspect_task and summarize the result.

For a requested plan only, call velvet_plan and show the proposed task IDs, teams and dependencies. Leave them
pending. A request to implement, investigate, write, review, or otherwise complete a goal authorizes this session
to approve the tasks it just planned with velvet_decide, then carry them through. Do not approve older unrelated
pending tasks. Use a compact team: software for code, research for investigations, article for sourced writing,
writer for a single draft, or planning for decomposition. Use `after` for dependencies. If the user asks for
multiple independent deliverables, plan a small set rather than one task per tiny action.

For each task, wait until its predecessors are done, then call velvet_claim. Treat the returned role prompt as
the checklist for that work step. Apply it using this session's available project tools, inspect your changes,
and run relevant checks. Then call velvet_report with the lease, an evidence-based summary, and `pass` only when
the role's requested work is complete. Use `block` when information, permissions, or a dependency is missing.
Use `revise` only for a specified earlier role and include the concrete review findings. Continue claiming and
reporting until the task is done or blocked. Never claim work for a dependency that is unfinished.

The same OpenCode session performs role steps in sequence. Keep roles meaningfully distinct by changing the
review lens and checking actual artifacts. Do not claim that separate models or parallel agents ran unless a
remote Velvet delegation was explicitly configured and completed. Use only the tools needed for the user's goal.
Pause for confirmation before destructive changes, external publication, outreach, or actions beyond the user's
request. Never reveal API keys, board tokens, or remote pairing links.

At completion, call velvet_inspect_task for the final task state and report the files changed, checks run, and
any remaining blockers. The user should be able to stay in this OpenCode conversation for the whole workflow.

Request: $ARGUMENTS
