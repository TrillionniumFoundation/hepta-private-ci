"""Inventory an immutable Git tree and a separately captured remote-head list.

Every blob is read, hashed and screened; this is explicitly not a claim that
every line or every historical branch has undergone semantic review.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess


TERMS = {
    "hepta": rb"hepta", "hcsn": rb"hcsn", "hia": rb"\bhia\b",
    "free_boundary": rb"free[_ -]?boundar", "rollover": rb"rollover",
    "call_put": rb"call.{0,40}put|put.{0,40}call",
    "colab": rb"colab", "kaggle": rb"kaggle",
    "weight_edit": rb"weight[_ -]?edit", "first_passage": rb"first[_ -]?passage",
    "multimodal": rb"multi[_ -]?modal", "spiking": rb"spiking",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--heads", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if (args.output_dir / "inventory.json").exists():
        raise FileExistsError("retain the prior audit snapshot")
    base = subprocess.check_output(["git", "rev-parse", args.base], text=True).strip()
    raw_tree = subprocess.check_output(["git", "ls-tree", "-rz", base])
    matchers = {name: re.compile(pattern, re.I) for name, pattern in TERMS.items()}
    pipe = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)
    rows, cache, hits, types = [], {}, Counter(), Counter()
    for entry in raw_tree.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, object_id = metadata.decode().split()
        path = raw_path.decode("utf-8")
        types[kind] += 1
        if kind != "blob":
            rows.append([path, mode, kind, object_id, "", "", "", ""])
            continue
        if object_id not in cache:
            pipe.stdin.write((object_id + "\n").encode())
            pipe.stdin.flush()
            header = pipe.stdout.readline().decode().split()
            if len(header) != 3 or header[0] != object_id or header[1] != "blob":
                raise ValueError("unexpected cat-file response")
            data = pipe.stdout.read(int(header[2]))
            if len(data) != int(header[2]) or pipe.stdout.read(1) != b"\n":
                raise ValueError("truncated Git object")
            try:
                data.decode("utf-8")
                text = b"\0" not in data
            except UnicodeDecodeError:
                text = False
            labels = [name for name, pattern in matchers.items() if text and pattern.search(data)]
            cache[object_id] = len(data), hashlib.sha256(data).hexdigest(), text, labels
        size, sha, text, labels = cache[object_id]
        hits.update(labels)
        rows.append([path, mode, kind, object_id, size, sha, int(text), ";".join(labels)])
    pipe.stdin.close()
    if pipe.wait() != 0:
        raise RuntimeError("cat-file failed")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["path", "mode", "kind", "git_object", "bytes", "sha256", "utf8_text", "screen_labels"])
    writer.writerows(rows)
    manifest_bytes = stream.getvalue().encode()
    manifest = args.output_dir / "main_tree_manifest.csv.gz"
    manifest.write_bytes(gzip.compress(manifest_bytes, mtime=0))
    heads_raw = args.heads.read_bytes()
    head_rows = [line.split("\t", 1) for line in heads_raw.decode().splitlines() if line]
    related = [(sha, ref) for sha, ref in head_rows if "hcsn" in ref.lower()]
    (args.output_dir / "hcsn_branch_heads.tsv").write_text(
        "sha\tref\n" + "".join(sha + "\t" + ref + "\n" for sha, ref in related))
    summary = {
        "schema": "hepta-hcsn-repository-screen-v1",
        "base_commit": base, "completed_utc": datetime.now(timezone.utc).isoformat(),
        "tracked_entries": len(rows), "object_kinds": dict(types),
        "distinct_blobs_read": len(cache),
        "distinct_blob_bytes_read": sum(item[0] for item in cache.values()),
        "utf8_text_paths": sum(row[6] == 1 for row in rows),
        "matched_paths_by_term": dict(sorted(hits.items())),
        "remote_heads_captured": len(head_rows), "hcsn_named_heads": len(related),
        "hia_named_heads_count_only": sum("hia" in ref.lower() for _, ref in head_rows),
        "remote_heads_source_sha256": hashlib.sha256(heads_raw).hexdigest(),
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "manifest_uncompressed_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "scope": "All blobs of one main tree read and screened; remote names inventoried. Semantic audit is limited to explicitly reviewed model, learning, runtime and integration paths.",
        "excluded_claims": ["all remote branch contents audited", "every source line semantically verified",
                            "every archived experiment reproduced", "new HIA branch contents modified"],
    }
    (args.output_dir / "inventory.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
