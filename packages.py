"""Import only text definitions. No package scripts or tool permissions are installed."""
import json
from pathlib import Path
from teams import require


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def package(path):
    root = Path(path).resolve()
    if root.is_file():
        return read(root)
    result = {k: {} for k in ("agents", "teams", "orgs", "skills", "flows", "conditions")}
    shared = next((p.parent for p in root.parents if p.name in ("agent-teams", "agents", "agent-orgs")), root)
    if (root / "org-config.json").exists():
        shared = root.parent.parent

    def text(folder, file):
        p = (folder / file).resolve()
        require(p.is_relative_to(folder), "External file reference")
        return p.read_text(encoding="utf-8-sig")

    def child(parent, member):
        base = shared if member.get("refScope") == "shared" else parent
        category = "agents" if member.get("refType", "agent") == "agent" else "agent-teams"
        leaf = member["ref"].split(":")[-1]
        require(leaf not in ("", ".", "..") and not any(c in leaf for c in "/\\"), "Bad package reference")
        folder = (base / category / leaf).resolve()
        require(folder.is_relative_to(base), "External directory")
        return folder

    def agent(folder, name):
        skills = {}
        for p in sorted(folder.glob("skills/*/SKILL.md")):
            key = name + "." + p.parent.name
            skills[key] = text(folder, p.relative_to(folder))
        result["skills"].update(skills)
        result["agents"][name] = dict(prompt=text(folder, "agent.md"), skills=list(skills))

    def team(folder, name):
        config = json.loads(text(folder, "team-config.json"))
        members = {}
        for m in config["members"]:
            require(m.get("refType", "agent") == "agent", "A team member must be an agent")
            key = m["memberName"]
            require(key not in members, "Duplicate member")
            members[key] = name + "." + key
            agent(child(folder, m), members[key])
        start = members[config.get("coordinatorMemberName", next(iter(members)))]
        result["teams"][name] = [start] + [x for x in members.values() if x != start]
        if config.get("handoffs"):
            graph = {}
            for edge in config["handoffs"]:
                src, dst = [members[edge[k].strip("/")] for k in ("from", "to")]
                graph.setdefault(src, {}).setdefault(dst, []).extend(edge["rules"])
            result["flows"][name] = graph

    if (root / "org-config.json").exists():
        org = json.loads(text(root, "org-config.json"))
        names = {}
        for m in org["members"]:
            key = m["memberName"]
            name = names[key] = root.name + "." + key
            if m["refType"] == "agent":
                agent(child(root, m), name)
                result["teams"][name] = [name]
            else:
                team(child(root, m), name)
        routes, rules = {}, {}
        for edge in org.get("handoffs", []):
            src, dst = [names[edge[k].strip("/").split("/")[0]] for k in ("from", "to")]
            if dst not in routes.setdefault(src, []):
                routes[src].append(dst)
            rules.setdefault(src, {}).setdefault(dst, []).extend(edge["rules"])
        result["orgs"][root.name] = routes
        result["conditions"][root.name] = rules
    elif (root / "team-config.json").exists():
        team(root, root.name)
    elif (root / "SKILL.md").exists():
        result["skills"][root.name] = text(root, "SKILL.md")
    else:
        agent(root, root.name)
    return result
