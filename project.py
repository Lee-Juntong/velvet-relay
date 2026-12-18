"""Per-user, per-folder opt-in for OpenCode's experimental MCP Apps."""
import hashlib
import json
import os
from pathlib import Path
from install import atomic, config_text


def marker(root):
    key = hashlib.sha256(os.fsencode(os.path.normcase(root.resolve()))).hexdigest()
    return Path.home()/".local/share/velvet-relay/projects"/(key+".json")


def enabled():
    return marker(Path.cwd()).is_file()


def choose():
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
        window = tk.Tk()
        window.withdraw()
    except Exception as error:
        raise ValueError("No folder picker. Use velvet mobile enable PROJECT") from error
    try:
        folder = filedialog.askdirectory(title="Choose an OpenCode project", mustexist=True)
        if folder:
            action = "disable" if marker(Path(folder)).exists() else "enable"
            note = ("Enable experimental MCP Apps for all servers here. Automatic delegation follows cards unless explicitly set. Extra model charges may apply."
                    if action == "enable" else "Disable Velvet mobile cards here. Explicit delegation settings remain in effect.")
            if messagebox.askokcancel("Velvet Relay", f"{action.title()} Velvet in {folder}?\n{note}"):
                result = mobile(action, folder)
                messagebox.showinfo("Velvet Relay", result)
                return result
        return "No changes."
    finally:
        window.destroy()


def mobile(action, directory=""):
    if action == "choose":
        return choose()
    root = Path(directory or ".").expanduser().resolve(strict=True)
    config = root/".opencode"
    global_dir = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"opencode"
    if (not root.is_dir() or root in (Path.home(), global_dir.resolve(), Path(root.anchor))
            or config.resolve() != config or config == global_dir.resolve()):
        raise ValueError("Choose a project folder, outside the global configuration")
    state = marker(root)
    if action == "status":
        return f"{root} · Velvet mobile cards " + ("enabled" if state.exists() else "disabled")
    if action not in ("enable", "disable"):
        raise ValueError("Use velvet mobile choose, enable, disable or status")
    paths = [config/name for name in ("opencode.jsonc", "opencode.json")]
    existing = [p for p in paths if p.exists()]
    if any(p.is_symlink() for p in paths) or len(existing) > 1:
        raise ValueError("Ambiguous or linked .opencode configuration")
    path = existing[0] if existing else paths[0]
    before = path.read_bytes() if existing else None
    info = json.loads(state.read_bytes()) if state.exists() else {}
    digest = lambda b: hashlib.sha256(b).hexdigest()
    suffix = " Reload OpenCode in this project."
    if action == "enable":
        raw = before if existing else b"{}\n"
        def splice(data):
            text = data.decode("utf-8-sig")
            updated = config_text(text, True, None, ("experimental", "mcp_apps"))
            return updated.encode("utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf8")
        after = splice(raw)
        if after != raw:
            if splice(after) != after:
                raise ValueError("Invalid project configuration")
            backup = digest(raw) if existing else None
            if backup:
                atomic(state.with_name(backup+".bak"), raw)
            info = dict(name=path.name, installed=digest(after), backup=backup)
            if (path.read_bytes() if path.exists() else None) != before:
                raise ValueError("Project configuration changed during setup")
            atomic(path, after)
        atomic(state, json.dumps(info).encode())
        return f"{root} · Velvet cards enabled. All project MCP servers can show apps." + suffix
    if info and before is not None and path.name == info["name"] and digest(before) == info["installed"]:
        if info["backup"]:
            atomic(path, state.with_name(info["backup"]+".bak").read_bytes())
        else:
            path.unlink()
    else:
        suffix = " Existing MCP Apps settings preserved." + suffix
    state.unlink(missing_ok=True)
    return f"{root} · Velvet cards disabled." + suffix
