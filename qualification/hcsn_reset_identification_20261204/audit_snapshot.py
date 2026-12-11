"""Read every blob of a pinned Git tree; this is inventory, not semantic proof."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess


def command(repo, *args, input_bytes=None):
    return subprocess.run(
        ["git", "-C", str(repo), *args], input=input_bytes,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    ).stdout


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def audit(repo, commit, output):
    commit = command(repo, "rev-parse", "--verify", commit + "^{commit}").decode().strip()
    raw = command(repo, "ls-tree", "-rz", "--long", "--full-tree", commit)
    entries = []
    for item in raw.split(b"\0"):
        if not item:
            continue
        metadata, path = item.split(b"\t", 1)
        mode, kind, oid, size = metadata.split()
        if kind == b"blob":
            entries.append((path.decode(), mode.decode(), oid.decode(), int(size)))
    unique = list(dict.fromkeys(e[2] for e in entries))
    payload = command(repo, "cat-file", "--batch", input_bytes=("\n".join(unique) + "\n").encode())
    blobs, offset = {}, 0
    for expected in unique:
        stop = payload.index(b"\n", offset)
        oid, kind, length = payload[offset:stop].split()
        size = int(length)
        data = payload[stop + 1:stop + 1 + size]
        offset = stop + 2 + size
        if oid.decode() != expected or kind != b"blob" or len(data) != size:
            raise ValueError("Git batch response mismatch")
        identity = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + data).hexdigest()
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            decoded = None
        terms = [] if decoded is None else sorted(set(re.findall(
            r"(?i)\b(?:HCSN|Hepta|He.Xiong|rollover|smooth.pasting|free.boundary)\b", decoded)))
        blobs[expected] = {
            "bytes": size, "sha256": hashlib.sha256(data).hexdigest(),
            "git_identity_matches": identity == expected,
            "utf8": decoded is not None, "research_terms": terms,
        }
    if offset != len(payload):
        raise ValueError("Unused Git batch response bytes")
    rows = [dict(path=p, mode=m, git_blob=s, **blobs[s]) for p, m, s, _ in entries]
    output.mkdir(parents=True, exist_ok=True)
    chunks = []
    for start in range(0, len(rows), 3000):
        content = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows[start:start + 3000]).encode()
        compressed = gzip.compress(content, mtime=0)
        name = f"main_inventory_{start // 3000:02d}.jsonl.gz"
        (output / name).write_bytes(compressed)
        chunks.append(dict(file=name, rows=len(rows[start:start + 3000]), bytes=len(compressed),
                           sha256=hashlib.sha256(compressed).hexdigest()))
    summary = {
        "source_commit": commit, "files": len(rows), "unique_blobs": len(unique),
        "bytes": sum(r["bytes"] for r in rows),
        "git_identity_mismatches": sum(not r["git_identity_matches"] for r in rows),
        "utf8_files": sum(r["utf8"] for r in rows),
        "top_level": dict(sorted(Counter(r["path"].split("/")[0] for r in rows).items())),
        "suffixes": dict(Counter(Path(r["path"]).suffix or "<none>" for r in rows).most_common()),
        "cargo_manifests": sum(r["path"].endswith("/Cargo.toml") for r in rows),
        "research_term_files": sum(bool(r["research_terms"]) for r in rows),
        "inventory": chunks,
        "coverage": "All pinned-main blob bytes and Git identities; terms are lexical, not proof of implementation. Semantic review is explicitly scoped in REPORT.zh.md.",
    }
    dump(output / "main_inventory_summary.json", summary)
    print(json.dumps({k: summary[k] for k in ("source_commit", "files", "unique_blobs", "bytes", "git_identity_mismatches", "utf8_files", "research_term_files")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--commit", default="494689d10dde0883f9140b9ed6c42f1c97833fac")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.repo, args.commit, args.output)
