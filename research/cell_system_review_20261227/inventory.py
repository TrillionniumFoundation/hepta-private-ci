"""Inventory a frozen Git tree; search hits are not completed semantic review."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

TERMS = {
    "cell": re.compile(r"\bcell(?:s|role|definition|step|head|circuit)?\b", re.I),
    "hcsn": re.compile(r"\bHCSN\b"),
    "hia": re.compile(r"\bHIA\b|hia-asm|\.hepta\b", re.I),
    "plasticity": re.compile(r"plasticity|eligibility|neuromodulat", re.I),
    "self_improvement": re.compile(r"\bRSI\b|self.improv|self.evol|自我改进|递归改进", re.I),
}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--remote-heads", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    command = ["git", "-C", str(args.repo)]
    baseline = subprocess.check_output(command + ["rev-parse", args.baseline], text=True).strip()
    tree = subprocess.check_output(command + ["ls-tree", "-rz", baseline])
    records = []
    for entry in tree.split(b"\0"):
        if entry:
            header, path = entry.split(b"\t", 1)
            mode, kind, oid = header.decode().split()
            records.append(dict(path=path.decode(), mode=mode, kind=kind, git_blob=oid))
    reader = subprocess.Popen(command + ["cat-file", "--batch"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    totals, top_level, extensions, hits = Counter(), Counter(), Counter(), Counter()
    selected = []
    with gzip.GzipFile(filename=str(args.out / "TRACKED_FILES.jsonl.gz"), mode="wb", mtime=0) as output:
        for row in records:
            totals["tracked_entries"] += 1
            top_level[row["path"].split("/")[0]] += 1
            extensions[Path(row["path"]).suffix or "<none>"] += 1
            if row["kind"] != "blob":
                totals["non_blob_entries"] += 1
                row["scan"] = "non_blob"
            else:
                reader.stdin.write((row["git_blob"] + "\n").encode())
                reader.stdin.flush()
                header = reader.stdout.readline().decode().strip().split()
                if len(header) != 3 or header[1] != "blob":
                    raise RuntimeError(f"missing frozen blob: {row['path']}")
                size = int(header[2])
                data = reader.stdout.read(size)
                if len(data) != size or reader.stdout.read(1) != b"\n":
                    raise RuntimeError("incomplete Git blob response")
                row["bytes"] = size
                row["sha256"] = hashlib.sha256(data).hexdigest()
                totals["blob_bytes"] += size
                try:
                    if b"\0" in data or size > 4 * 1024 * 1024:
                        raise ValueError("binary or larger than text-scan cap")
                    content = data.decode("utf-8")
                except (UnicodeDecodeError, ValueError):
                    row["scan"] = "binary_or_large"
                    totals["binary_or_large"] += 1
                else:
                    row["scan"] = "utf8_text"
                    totals["text_files_scanned"] += 1
                    totals["text_bytes_scanned"] += size
                    row["term_hits"] = {key: len(pattern.findall(content))
                                        for key, pattern in TERMS.items() if pattern.search(content)}
                    hits.update(row["term_hits"])
                    if row["term_hits"]:
                        selected.append({key: row[key] for key in ("path", "git_blob", "bytes", "term_hits")})
            output.write(encode(row))
    reader.stdin.close()
    if reader.wait() != 0:
        raise RuntimeError("Git blob reader did not finish successfully")
    remote = args.remote_heads.read_bytes()
    with gzip.GzipFile(filename=str(args.out / "REMOTE_HEADS.tsv.gz"), mode="wb", mtime=0) as output:
        output.write(remote)
    with gzip.GzipFile(filename=str(args.out / "RELEVANT_TEXT.jsonl.gz"), mode="wb", mtime=0) as output:
        for row in selected:
            output.write(encode(row))
    summary = dict(schema="hepta.cell-system.inventory.v1", baseline=baseline,
                   totals=dict(totals), top_level=dict(top_level), extensions=dict(extensions),
                   term_occurrences=dict(hits), matching_text_files=len(selected),
                   remote_heads=len(remote.splitlines()), remote_heads_sha256=hashlib.sha256(remote).hexdigest(),
                   scope="Complete frozen tree inventory and bounded UTF-8 term scan; semantic review is separately recorded. Branch contents are not all reviewed.")
    (args.out / "SUMMARY.json").write_bytes(encode(summary))
    print(json.dumps({key: summary[key] for key in ("baseline", "totals", "matching_text_files", "remote_heads")}))


if __name__ == "__main__":
    main()
