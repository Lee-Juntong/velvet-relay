"""Check an existing single-batch review using OpenCode 2.6 session exports. No model calls."""
import json
import re
import shutil
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def export(sid):
    require(re.fullmatch(r"ses_[a-zA-Z0-9_-]+", sid), "Invalid session ID")
    return json.loads(subprocess.check_output([shutil.which("opencode"), "session", "export", sid]))


def check(parent, expected):
    messages = export(parent)["messages"]
    calls = [p for m in messages for p in m.get("content", []) if p["type"] == "tool"]
    batches = [p for p in calls if p["name"] == "velvet_parallel"]
    require(len(batches) == 1, "Expected exactly one batch")
    rows = json.loads(batches[0]["state"]["content"][0]["text"].splitlines()[0])
    require(len(rows) == len(expected) and {r["goal"] for r in rows} == expected.keys(), "Unexpected task roster")
    replies = {m["metadata"]["childID"] for m in messages if m.get("metadata", {}).get("source") == "subagent"
               and m["metadata"]["state"] == "completed"}
    require(len(replies) == len(rows) and replies == {r.get("sessionID") for r in rows}, "Check background results")
    done = {p["state"]["input"]["task"] for p in calls if p["name"] == "velvet_report"
            and p["state"]["status"] == "completed" and json.loads(p["state"]["content"][0]["text"])["complete"]}
    require(done == {r["task"] for r in rows}, "Check Velvet reports")
    starts, ends = [], []
    for row in rows:
        child = export(row["sessionID"])
        info, goal = child["info"], row["goal"]
        require(info["parentID"] == parent and info["outcome"] == "succeeded" and info["title"] == goal, "Wrong child")
        answers = [m for m in child["messages"] if m["type"] == "assistant"]
        require(answers, "Missing assistant response")
        for item in [info, *answers]:
            model = item["model"]
            require(model["providerID"] + "/" + model["id"] == expected[goal], "Wrong model for " + goal)
        starts.append(info["time"]["busy"])
        ends.append(info["time"]["idle"])
        print(goal, expected[goal], ends[-1] - starts[-1], "ms")
    overlap = min(ends) - max(starts)
    print("Start spread", max(starts) - min(starts), "ms. Common busy time", overlap, "ms.")
    require(overlap > 0, "No shared execution interval")


if __name__ == "__main__":
    require(len(sys.argv) in (4, 5), "Usage: check_parallel.py SESSION goal=provider/model goal=provider/model ...")
    check(sys.argv[1], dict(arg.split("=", 1) for arg in sys.argv[2:]))
