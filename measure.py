"""Count physical lines from locally available upstream Git blobs without lazy downloads."""
import subprocess
import sys
from pathlib import Path


def baseline(repo):
    git = ["git", "-C", repo]
    paths = subprocess.check_output(git + ["ls-tree", "-r", "HEAD"]).decode().splitlines()
    blobs = set()
    for entry in paths:
        meta, name = entry.split("\t", 1)
        path = Path(name)
        if not name.startswith(("autobyteus-server-ts/src/", "autobyteus-ts/src/", "autobyteus-web/")):
            continue
        if path.suffix not in (".ts", ".vue") or path.name.endswith((".spec.ts", ".test.ts", ".d.ts")):
            continue
        if set(path.parts) & {"tests", "test", "__tests__", "generated", "node_modules", "dist", "public", "vendor"}:
            continue
        blobs.add(meta.split()[-1])
    sizes = subprocess.check_output(git + ["cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objectsize)"])
    found = sorted(k for k, n in (s.split() for s in sizes.decode().splitlines()) if k in blobs and int(n) < 25000)
    data = subprocess.check_output(git + ["cat-file", "--batch"], input="".join(k+"\n" for k in found).encode())
    total = i = 0
    for _ in found:
        j = data.index(b"\n", i)
        end = j + 1 + int(data[i:j].split()[-1])
        total += len(data[j+1:end].splitlines())
        i = end + 1
    return len(found), total


if __name__ == "__main__":
    files, base = baseline(sys.argv[1])
    tracked = subprocess.check_output(["git", "ls-files"]).decode().splitlines()
    local = sum(len(data.splitlines()) for data in (Path(p).read_bytes() for p in tracked) if b"\0" not in data)
    if not base or not local:
        sys.exit("Missing upstream blobs or tracked files")
    print(f"{files} upstream blobs, {base} lines. All tracked local files {local} lines ({100*local/base:.3f}%)")
    sys.exit(int(local * 100 > base))
