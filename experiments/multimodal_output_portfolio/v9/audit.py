"""Rebuild every blob and directory of the pinned tree, including symlink content."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib

MAIN = "98a3f57d140d50f3c5d6f75b666c196f5c54443a"
BASE = "2b1e941e1fd4570b469ace4c824a092e01ba327d"
DELTA = "codex-rs/hepta-matrixd/src/runtime/recovery_tests.rs"
ROOT = "dfe7380266d0f13952089dae1e4d29013a06a095"
SEAL = "5b723b5a541bbe2f71df30507e4885b6abed1e7de0428e6d78afd7b7992f1a03"
TERMS = {k: re.compile(v, re.I) for k, v in {
    "encoder": rb"MultimodalStem|ModalityProjector|SharedEncoderDriver",
    "recursive": rb"recursive_utility|conditional_moments|FBSDE|recursive.?NDU",
    "control": rb"modality_portfolio|feedback_generation|resource_portfolio|output_portfolio",
    "hepta": rb"hepta[-_]neuron|hepta[-_]ndu",
    "media": rb"video|image|audio|multimodal",
    "hia": rb"\bhia\b|\.hia\b",
    "preference": rb"preference_state|preference_drift|endogenous_preference",
    "bellman": rb"bellman|hamilton.jacobi",
}.items()}


def oid(tag, data):
    return hashlib.sha1(tag + b" " + str(len(data)).encode() + b"\0" + data).digest()


def rebuild(entries):
    groups = collections.defaultdict(list)
    for path, (mode, sha) in entries.items():
        folder, _, name = path.rpartition("/")
        groups[folder].append((name, mode, bytes.fromhex(sha)))
        while folder:
            folder = folder.rpartition("/")[0]
            groups.setdefault(folder, [])
    for folder in sorted(groups, key=len, reverse=True):
        rows = sorted(groups[folder], key=lambda x: (x[0] + ("/" if x[1] == "40000" else "")).encode())
        digest = oid(b"tree", b"".join((m + " " + n).encode() + b"\0" + sh for n, m, sh in rows))
        if not folder:
            return digest.hex()
        parent, _, name = folder.rpartition("/")
        groups[parent].append((name, "40000", digest))
    raise ValueError("empty tree")


def main(repo, overlay=None):
    ref = MAIN if overlay is None else BASE
    def git(*args):
        return ["git", "-C", repo, *args]
    files, counts, groups, nodes = {}, collections.Counter(), collections.defaultdict(collections.Counter), {}
    for obj in subprocess.check_output(git("ls-tree", "-rz", ref)).split(b"\0")[:-1]:
        left, name = obj.split(b"\t", 1)
        mode, kind, sha = left.decode().split()
        if kind != "blob":
            raise ValueError(kind)
        files[name.decode()] = (mode, sha)
    if overlay is not None:
        files[DELTA] = files[DELTA][0], oid(b"blob", overlay).hex()
    root = rebuild(files)
    if root != ROOT:
        raise ValueError(root)
    seal = hashlib.sha256()
    with subprocess.Popen(git("cat-file", "--batch"), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for path, (mode, sha) in sorted(files.items()):
            if overlay is not None and path == DELTA:
                data = overlay
            else:
                proc.stdin.write(sha.encode() + b"\n")
                proc.stdin.flush()
                actual, kind, size = proc.stdout.readline().split()
                data = proc.stdout.read(int(size))
                if actual.decode() != sha or kind != b"blob" or proc.stdout.read(1) != b"\n":
                    raise ValueError(path)
            if oid(b"blob", data).hex() != sha:
                raise ValueError(path)
            seal.update(f"{mode} {sha} {hashlib.sha256(data).hexdigest()} {path}\n".encode())
            group = groups[path.split("/")[0] if "/" in path else "(root)"]
            group.update(files=1, bytes=len(data), rust=int(path.endswith(".rs")))
            if b"\0" not in data:
                counts.update(k for k, r in TERMS.items() if r.search(data))
            if path.endswith("/Cargo.toml") or path == "Cargo.toml":
                manifest = tomllib.loads(data.decode())
                if "package" in manifest:
                    nodes[path] = (manifest["package"]["name"], sorted(manifest.get("dependencies", {})))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("git read failed")
    if seal.hexdigest() != SEAL:
        raise ValueError("SHA256 manifest mismatch")
    return dict(main=MAIN, tree=root, source=ref, replacement=DELTA if overlay is not None else None,
                manifest=seal.hexdigest(), files=len(files), distinct=len({s for _, s in files.values()}),
                bytes=sum(g["bytes"] for g in groups.values()), rust=sum(g["rust"] for g in groups.values()),
                matches=counts, groups=dict(groups), packages=len(nodes),
                hepta_crates=sum(bool(re.fullmatch("codex-rs/hepta-[^/]+/Cargo.toml", p)) for p in nodes),
                depends_on_ndu=[p for p, (_, deps) in nodes.items() if "codex-hepta-ndu" in deps],
                depends_on_neuron=[p for p, (_, deps) in nodes.items() if "codex-hepta-neuron" in deps])


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.stdin.buffer.read() if "--delta" in sys.argv else None),
                     sort_keys=True, indent=2))
