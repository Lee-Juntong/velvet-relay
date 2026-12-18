"""Explicit, flat, bounded attachments for authenticated peer messages."""
import base64
import hashlib
import os
import re
import stat
import tempfile
import unicodedata
from pathlib import Path

import board as db
from teams import require

LIMIT = 512 * 1024


def safe_name(name):
    require(isinstance(name, str) and 0 < len(name.encode()) <= 160
            and re.fullmatch(r"[\w-][\w .()-]*", name) and not name.endswith((" ", "."))
            and not re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[0-9¹²³]", name.split(".")[0].strip(), re.I),
            "Unsafe file name")
    return name


def read(path, remaining):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= remaining,
            "Expected a small regular file without links")
    with path.open("rb") as stream:
        require(os.path.samestat(before, os.fstat(stream.fileno())), "File replaced")
        data = stream.read(remaining+1)
    require(len(data) == before.st_size, "File changed")
    return data


def batch(rows, incoming=False):
    require(isinstance(rows, list) and len(rows) <= 8, "Select at most eight files")
    seen, remaining = set(), LIMIT
    for row in rows:
        require(isinstance(row, dict), "Bad file metadata")
        name = safe_name(row.get("name"))
        key = unicodedata.normalize("NFKC", name).casefold()
        require(key not in seen, "Duplicate file name")
        seen.add(key)
        if incoming:
            encoded = row.get("data")
            require(isinstance(encoded, str) and len(encoded) <= 4*((remaining+2)//3), "Bad attachment")
            data = base64.b64decode(encoded, validate=True)
        else:
            path = Path(row["path"])
            require(path.name == name and path.resolve(strict=True) == path.absolute(), "File redirects")
            data = read(path, remaining)
        remaining -= len(data)
        item = dict(name=name, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        require(remaining >= 0 and (not incoming and "sha256" not in row or
                all(row.get(k) == v for k, v in item.items())), "Attachment changed or hash mismatch")
        yield item, data


def select(files):
    require(isinstance(files, list) and 1 <= len(files) <= 8, "Select one to eight files")
    rows = []
    for value in files:
        require(isinstance(value, str) and value, "Expected a relative file path")
        path = Path(value)
        require(not path.anchor and path.parts and all(safe_name(p) for p in path.parts)
                and not path.resolve().is_relative_to(db.home().resolve())
                and not re.search(r"(?i)\.(pem|key|pfx|p12|jks|keystore)$|^(id_rsa|id_ed25519|credentials\.json)$",
                                  path.name), "Choose project files outside private state")
        rows.append(dict(name=path.name, path=str(path)))
    return [dict(item, path=row["path"]) for (item, _), row in zip(batch(rows), rows)]


def encode(rows):
    return [dict(item, data=base64.b64encode(data).decode()) for item, data in batch(rows)]


def store(task, kind, files):
    """Validate the entire batch before exposing any file. Existing batches are immutable."""
    pairs = list(batch(files, incoming=True))
    if not pairs:
        return []
    require(re.fullmatch("[0-9a-f]{12}", task) and kind in ("inbox", "published", "results"), "Bad destination")
    root = db.home().resolve()
    for part in ("transfers", task):
        root /= part
        root.mkdir(mode=0o700, exist_ok=True)
        require(root.resolve() == root, "Transfer folder redirects")
    dest = root/kind
    rows = [dict(item, path=str(dest/item["name"])) for item, _ in pairs]
    require(dest.resolve() == dest, "Transfer folder redirects")
    if dest.exists():
        require({p.name for p in dest.iterdir()} == {item["name"] for item in rows}, "Existing file conflict")
        list(batch(rows))
    else:
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            for item, data in pairs:
                with (Path(tmp)/item["name"]).open("xb") as stream:
                    stream.write(data)
            Path(tmp).rename(dest)
    return rows
