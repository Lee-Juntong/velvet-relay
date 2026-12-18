"""Flat, reusable role definitions. Routes are ordered, and may revisit a role."""
from copy import deepcopy
import re

ROLES = {
    "designer": "Define scope, risks, acceptance checks and implementation design. On return, reconcile the delivery receipt against requirements.",
    "architect": "Independently check the design, failure modes, security and complexity. Return specific design defects for revision.",
    "engineer": "Inspect the workspace, implement the agreed design, test locally and record files, commands and results.",
    "reviewer": "Independently inspect the diff and latest tests for regressions and unmet requirements. Give file-specific findings.",
    "validator": "Exercise the real API or UI against each criterion. Add regression tests, report observed evidence and block on unavailable checks.",
    "delivery": "Update docs and prepare a delivery receipt with verification and rollback. Merge, release or clean up only with explicit separate authorization.",
    "researcher": "Investigate primary sources, keep citations with claims, test alternatives and identify uncertainty.",
    "supervisor": "Set a falsifiable question and evidence standard. On return, check sources and unresolved gaps before signing off.",
    "writer": "Develop an original article in the requested voice with linked evidence, then revise from review.",
    "editor": "Check each claim against sources, audience, voice and publication requirements. Identify concrete edits.",
    "strategist": "Define audience and channel, draft campaign copy and a measurable hypothesis. Revise from evidence.",
    "analyst": "Analyze available campaign metrics, identify confounders and design a follow-up experiment.",
    "networker": "Rank events and guests against the goal, draft personalized introductions and plan a day-of schedule.",
    "operator": "Check the live target if available. Prepare actions for human review. Require separate consent before registrations, posts or outreach.",
    "producer": "Turn product evidence into a shot list using examples/shots.json. For trusted pages use node capture.cjs shots.json frames, add captions, then python video.py demo.mp4 with all frame paths and optional --audio narration.wav. Verify playback with ffmpeg. Do not submit forms.",
    "manager": "Split the request into small tasks with team, acceptance criteria and predecessors. Return a JSON array of {goal,team,after} with zero-based predecessor indexes.",
    "creator": "Inspect role boundaries and evidence of failures. Return a Lite package JSON patch and independent evaluation cases. Avoid embedding private task details.",
}
TEAMS = {
    "software": "designer architect engineer reviewer validator reviewer delivery designer",
    "marketing": "strategist editor analyst strategist",
    "research": "supervisor researcher supervisor", "product": "researcher designer analyst designer",
    "article": "researcher writer editor writer",
    "networking": "networker operator networker",
    "video": "producer", "planning": "manager", "packages": "creator",
}
DEFAULT = dict(agents={k: dict(prompt=v) for k, v in ROLES.items()},
               teams={k: v.split() for k, v in TEAMS.items()},
               orgs={"studio": {"product": ["software", "marketing"], "research": ["software", "article", "marketing"],
                                "software": ["video", "marketing"], "article": ["marketing"],
                                "marketing": ["networking", "video"]}}, skills={}, flows={}, conditions={})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def merge(base, patch):
    result = deepcopy(base)
    for section, changes in patch.items():
        require(section in result and isinstance(changes, dict), "Expected agents, teams, orgs, flows, conditions or skills")
        for name, value in changes.items():
            require(re.fullmatch(r"[\w.-]{1,120}", name), f"Invalid name {name}")
            result[section][name] = value
    for name, text in result["skills"].items():
        require(isinstance(text, str), f"Expected text for {name}")
    for name, spec in result["agents"].items():
        require(isinstance(spec, dict) and isinstance(spec.get("prompt"), str) and spec["prompt"].strip(), name)
        require(set(spec) <= {"prompt", "runtime", "model", "skills", "agent"}, f"Unknown field on {name}")
        require(isinstance(spec.get("skills", []), list) and all(s in result["skills"] for s in spec.get("skills", [])), f"Missing skill for {name}")
        for key in ("runtime", "agent", "model"):
            if key in spec:
                require(re.fullmatch(r"[\w][\w.:/@#+-]*", spec[key]), f"Invalid {key}")
    for name, roles in result["teams"].items():
        require(isinstance(roles, list) and roles and all(r in result["agents"] for r in roles), f"Bad team {name}")
    for name, routes in result["orgs"].items():
        require(isinstance(routes, dict), name)
        for source, targets in routes.items():
            require(isinstance(targets, list) and all(t in result["teams"] for t in [source, *targets]), f"Bad route in {name}")
    for section in ("flows", "conditions"):
        for name, graph in result[section].items():
            members = result["teams"][name] if section == "flows" else result["orgs"][name]
            for src, edges in graph.items():
                require(src in members and isinstance(edges, dict), "Invalid source")
                allowed = members if section == "flows" else members[src]
                for target, rules in edges.items():
                    require(target in allowed and isinstance(rules, list) and rules and
                            all(isinstance(s, str) and s.strip() for s in rules), "Invalid handoff")
    return result


def route(package, team, small):
    steps = package["teams"][team]
    if small and team == "software" and steps == DEFAULT["teams"][team]:
        return [role for role in steps if role not in ("architect", "reviewer")]
    return steps
