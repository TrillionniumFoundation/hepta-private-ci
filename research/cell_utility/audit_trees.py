"""Read each pinned tree recursively and verify scoped source bytes against Git."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

REVISIONS = {"hepta-private-ci": "c85ff8b89a7111f5deb37e0c42434ab78dac2026",
             "Trillionnium-Chain": "aef72b06aa01861ec02d393fe71568f18d07f2eb"}
SUFFIXES = ".rs .py .toml .yaml .yml .hepta .hia .md .sh .ts .tsx .c .h .cpp .lean".split()
SYMBOLS = ("ExternalSessionObservationOwner", "H7TrajectoryEventKind", "HeadLearningContractV1",
           "CellCircuitRoutePolicyV1", "CellHeadV1", "HeadStatisticsV1",
           "compile_affine_weight_edit_v1", "FinalUse", "PoUW", "useful_cell",
           "useful_learning_gate", "HRV1")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def inspect(repo, commit):
    listing = git(repo, "ls-tree", "-rz", "--full-tree", commit)
    paths, verified, markers, counts, top = [], [], Counter(), Counter(), Counter()
    total = 0
    for line in listing.split(b"\0")[:-1]:
        meta, raw = line.split(b"\t", 1)
        mode, kind, oid = meta.split()
        rel = Path(raw.decode())
        paths.append(raw)
        top[rel.parts[0] if len(rel.parts) > 1 else "."] += 1
        if kind != b"blob" or mode not in (b"100644", b"100755") or rel.suffix not in SUFFIXES:
            continue
        src = repo / rel
        data = src.read_bytes() if src.is_file() and not src.is_symlink() else None
        if data is None or hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().encode() != oid:
            data = git(repo, "cat-file", "blob", oid.decode())
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().encode() != oid:
            raise ValueError("source identity mismatch")
        for term in SYMBOLS:
            if term.encode() in data:
                markers[term] += 1
        counts[rel.suffix] += 1
        total += len(data)
        verified.append(line)
    return dict(commit=commit, tree=git(repo, "rev-parse", commit+"^{tree}").decode().strip(),
                paths=len(paths), listing_sha256=hashlib.sha256(listing).hexdigest(),
                scope_sha256=hashlib.sha256(b"\0".join(verified)).hexdigest(), top_level=dict(top),
                regular_files_verified=len(verified), bytes_scanned=total,
                files_by_suffix=dict(counts), files_containing={k: markers[k] for k in SYMBOLS})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout_parent", type=Path)
    base = parser.parse_args().checkout_parent
    result = {name: inspect(base / name, commit) for name, commit in REVISIONS.items()}
    print(json.dumps(result, sort_keys=True, indent=2))
