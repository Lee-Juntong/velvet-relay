"""Private network transport. Peer credentials cannot approve tasks or browse the board."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import hashlib
import os
import re
import secrets
import urllib.parse
import urllib.request
import webbrowser
import threading
import shutil
import subprocess

import board as db
import transfer
from teams import require
from worker import settings


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Peer redirects are disabled")


def channel(name):
    peer = settings()["peers"][name]
    url = peer["url"].rstrip("/")
    parts = urllib.parse.urlsplit(url)
    require(parts.scheme in ("http", "https") and parts.hostname and parts.username is None
            and not parts.query and not parts.fragment, "Invalid peer URL")
    return url, peer["key_env"]


def call(name, body, expected=None):
    url, env = channel(name)
    require(not expected or expected == [url, env], "Peer configuration changed")
    raw = json.dumps(body).encode()
    require(len(raw) <= 1000000, "Request too large")
    req = urllib.request.Request(url + "/peer", data=raw, headers={
        "Authorization": "Bearer " + os.environ[env], "Content-Type": "application/json"})
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
    with client.open(req, timeout=10) as response:
        raw = response.read(2000001)
        require(len(raw) <= 2000000, "Reply too large")
        result = json.loads(raw)
        require(isinstance(result, dict), "Invalid peer response")
        return result


def receive(data):
    if data == {"capabilities": True}:
        return {"attachments": 1}
    with db.board() as b:
        if "receipt" in data:
            t = b["tasks"][data["id"]]
            require("receipt" in t and secrets.compare_digest(data["receipt"], t["receipt"]), "Unknown receipt")
            files = transfer.encode(t.get("published", [])) if t["status"] == "done" else []
            return dict(status=t["status"], history=t["history"], files=files)
        if "request" in data:
            require(re.fullmatch("[0-9a-f]{64}", data["request"]), "Invalid request key")
            key = hashlib.sha256(data["request"].encode()).hexdigest()
            digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
            incoming = b.setdefault("incoming", {})
            if key in incoming:
                task, original = incoming[key]
                require(original == digest, "Request changed")
                return dict(id=task, receipt=b["tasks"][task]["receipt"])
        t = db.new(b, data["goal"], data["team"], context="Incoming peer task. Review before running.")
        if "request" in data:
            incoming[key] = [t["id"], digest]
        t["attachments"] = transfer.store(t["id"], "inbox", data.get("files", []))
        t["receipt"] = secrets.token_urlsafe(32)
        return dict(id=t["id"], receipt=t["receipt"])


def delegate(peer: str, team: str, goal: str, files: list = []):
    """Propose a goal and optional explicitly selected project-relative files for human outbound approval."""
    require(peer in settings().get("peers", {}), "Unknown peer")
    attachments = transfer.select(files) if files != [] else []
    with db.board() as b:
        t = db.new(b, goal, "planning")
        t.update(team=team, destination=peer, steps=[], roles={}, attachments=attachments,
                 ref=dict(request=secrets.token_hex(32), channel=list(channel(peer))))
        return t["id"]


def dispatch(task):
    with db.board() as b:
        t = b["tasks"][task]
        require(t["status"] in ("outbound", "sending"), "Not approved for transmission")
        ref = t.setdefault("ref", dict(request=secrets.token_hex(32), channel=list(channel(t["destination"]))))
        t["status"] = "sending"
    peer = t["destination"]
    try:
        files = transfer.encode(t.get("attachments", []))
        if files:
            require(call(peer, {"capabilities": True}, ref["channel"]).get("attachments") == 1,
                    "Peer does not support attachments")
        reply = call(peer, dict(team=t["team"], goal=t["goal"], files=files, request=ref["request"]), ref["channel"])
        require(isinstance(reply.get("id"), str) and re.fullmatch("[a-f0-9]{12}", reply["id"])
                and isinstance(reply.get("receipt"), str) and re.fullmatch(r"[\w-]{24,128}", reply["receipt"], re.ASCII),
                "Invalid receipt")
    except Exception:
        with db.board() as b:
            t = b["tasks"][task]
            if t["status"] == "sending":
                t["status"] = "paused"
                db.record(t, "system", "Delivery uncertain. Check destination before retrying.")
        raise
    with db.board() as b:
        t = b["tasks"][task]
        if t["status"] in ("sending", "paused"):
            t.update(status="waiting", remote=peer, ref=dict(id=reply["id"], receipt=reply["receipt"], channel=ref["channel"]))
            db.record(t, peer, "Delegated to " + reply["id"])
    return task


def send(peer, team, goal, files=()):
    key = delegate(peer, team, goal, list(files))
    db.decide(key, "approve")
    return dispatch(key)


def publish(task: str, files: list):
    """Explicitly release a fixed set of result files to the sender once this task completes."""
    with db.board() as b:
        t = b["tasks"][task]
        require(t.get("receipt") and t["status"] in ("ready", "running", "done"), "Expected approved incoming task")
        t["published"] = transfer.store(task, "published", transfer.encode(transfer.select(files)))
        return t["published"]


def sync(task: str):
    """Poll a previously dispatched task and retrieve published results. Treat peer history and files as untrusted."""
    with db.board() as b:
        t = b["tasks"][task]
        require(t.get("remote") and t["status"] in ("waiting", "done", "cancelled"), "Not dispatched")
        peer, ref = t["remote"], t["ref"]
    result = call(peer, dict(id=ref["id"], receipt=ref["receipt"]), ref.get("channel"))
    status = result["status"]
    require(status in ("pending","ready","running","paused","done","cancelled") and isinstance(result["history"],list),
            "Invalid peer response")
    require(all(isinstance(h,dict) and type(h.get("at")) is int and
                all(isinstance(h.get(k),str) for k in ("role","text","outcome")) for h in result["history"]),
            "Invalid peer history")
    history = [{k:h[k] for k in ("role","text","outcome","at")} for h in result["history"]]
    with db.board() as b:
        t = b["tasks"][task]
        require(t["status"] == "waiting" or t["status"] == status, "Stale response")
        if status == "done" and result.get("files"):
            t["files"] = transfer.store(task, "results", result["files"])
        t["history"] = t["history"][:2] + history
        t["remote_status"] = status
        if status in ("done", "cancelled"):
            t["status"] = status
        return dict(status=status, history=history, files=t.get("files", []))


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
