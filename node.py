"""Private network transport. Peer credentials cannot approve tasks or browse the board."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import secrets
import urllib.request
import webbrowser
import threading
import shutil
import subprocess

import board as db
from teams import require
from worker import settings


def call(name, body):
    peer = settings()["peers"][name]
    req = urllib.request.Request(peer["url"].rstrip("/") + "/peer", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + os.environ[peer["key_env"]],
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)


def receive(data):
    with db.board() as b:
        if "receipt" in data:
            t = b["tasks"][data["id"]]
            require("receipt" in t and secrets.compare_digest(data["receipt"], t["receipt"]), "Unknown receipt")
            return dict(status=t["status"], history=t["history"])
        t = db.new(b, data["goal"], data["team"], context="Incoming peer task. Review before running.")
        t["receipt"] = secrets.token_urlsafe(32)
        return dict(id=t["id"], receipt=t["receipt"])


def delegate(peer: str, team: str, goal: str):
    """Propose sending exactly this goal to a named peer and team. A human must approve outbound sharing."""
    require(peer in settings().get("peers", {}), "Unknown peer")
    with db.board() as b:
        t = db.new(b, goal, "planning")
        t.update(team=team, destination=peer, steps=[], roles={})
        return t["id"]


def dispatch(task):
    with db.board() as b:
        t = b["tasks"][task]
        require(t["status"] == "outbound", "Not approved for transmission")
        t["status"] = "sending"
    peer = t["destination"]
    try:
        ref = call(peer, dict(team=t["team"], goal=t["goal"]))
        receipt = ref["id"]
    except Exception:
        with db.board() as b:
            t = b["tasks"][task]
            t["status"] = "paused"
            db.record(t, "system", "Delivery uncertain. Check destination before retrying.")
        raise
    with db.board() as b:
        t = b["tasks"][task]
        t.update(status="waiting", remote=peer, ref=ref)
        db.record(t, peer, "Delegated to " + receipt)
    return task


def send(peer, team, goal):
    key = delegate(peer, team, goal)
    db.decide(key, "approve")
    return dispatch(key)


def sync(task):
    with db.board() as b:
        t = b["tasks"][task]
        peer, ref = t["remote"], t["ref"]
    result = call(peer, ref)
    with db.board() as b:
        t = b["tasks"][task]
        t["history"] = t["history"][:2] + result["history"]
        t["remote_status"] = result["status"]
        if result["status"] in ("done", "cancelled"):
            t["status"] = result["status"]
    return result


def model_label(ref):
    if not isinstance(ref, dict) or not ref.get("id"):
        return ""
    variant = ref.get("variant")
    return "/".join(filter(None, [ref.get("providerID"), ref["id"]])) + (
        "#" + variant if variant and variant != "default" else "")


def families(tasks):
    """Read only board-linked OpenCode session families in this exact project."""
    linked = {t["coordinator"] for t in tasks if t.get("coordinator")}
    cli = shutil.which("opencode")
    if not linked:
        return []
    if not cli:
        return None
    # A Windows batch shim invokes cmd.exe. Do not interpolate a workspace name into it.
    if os.name == "nt" and cli.lower().endswith((".cmd", ".bat")):
        desktop = Path(os.environ.get("LOCALAPPDATA", ""))/"Programs/ai.opencode.desktop/opencode-cli.exe"
        if desktop.is_file():
            cli = str(desktop)
        elif any(c in str(Path.cwd()) for c in '&|<>^%!()'):
            return None
    try:
        proc = subprocess.run([cli, "api", "session.list", "--param", "directory=" + str(Path.cwd()),
                               "--param", "archived=false", "--param", "limit=100"],
                              capture_output=True, timeout=5, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        rows = [r for r in json.loads(proc.stdout)["data"]
                if Path(r["location"]["directory"]) == Path.cwd() and not r["time"].get("archived")]
        groups = []
        for root in rows:
            if root.get("parentID") or root["id"] not in linked:
                continue
            members, seen = [root], {root["id"]}
            for parent in members:
                for row in rows:
                    if row.get("parentID") == parent["id"] and row["id"] not in seen:
                        seen.add(row["id"])
                        members.append(row)
            groups.append([dict(title=r.get("title") or "Untitled session", model=model_label(r.get("model")),
                role=(r.get("agent") or "Subagent") if i else "Coordinator",
                state="Active" if (r["time"].get("busy") or 0) > (r["time"].get("idle") or 0)
                else (r.get("outcome") or "idle").capitalize()) for i,r in enumerate(members)])
        return groups
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        return None


def dashboard(data):
    action = data.get("action")
    if action == "new":
        return db.plan([dict(team=data["team"], goal=data["goal"])])
    if action == "follow":
        return db.handoff(data["id"], data["goal"])
    if action == "send":
        return send(data["peer"], data["team"], data["goal"])
    if action == "show":
        return db.inspect_task(data["id"])
    if action == "list":
        pkg = db.catalog()
        data = db.inspect_task()
        return dict(data, families=families(data["tasks"]), teams=list(pkg["teams"]), roles=list(pkg["agents"]),
                    peers=list(settings().get("peers", {})), project=Path.cwd().name)
    return db.decide(data["id"], action, data.get("note", ""))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, content, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path in ("/", "/?demo"):
            self.reply(Path(__file__).with_name("phone.html").read_bytes(), "text/html")
        else:
            self.send_error(404)

    def do_POST(self):
        token = {"/peer": self.server.peer, "/board": self.server.admin}.get(self.path)
        if not token or not secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token):
            return self.reply(b'"Unauthorized"', status=401)
        try:
            size = int(self.headers["Content-Length"])
            require(0 < size <= 1000000, "Bad request size")
            data = json.loads(self.rfile.read(size))
            value = (receive if self.path == "/peer" else dashboard)(data)
            self.reply(json.dumps(value).encode())
        except Exception as error:
            self.reply(json.dumps(str(error) if isinstance(error, ValueError) else "Request failed").encode(), status=400)


def server(host, port):
    http = ThreadingHTTPServer((host, port), Handler)
    http.admin = os.getenv("VELVET_ADMIN") or secrets.token_urlsafe(32)
    http.peer = os.getenv("VELVET_PEER")
    require(len(http.admin) >= 24 and (not http.peer or len(http.peer) >= 24 and http.peer != http.admin),
            "Use distinct random tokens of 24+ characters")
    return http


def serve(host, port, watch=None):
    with server(host, port) as http:
        url = os.getenv("VELVET_URL", f"http://{host}:{port}") + "/#" + http.admin
        print("Private operator link", url, flush=True)
        if watch:
            print("Watching approved tasks. Press Ctrl+C to stop.", flush=True)
            threading.Thread(target=watch, daemon=True).start()
            if not os.environ.get("VELVET_NO_BROWSER"):
                webbrowser.open(url)
        try:
            import qrcode
            code = qrcode.QRCode(border=2)
            code.add_data(url)
            code.print_ascii(invert=True)
        except (ImportError, UnicodeError):
            pass
        http.serve_forever()
