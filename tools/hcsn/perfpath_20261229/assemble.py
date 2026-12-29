"""Calculate the exact Rust trees and build an offline reconstruction payload."""
import base64
from collections import defaultdict
from pathlib import Path
from hashlib import sha1, sha256
import json
import lzma
import sys

HERE = Path(__file__).resolve().parent
BASE = "0cf15ef38da5904b6c2c99cb7488fc75324a4201"
TARGET = "ab87d5f02570dba8c1ce3901ff7e3648a93699dc"


def check(x):
    if not x:
        raise ValueError("input mismatch")


def git(kind, data):
    return sha1(f"{kind} {len(data)}\0".encode() + data).hexdigest()


def tree(rows):
    parents = defaultdict(dict)
    for path, (mode, oid) in rows.items():
        folder, _, name = path.rpartition("/")
        while True:
            parents[folder][name] = (mode, oid)
            if not folder:
                break
            folder, _, name = folder.rpartition("/")
            mode, oid = "40000", None
    hashes = {}
    for folder in sorted(parents, key=lambda key:len(key), reverse=True):
        data = bytearray()
        for name, (mode, oid) in sorted(parents[folder].items(),
                key=lambda x:x[0] + ("/" if x[1][0] == "40000" else "")):
            if oid is None:
                oid = hashes[folder + "/" + name if folder else name]
            data.extend(f"{mode} {name}\0".encode() + bytes.fromhex(oid))
        hashes[folder] = git("tree", data)
    return hashes[""]


def inventory(table):
    result = {}
    for line in table.read_text().splitlines():
        path, mode, oid, _ = line.split("\t")
        if mode != "040000":
            result[path] = (mode, oid)
    return result


def encode(body):
    return base64.b64encode(body).decode()


def adapt_driver(s):
    replacements = [
        ('PINS["commit"] + ":" + HELPER',
         'PINS["base_tree"] + ":" + HELPER.removeprefix("codex-rs/")'),
        ('git("status", "--porcelain", "--", "codex-rs")',
         'git("diff", "--name-only", "--", "codex-rs")'),
        ('git("rev-parse", "HEAD:codex-rs")',
         'git("write-tree", "--prefix=codex-rs/")'),
        ('git("diff", "--name-only", PINS["commit"], "HEAD", "--", "codex-rs").splitlines()',
         'git("diff", "--name-only", PINS["base_tree"], revision).splitlines()'),
        ('== sorted([HELPER, changed])',
         '== sorted(v.removeprefix("codex-rs/") for v in [HELPER, changed])'),
    ]
    for k,v in replacements:
        check(s.count(k) == 1)
        s = s.replace(k,v)
    compile(s, "prepare130.py", "exec")
    return s.encode()


def assemble(tmp, staged, out):
    old, new = [inventory(tmp / n) for n in ("old.tsv","tree.tsv")]
    check(tree(old) == BASE and tree(new) == TARGET and old.keys() <= new.keys())
    changed = sorted([path, mode, oid] for path,(mode, oid) in new.items()
                     if old.get(path) != (mode,oid))
    check(len(changed) == 282)
    files = {o for _,o in new.values()}
    blobs = {}
    for p in sorted((tmp/"blob").iterdir()):
        b = p.read_bytes()
        check(git("blob", b) == p.name and p.name in files)
        blobs[p.name] = encode(b)
    check(all(oid in blobs for _,_,oid in changed))
    patch = {}
    for p in sorted((staged/"codex-rs").rglob("*.rs")):
        k = p.relative_to(staged/"codex-rs").as_posix()
        b = p.read_bytes()
        check(k in new and new[k][0] == "100644")
        new[k] = ("100644", git("blob", b))
        patch[k] = encode(b)
    trial = tree(new)
    extra = {}
    for k, oid in {
        "justfile":"a215a76cf407ace9715bca39c20497014e7dd4dc",
        ".cargo/config.toml":"997a73ad9294548674ff7c9dd8f2b0fb8e38c00f",
        "scripts/run-nextest.py":"1ed63abe84267b320cbfb0123a70aac5507f4595",
        "scripts/just-shell.py":"bb2db6ebc4312a301ee39d2793fde16289d046d8",
    }.items():
        b = (tmp/k).read_bytes()
        check(git("blob", b) == oid)
        extra[k] = [0o700 if k.endswith(".py") else 0o600, encode(b)]
    for p in sorted((staged/"package").glob("*")):
        check(p.is_file() and p.suffix in (".py",".json",".rs"))
        b = adapt_driver(p.read_text()) if p.name == "prepare130.py" else p.read_bytes()
        extra["protocol/"+p.name] = [0o600, encode(b)]
    payload = dict(blobs=blobs, patch=patch, extra=extra, changes=changed)
    compressed = lzma.compress(json.dumps(payload, sort_keys=True, separators=(",",":")).encode())
    script = (HERE/"restore.in").read_text().replace("@@TRIAL@@", trial).replace("@@PAYLOAD@@",encode(compressed))
    compile(script, "offline", "exec")
    with out.open("xb") as dst:
        dst.write(script.encode())
    return dict(base=BASE, public=TARGET, trial=trial, artifact=sha256(script.encode()).hexdigest(),
                bytes=len(script.encode()), delta=len(changed), attached=len(blobs), source_files=len(new),
                extra_files=len(extra), improved_paths=sorted(patch))


if __name__ == "__main__":
    print(json.dumps(assemble(*(Path(x) for x in sys.argv[1:])), sort_keys=True,indent=2))
