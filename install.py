"""Velvet Relay installer. The release builder appends a verified source bundle."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile

VERSION = "0.11.0"
FILES = ("board.py bridges.py creator.py node.py transfer.py packages.py relay.py teams.py worker.py "
         "project.py phone.html team.html capture.cjs video.py examples/config.json examples/shots.json velvet.md install.py "
         "opencode-plugin/package.json opencode-plugin/index.js opencode-plugin/gui-experimental.cjs "
         "opencode-plugin/gui/plugin.toml opencode-plugin/gui/init.js").split()

PAYLOAD = DIGEST = None


def atomic(path, data, mode=0o600):
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data)
    temp = Path(stream.name)
    try:
        temp.chmod(mode)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def bundle(root):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.writestr(name, (root/name).read_bytes())
    return data.getvalue()


def build(destination):
    source = Path(__file__).read_text(encoding="utf8")
    data = bundle(Path(__file__).parent)
    body = base64.b64encode(data).decode()
    payload = f"PAYLOAD = '{body}'\nDIGEST = '{hashlib.sha256(data).hexdigest()}'\n"
    source = source.replace("PAYLOAD = DIGEST = None", payload, 1)
    atomic(Path(destination), source.encode("ascii"))


def config_text(original, entry, owned, keys=("mcp", "servers", "velvet")):
    """Splice one property while preserving user JSONC comments, commas and formatting."""
    token = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|.', re.S)
    masked = "".join(re.sub(r"[^\r\n]", " ", s) if s.startswith("/") else s
                     for s in token.findall(original))
    clean = re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])',
                   lambda m: " " if m[0] == "," else m[0], masked)
    decoder = json.JSONDecoder()
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate configuration keys")
        return dict(pairs)
    root = json.loads(clean, object_pairs_hook=unique)
    start = len(clean)-len(clean.lstrip())
    for i, part in enumerate(keys):
        if not isinstance(root, dict):
            raise ValueError("Expected an object in the OpenCode MCP configuration")
        if part not in root:
            if entry is None:
                return original
            value = entry
            for child in reversed(keys[i+1:]):
                value = {child: value}
            addition = json.dumps(part) + ": " + json.dumps(value) + ("," if root else "")
            return original[:start+1] + "\n  " + addition + "\n" + original[start+1:]
        pos = start+1
        previous = None
        while True:
            key_start = re.compile(r"\s*").match(clean, pos).end()
            key, end = decoder.raw_decode(clean, key_start)
            value_start = re.compile(r"\s*:\s*").match(clean,end).end()
            current, end = decoder.raw_decode(clean, value_start)
            comma = re.compile(r"\s*,").match(masked, end)
            if key == part:
                break
            previous = comma.end()-1
            pos = comma.end()
        root, start = current, value_start
    if keys == ("experimental", "mcp_apps"):
        if type(current) is not bool:
            raise ValueError("Expected boolean experimental.mcp_apps")
        return original if current == entry else original[:start]+json.dumps(entry)+original[end:]
    if current == entry:
        return original
    if not owned or not isinstance(current,dict) or current.get("command") != owned:
        raise ValueError("A different global MCP server already uses the name velvet")
    if entry is None:
        if comma:
            return original[:key_start]+original[comma.end():]
        if previous is not None:
            return original[:previous]+original[previous+1:key_start]+original[end:]
        return original[:key_start]+original[end:]
    return original[:start]+json.dumps(entry)+original[end:]


def install(data, home, remove=False):
    if sys.version_info < (3,10):
        raise SystemExit("Use Python 3.10 or newer.")
    home = home.resolve()
    root = home/".local/share/velvet-relay"
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home/".config").resolve()/"opencode"
    paths = [config/name for name in ("opencode.jsonc","opencode.json")]
    existing = [p for p in paths if p.exists()]
    if len(existing) > 1:
        raise ValueError("Both global OpenCode config files exist. Consolidate them before installing.")
    path = existing[0] if existing else paths[1]
    before = path.read_bytes() if path.exists() else b"{}\n"
    text = before.decode("utf-8-sig")
    command = config/"commands/velvet.md"
    windows = os.name == "nt"
    launcher = home/".local/bin"/("velvet.cmd" if windows else "velvet")
    state = root/"installed.json"
    prior = json.loads(state.read_text()) if state.exists() else {}
    plugin = config/"plugins/velvet-team"
    targets = {launcher: launcher.name, command: command.name}
    moved = {}
    for name in FILES:
        if not name.startswith("opencode-plugin/"):
            continue
        target = plugin/Path(name).name
        if target.name in ("plugin.toml", "init.js"):
            if target.exists():
                moved[target] = 'opencode-plugin/'+target.name
            target = plugin/"gui"/target.name
        targets[target] = name
    for target, key in (targets | moved).items():
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != prior.get(key):
            raise ValueError(f"Refusing to overwrite an unrelated or modified file at {target}")
    location = root/VERSION
    args = [sys.executable,"-E","-s",str(location/"relay.py")]
    server = dict(type="local",command=args+["mcp"],protocol="legacy",codemode=False)
    updated = config_text(text, None if remove else server, prior.get("command"))
    if text != updated:
        if path.exists():
            atomic(root/("backup-"+hashlib.sha256(before).hexdigest()[:12]+".jsonc"),before)
        if config_text(updated, None if remove else server, server["command"]) != updated:
            raise ValueError("Invalid configuration update")
    if not remove:
        exe = shutil.which("opencode")
        if not exe:
            raise ValueError("Install OpenCode 2 and put opencode on PATH first.")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in FILES:
                atomic(location/name,archive.read(name))
        subprocess.run([*args,"--help"],check=True,stdout=subprocess.DEVNULL)
        wrapper = ("@echo off\r\n"+subprocess.list2cmdline(args)+" %*\r\n" if windows else
                   "#!/bin/sh\nexec "+shlex.join(args)+' "$@"\n')
        atomic(launcher, wrapper.encode(), 0o700)
        atomic(command,(location/"velvet.md").read_bytes())
        for target, key in sorted(targets.items(), key=lambda pair: pair[0].name=="package.json"):
            if key.startswith("opencode-plugin/"):
                atomic(target,(location/key).read_bytes())
        try:
            version = subprocess.run([exe,"--version"],capture_output=True,text=True,timeout=15).stdout
        except (OSError, subprocess.TimeoutExpired):
            version = ""
        if re.search(r"2\.5\.1\b",version):
            manifest = plugin/"package.json"
            atomic(manifest,manifest.read_bytes().replace(b"./plugin.toml",b"./gui-experimental.cjs"))
        info = {key:hashlib.sha256(target.read_bytes()).hexdigest() for target,key in targets.items()}
        atomic(state,json.dumps(dict(info,command=server["command"])).encode())
        atomic(root/"uninstall.py",(location/"install.py").read_bytes())
    if updated != text:
        if path.exists() and path.read_bytes() != before:
            raise ValueError("OpenCode settings changed during setup. Run the installer again.")
        atomic(path,updated.encode("utf-8-sig" if before.startswith(b"\xef\xbb\xbf") else "utf8"))
    for old in moved:
        old.unlink()
    if remove:
        for target in (*targets,state):
            target.unlink(missing_ok=True)
        print("Velvet removed from OpenCode. Project boards, backups and version files retained.")
        return
    print(f"Installed Velvet Relay {VERSION} for all OpenCode projects.")
    print("Restart OpenCode and type /velvet followed by a goal.")
    print("OpenCode Desktop 2.6 and 2.5.1 also get a Velvet Team side panel (Ctrl+Alt+Y).")
    print("Optional mobile cards: velvet mobile choose (or velvet mobile enable PROJECT)")
    print("Open the board from your project with", "velvet" if shutil.which("velvet") else str(launcher))


def main():
    if "--build" in sys.argv:
        return build(sys.argv[sys.argv.index("--build")+1])
    if PAYLOAD:
        data = base64.b64decode(PAYLOAD)
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError("Incomplete release bundle")
    else:
        data = bundle(Path(__file__).parent) if "--remove" not in sys.argv else b""
    install(data,Path.home(),"--remove" in sys.argv)


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        sys.exit(f"Setup failed. {error}")
