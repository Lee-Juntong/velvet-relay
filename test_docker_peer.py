"""Run explicitly with python test_docker_peer.py. Requires a local Linux Docker daemon."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess


def docker(*args, env=None, code=None, fail=False):
    p = subprocess.run(["docker", *args], input=code, capture_output=True, text=True, encoding="utf8",
                       timeout=180, cwd=Path(__file__).parent, env=env)
    if bool(p.returncode) != fail:
        raise RuntimeError(f"Unexpected docker {args[0]} exit {p.returncode}: {p.stderr[-1000:]}")
    return p.stderr if fail else p.stdout.strip()


def run(container, *args, script=None, fail=False):
    cmd = ["-"] if script else ["/app/relay.py", *args]
    return docker("exec", "-i", "-w", "/tmp", container, "python", *cmd, code=script, fail=fail)


# Drop the first receipt on the server after the real SQLite commit, before sending headers.
SERVER = """
import node
reply = node.Handler.reply
def interrupt(self, content, *args, **kwargs):
    if self.path == '/peer' and b'"receipt"' in content:
        node.Handler.reply = reply
        self.close_connection = True
        return
    reply(self, content, *args, **kwargs)
node.Handler.reply = interrupt
with node.server("0.0.0.0",7799) as server:
    server.serve_forever()
"""


def exercise(a, b):
    run(a, script="""
import json, pathlib, urllib.request, urllib.error
for route in ('peer','board'):
    try:
        urllib.request.urlopen('http://receiver:7799/'+route,b'{}',timeout=5)
    except urllib.error.HTTPError as error:
        assert error.code==401
        error.close()
    else:
        raise AssertionError('Missing credentials accepted')
pathlib.Path('/data/config.json').write_text(json.dumps({'peers':{'lab':{
    'url':'http://receiver:7799','key_env':'TARGET_KEY'}}}))
pathlib.Path('jobs.csv').write_bytes(b'product,units,cents\\nA,7,325\\nB,3,450\\n')
""")
    task = run(a, "delegate", "lab", "analyst", "Calculate cart total in cents", "jobs.csv")
    assert "Not approved" in run(a, "dispatch", task, fail=True)
    assert not json.loads(run(b, "show"))["tasks"]
    run(a, "approve", task)
    assert "closed connection" in run(a, "dispatch", task, fail=True)
    assert json.loads(run(a, "show", task))["status"] == "paused"
    remote, = json.loads(run(b, "show"))["tasks"]
    rid = remote["id"]
    assert remote["status"] == "pending" and "receipt" not in remote
    run(a, "approve", task)
    run(a, "dispatch", task)
    assert json.loads(run(b, "show"))["tasks"] == [remote]
    assert json.loads(run(a, "sync", task))["status"] == "pending"
    assert "approved incoming task" in run(b, "publish", rid, "result.txt", fail=True)
    run(b, "approve", rid)
    run(b, script="""
import board, csv, hashlib, pathlib
t, = board.inspect_task()['tasks']
claim = board.claim(t['id'])
attachment, = t['attachments']
assert 'Untrusted input files' in claim['prompt'] and attachment['path'] in claim['prompt']
p = pathlib.Path(attachment['path'])
assert p == pathlib.Path('/data/transfers')/t['id']/'inbox'/'jobs.csv'
assert hashlib.sha256(p.read_bytes()).hexdigest() == attachment['sha256']
with p.open() as f:
    total = sum(int(r['units'])*int(r['cents']) for r in csv.DictReader(f))
pathlib.Path('result.txt').write_text(str(total))
pathlib.Path('private.txt').write_text('do not publish')
""")
    run(b, "publish", rid, "result.txt")
    assert not json.loads(run(a, "sync", task))["files"]
    run(b, script="""
import board, pathlib
with board.board() as state:
    t, = state['tasks'].values()
pathlib.Path('result.txt').write_text('changed after publication')
board.report(t['id'],t['lease'],'Cart total calculated','pass')
""")
    result = json.loads(run(a, "sync", task))
    assert result["status"] == "done" and result == json.loads(run(a, "sync", task))
    row, = result["files"]
    assert row["name"] == "result.txt" and row["sha256"] == hashlib.sha256(b"3625").hexdigest()
    assert run(a, script=f"""
from pathlib import Path
p, = (Path('/data/transfers')/'{task}'/'results').iterdir()
print(p.read_text())
""") == "3625"
    print("Approved twice, discarded one HTTP reply, recovered one incoming task.")
    print("Published 3625 cents. Repeated sync SHA-256", row["sha256"])


def main():
    if not __debug__:
        raise SystemExit("Run without -O to enable test assertions")
    name = "velvet-test-" + secrets.token_hex(8)
    a, b = name + "-a", name + "-b"
    key = secrets.token_urlsafe(32)
    with ExitStack() as cleanup:
        docker("build", "--quiet", "-t", name, ".")
        cleanup.callback(docker, "image", "rm", name)
        docker("network", "create", "--internal", name)
        cleanup.callback(docker, "network", "rm", name)
        assert docker("network", "inspect", "-f", "{{.Internal}}", name) == "true"
        for container, args, env in [
            (b, ["--network-alias", "receiver", "--entrypoint", "python", name, "-c", SERVER],
             {"VELVET_PEER":key}),
            (a, [name], {"TARGET_KEY":key})]:
            docker("run", "-d", "--network", name, "--name", container, "--log-driver", "none",
                   "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-e", "PYTHONPATH=/app",
                   "-e", next(iter(env)), *args, env={**os.environ, **env})
            cleanup.callback(docker, "rm", "-f", "-v", container)
            assert not docker("port", container)
        volumes = [docker("inspect", "-f", "{{(index .Mounts 0).Name}}", c) for c in (a,b)]
        assert all(volumes) and volumes[0] != volumes[1]
        exercise(a,b)
    assert not set(volumes).intersection(docker("volume", "ls", "-q").splitlines())
    assert not docker("image", "ls", "-q", name)
    assert name not in docker("network", "ls", "--format", "{{.Name}}").splitlines()
    assert not docker("ps", "-a", "--filter", "name="+name, "-q")
    print("Removed test containers, volumes, image and internal network.")


if __name__ == "__main__":
    main()
