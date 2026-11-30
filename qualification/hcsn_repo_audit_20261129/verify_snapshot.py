"""Verify or recreate the November 29 HCSN all-reference content ledger."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

MARKER = re.compile(
    rb"hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk",
    re.I,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_evidence(path):
    with zipfile.ZipFile(path) as archive:
        spec = json.loads(archive.read("manifest.json"))
        files = {name: archive.read(name) for name in spec["archive_members"]}
    for name, data in files.items():
        if digest(data) != spec["archive_members"][name]:
            raise ValueError(f"Evidence member mismatch: {name}")
    changes = list(csv.DictReader(io.StringIO(files["ref_changes.tsv"].decode()), delimiter="\t"))
    fresh = {r["git_blob"]: r for r in csv.DictReader(io.StringIO(files["fresh_payloads.tsv"].decode()), delimiter="\t")}
    if len(changes) != spec["refs_changed"] or len(fresh) != spec["fresh_file_rows"]:
        raise ValueError("Evidence cardinality mismatch")
    return spec, changes, fresh, json.loads(files["anchors.json"])


def git_command(repo, *args):
    return ["git", "--no-optional-locks", "-C", str(repo), *args]


def recover_refs(repo, previous, spec, changes):
    if previous is None:
        prefix = f"{spec['previous_ref_commit']}:{spec['previous_ref_dir']}"
        compressed = b"".join(
            subprocess.check_output(git_command(repo, "show", f"{prefix}/{part}"))
            for part in spec["previous_ref_parts"]
        )
        previous_bytes = gzip.decompress(compressed)
    else:
        previous_bytes = previous.read_bytes()
        if previous_bytes.startswith(b"\x1f\x8b"):
            previous_bytes = gzip.decompress(previous_bytes)
    if digest(previous_bytes) != spec["previous_ref_sha256"]:
        raise ValueError("The prior advertisement is not the pinned version")
    refs = {}
    for row in previous_bytes.decode().splitlines():
        oid, ref = row.split("\t")
        refs[ref] = oid
    for row in changes:
        ref, old, new = row["ref"], row["old"], row["new"]
        if refs.get(ref, "-") != old:
            raise ValueError(f"Delta precondition failed at {ref}")
        if new == "-":
            del refs[ref]
        else:
            refs[ref] = new
    current = "".join(f"{oid}\t{ref}\n" for ref, oid in sorted(refs.items())).encode()
    if digest(current) != spec["current_ref_sha256"]:
        raise ValueError("Reconstructed current advertisement differs")
    return refs, current


class ObjectReader:
    def __init__(self, repo):
        self.process = subprocess.Popen(
            git_command(repo, "cat-file", "--batch"), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )

    def read(self, oid, kind):
        self.process.stdin.write(oid.encode() + b"\n")
        self.process.stdin.flush()
        header = self.process.stdout.readline().split()
        if len(header) != 3 or header[:2] != [oid.encode(), kind]:
            raise ValueError(f"Required {kind.decode()} {oid} unavailable in the object database")
        size = int(header[2])
        sha1 = hashlib.sha1(kind + b" " + header[2] + b"\0")
        sha256 = hashlib.sha256()
        keep = bytearray()
        nul, hit, tail = False, False, b""
        remaining = size
        while remaining:
            data = self.process.stdout.read(min(1 << 20, remaining))
            if not data:
                raise EOFError(oid)
            sha1.update(data)
            sha256.update(data)
            if kind == b"blob":
                nul |= b"\0" in data
                if not nul and not hit:
                    hit = bool(MARKER.search(tail + data))
                    tail = data[-256:]
            else:
                keep.extend(data)
            remaining -= len(data)
        if self.process.stdout.read(1) != b"\n" or sha1.hexdigest() != oid:
            raise ValueError(f"Git object identity mismatch at {oid}")
        return bytes(keep), (size, sha256.hexdigest(), int(not nul), int(not nul and hit))

    def close(self):
        self.process.stdin.close()
        self.process.stdout.close()
        if self.process.wait() != 0:
            raise RuntimeError("Git object reader did not exit cleanly")


def walk(reader, refs):
    targets = {oid for ref, oid in refs.items() if ref + "^{}" not in refs}
    roots = set()
    for oid in sorted(targets):
        data, _ = reader.read(oid, b"commit")
        key, tree = data.splitlines()[0].split()
        if key != b"tree":
            raise ValueError(f"No root tree for {oid}")
        roots.add(tree.decode())
    pending, trees, blobs, links = set(roots), set(), set(), set()
    while pending:
        oid = pending.pop()
        if oid in trees:
            continue
        trees.add(oid)
        raw, _ = reader.read(oid, b"tree")
        pos = 0
        while pos < len(raw):
            space = raw.index(b" ", pos)
            end = raw.index(b"\0", space + 1)
            mode = raw[pos:space]
            child = raw[end + 1:end + 21].hex()
            pos = end + 21
            if mode == b"40000":
                if child not in trees:
                    pending.add(child)
            elif mode == b"160000":
                links.add(child)
            else:
                blobs.add(child)
    return blobs, (len(roots), len(trees), len(links))


def verify_bound_paths(repo, fresh, anchors):
    pairs = [(r["commit_with_file"], r["path"], oid) for oid, r in fresh.items()]
    pairs.extend((r["ref"], r["path"], r["oid"]) for r in anchors)
    queries = "".join(f"{ref}:{path}\n" for ref, path, _ in pairs)
    result = subprocess.run(
        git_command(repo, "cat-file", "--batch-check=%(objectname) %(objecttype)"),
        input=queries, capture_output=True, text=True, check=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    actual = result.stdout.splitlines()
    if len(actual) != len(pairs):
        raise ValueError("Incomplete source-path resolution")
    for (ref, path, oid), line in zip(pairs, actual):
        if line != f"{oid} blob":
            raise ValueError(f"Source-path identity mismatch at {ref}:{path}")


def export_ledger(repo, refs, expected, out):
    reader = ObjectReader(repo)
    try:
        blobs, shape = walk(reader, refs)
        expected_shape = tuple(expected[k] for k in ("distinct_tip_root_trees", "all_trees_verified", "gitlinks"))
        if shape != expected_shape:
            raise ValueError(f"Unexpected topology {shape}")
        with out.open("xb") as target, gzip.GzipFile(fileobj=target, mode="wb", filename="", mtime=0) as writer:
            for oid in sorted(blobs):
                _, (size, sha, text, marker) = reader.read(oid, b"blob")
                writer.write(f"{oid}\t{size}\t{sha}\t{text}\t{marker}\n".encode())
    finally:
        reader.close()


def verify_ledger(path, expected, fresh, anchors):
    sha = hashlib.sha256()
    oid_sha = hashlib.sha256()
    row_count, nbytes, nul_free, matched = 0, 0, 0, 0
    checks = {oid: (int(r["bytes"]), r["sha256"]) for oid, r in fresh.items()}
    checks.update({r["oid"]: (r["bytes"], r["sha256"]) for r in anchors})
    last = ""
    with gzip.open(path, "rb") as data:
        for raw in data:
            sha.update(raw)
            oid, size, payload, text, marker = raw.decode().rstrip("\n").split("\t")
            if oid <= last:
                raise ValueError(f"Duplicate or unsorted object {oid}")
            last = oid
            oid_sha.update(oid.encode() + b"\n")
            size = int(size)
            if oid in checks and checks.pop(oid) != (size, payload):
                raise ValueError(f"Payload receipt mismatch for {oid}")
            row_count += 1
            nbytes += size
            nul_free += int(text)
            matched += int(marker)
    measured = {
        "current_unique_blobs": row_count, "current_unique_blob_bytes": nbytes,
        "current_oid_set_sha256": oid_sha.hexdigest(), "current_blob_identity_table_sha256": sha.hexdigest(),
        "nul_free_blobs": nul_free, "hcsn_marker_hits_in_nul_free_blobs": matched,
    }
    if checks or any(expected[k] != value for k, value in measured.items()):
        raise ValueError(f"Ledger failed verification, outstanding source anchors {len(checks)}")
    return measured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Existing bare or non-bare Git checkout with frozen objects")
    parser.add_argument("--evidence", type=Path, default=Path(__file__).with_name("snapshot_evidence.zip"))
    parser.add_argument("--baseline-advertisement", type=Path, help="Alternative pinned previous TSV, plain or gzip")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write-ledger", type=Path, help="Rebuild all contents into a new .tsv.gz")
    action.add_argument("--check-ledger", type=Path, help="Check an already materialized .tsv.gz against the receipt")
    args = parser.parse_args()
    if not args.repo and (args.write_ledger or not args.baseline_advertisement):
        parser.error("Supply --repo to rebuild, or --baseline-advertisement with --check-ledger")
    spec, changes, fresh, anchors = load_evidence(args.evidence)
    refs, current = recover_refs(args.repo, args.baseline_advertisement, spec, changes)
    output = args.write_ledger or args.check_ledger
    if args.repo:
        verify_bound_paths(args.repo, fresh, anchors)
    if args.write_ledger:
        with tempfile.TemporaryDirectory(dir=output.parent) as stage:
            candidate = Path(stage) / "ledger.tsv.gz"
            export_ledger(args.repo, refs, spec["expected"], candidate)
            result = verify_ledger(candidate, spec["expected"], fresh, anchors)
            os.link(candidate, output)
    else:
        result = verify_ledger(output, spec["expected"], fresh, anchors)
    print(json.dumps({**result, "advertisement_sha256": digest(current),
                      "verified_fresh_file_rows": len(fresh), "verified_source_anchors": len(anchors)}, indent=2))


if __name__ == "__main__":
    main()
