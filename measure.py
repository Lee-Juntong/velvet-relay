"""Compare tracked runtime and build source with the pinned AutoByteus sample."""
import argparse
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath

REVISION = "3e6de7ad84caf587fcf29b34719fb438c3a8fcc7"
SAMPLE = (4489, 462163)
ROOT = Path(__file__).resolve().parent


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


def included(name):
    """Default new source types to included. Keep runtime templates and manifests."""
    path = PurePosixPath(name)
    if name in {".gitignore", "measure.py", "live_check.py", "check_parallel.py"}:
        return False
    if path.parts[0] in {"docs", ".github"} or set(path.parts[:-1]) & {"test", "tests", "__tests__"}:
        return False
    if path.parts[0] == "examples" and path.suffix == ".json":
        return False
    if path.name.startswith("test_") or path.stem.endswith(("_test", ".test", ".spec")):
        return False
    if name == "velvet.md":
        return True
    return path.suffix.lower() not in {
        ".md", ".mdx", ".rst", ".txt", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".pdf",
    }


def counts(root=ROOT):
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    for raw in paths.split(b"\0"):
        if raw and included(name := os.fsdecode(raw)):
            data = (root / name).read_bytes()
            if b"\0" not in data:
                yield name, len(data.splitlines())


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", help="Verify the sample against a local upstream checkout")
    parser.add_argument("--list", action="store_true", help="Print each counted file")
    options = parser.parse_args(args)
    if options.repo:
        rev = subprocess.check_output(["git", "-C", options.repo, "rev-parse", "HEAD"]).decode().strip()
        if rev != REVISION or baseline(options.repo) != SAMPLE:
            parser.error("Upstream revision or available blobs differ from the pinned sample")
    files, base = SAMPLE
    rows = list(counts())
    if options.list:
        for name, lines in rows:
            print(f"{lines:5}  {name}")
    local = sum(lines for _, lines in rows)
    print(f"{files} upstream blobs, {base} lines. Runtime and build source in {len(rows)} files "
          f"totals {local} physical lines ({100*local/base:.3f}%). Limit {base//100}.")
    return int(not local or local * 100 > base)


if __name__ == "__main__":
    sys.exit(main())
