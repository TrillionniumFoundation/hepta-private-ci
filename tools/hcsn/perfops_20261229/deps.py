"""Read the reconstructed index only. List root-external literal includes."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys

TRIAL = "2dc22900727997967d89dcae010c09b70a6dfd0b"
CATALOG = "docs/modules/MODULES.json"
OBJECT = "e4a5965a06b0af917130bd929158e714684a91bc"
SHA = "be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5"
MACRO = re.compile(r'\binclude(?:_bytes|_str)?\s*!\s*\(\s*'
                   r'(?:(concat!\s*\(\s*env!\s*\(\s*"CARGO_MANIFEST_DIR"\s*\)\s*,)\s*)?'
                   r'(?:r#{0,4})?"(/?(?:\.\./)+[^"\r\n]{1,220})"')
PATH = re.compile(r'"((?:\.\./){2,}[^"\r\n]{1,220})"')


def check(ok):
    if not ok:
        raise ValueError("source")


def scan(files):
    exact, hints = set(), set()
    count = 0
    for path, text in files:
        count += 1
        crate = PurePosixPath(path).parts[0]
        for match in MACRO.finditer(text):
            base = crate if match.group(1) else posixpath.dirname(path)
            rel = posixpath.normpath(posixpath.join(base, match.group(2).lstrip("/")))
            if rel.startswith("../"):
                exact.add((path, text.count("\n", 0, match.start())+1, rel[3:]))
        for match in PATH.finditer(text):
            raw = match.group(1)
            if not re.fullmatch(r"[a-zA-Z0-9_.+/-]+", raw):
                continue
            rel = posixpath.normpath(posixpath.join(posixpath.dirname(path), raw))
            if rel.startswith("../"):
                hints.add(rel[3:])
    return dict(sources=count, outside=sorted(exact), other_literals=sorted(
        hints.difference(v[2] for v in exact)))


def files(root):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_ALLOW_PROTOCOL="file",
               GIT_CONFIG_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0")
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], env=env)
    records = git("ls-tree", "--full-tree", "-rz", TRIAL).rstrip(b"\0").split(b"\0")
    check(len(records) == 10633)
    entries = []
    for row in records:
        desc, path = row.decode().split("\t", 1)
        mode, kind, oid = desc.split()
        if path.endswith(".rs") and mode in ("100644", "100755"):
            check(kind == "blob" and ".." not in PurePosixPath(path).parts)
            entries.append((path, oid))
    with subprocess.Popen(["git", "-C", root, "cat-file", "--batch"], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as db:
        for path, oid in entries:
            db.stdin.write((oid+"\n").encode())
            db.stdin.flush()
            descriptor = db.stdout.readline().decode().split()
            check(descriptor[:2] == [oid, "blob"])
            raw = db.stdout.read(int(descriptor[2]))
            check(db.stdout.read(1) == b"\n")
            yield path, raw.decode("utf-8")
        db.stdin.close()
        check(db.wait(timeout=30) == 0)


def identity(root):
    path = root / CATALOG
    if not path.exists():
        return "absent"
    check(path.resolve() == path and path.is_file())
    b = path.read_bytes()
    check(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest() == OBJECT
          and hashlib.sha256(b).hexdigest() == SHA)
    return SHA


if __name__ == "__main__":
    tree = Path(sys.argv[1]).resolve(strict=True)
    result = scan(files(tree))
    check(("hepta-fleet/src/module_catalog.rs", 15, CATALOG) in result["outside"])
    print(json.dumps(dict(result, trial=TRIAL, catalog=identity(tree)), sort_keys=True))
