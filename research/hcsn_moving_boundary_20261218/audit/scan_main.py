"""Content-identity and topic inventory; emits no repository file contents."""

import argparse
import gzip
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import re
import subprocess


PATTERNS = {
    "hcsn": rb"\bhcsn\b",
    "hepta_neuron": rb"hepta[-_ ]neuron|neuronruntime|neuron_runtime",
    "rollover": rb"rollover",
    "he_xiong": rb"he.{0,6}xiong|wei[ -]xiong",
    "free_boundary": rb"free[-_ ]boundar|default[-_ ]boundar",
    "smooth_pasting": rb"smooth[-_ ]past|smooth[-_ ]fit",
    "continuous_spiking": rb"continuous[-_ ]spik|boundary[-_ ]flow",
    "first_passage": rb"first[-_ ]passage|first[-_ ]hit|first[-_ ]event",
    "ndu": rb"\bndu\b|neural[-_ ]differential[-_ ]utility",
    "weight_edit": rb"weight[-_ ]edit|weight[-_ ]space[-_ ]programming",
    "hia": rb"\bhia\b|hepta[-_ ]instruction",
    "moving_boundary": rb"moving[-_ ]boundar|piecewise[-_ ]linear[-_ ]boundar",
    "colab_kaggle": rb"\bcolab\b|\bkaggle\b",
    "multimodal": rb"multimodal|multi[-_ ]modal",
}
COMPILED = {k: re.compile(v, re.I) for k, v in PATTERNS.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument(
        "--inventory",
        type=Path,
        default=Path(__file__).with_name("main_inventory.json.gz"),
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output path")
    root = args.checkout
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    tree = subprocess.check_output(
        ["git", "rev-parse", "HEAD^{tree}"], cwd=root, text=True
    ).strip()
    raw_inventory = args.inventory.read_bytes()
    if args.inventory.suffix == ".gz":
        raw_inventory = gzip.decompress(raw_inventory)
    inventory = json.loads(raw_inventory)
    if commit != inventory["commit"]:
        raise RuntimeError("HEAD changed from inventory; refusing mixed snapshot")
    entries = []
    totals = Counter()
    topic_files = Counter({k: 0 for k in PATTERNS})
    topic_hits = Counter({k: 0 for k in PATTERNS})
    text_topic_files = Counter({k: 0 for k in PATTERNS})
    text_topic_hits = Counter({k: 0 for k in PATTERNS})
    top_bytes = Counter()
    errors = []
    for item in inventory["entries"]:
        p = root / item["path"]
        record = dict(item)
        try:
            if item["type"] != "blob":
                record["status"] = "non_blob"
                totals["non_blob"] += 1
                entries.append(record)
                continue
            data = (
                os.fsencode(os.readlink(p))
                if item["mode"] == "120000"
                else p.read_bytes()
            )
            blob_hash = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            record.update(
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                read_blob_sha1=blob_hash,
                blob_matches_tree=blob_hash == item["sha"],
            )
            if blob_hash != item["sha"]:
                errors.append({"path": item["path"], "kind": "blob_identity_mismatch"})
                totals["blob_identity_mismatch"] += 1
            totals["bytes_read"] += len(data)
            totals["files_read"] += 1
            top_bytes[item["path"].split("/")[0]] += len(data)
            record["contains_nul"] = b"\0" in data
            try:
                data.decode("utf-8")
                record["valid_utf8"] = True
            except UnicodeDecodeError:
                record["valid_utf8"] = False
            textlike = record["valid_utf8"] and not record["contains_nul"]
            record["textlike"] = textlike
            totals["textlike_files" if textlike else "binary_or_non_utf8_files"] += 1
            if textlike:
                record["line_count"] = data.count(b"\n") + (
                    bool(data) and not data.endswith(b"\n")
                )
                totals["textlike_lines"] += record["line_count"]
            hits = {k: len(pattern.findall(data)) for k, pattern in COMPILED.items()}
            record["theme_hits"] = {k: v for k, v in hits.items() if v}
            topic_files.update(record["theme_hits"].keys())
            topic_hits.update(record["theme_hits"])
            if textlike:
                text_topic_files.update(record["theme_hits"].keys())
                text_topic_hits.update(record["theme_hits"])
            record["status"] = "read"
        except Exception as error:
            record.update(status="read_error", error_type=type(error).__name__)
            errors.append({"path": item["path"], "kind": type(error).__name__})
            totals["read_error"] += 1
        entries.append(record)
    manifest = {
        "schema": "hepta.main.audit.content-manifest.v1",
        "observed_date": "2026-12-18",
        "commit": commit,
        "tree": tree,
        "scope": "Every tracked main blob read, hashed and keyword-scanned. This is content inventory, not a line-by-line semantic, security or correctness audit of every file; no branch-wide CI claim.",
        "patterns": {k: v.decode("ascii") for k, v in PATTERNS.items()},
        "summary": dict(totals),
        "top_level_bytes": dict(top_bytes.most_common()),
        "theme_file_counts": dict(topic_files.most_common()),
        "theme_occurrence_counts": dict(topic_hits.most_common()),
        "textlike_theme_file_counts": dict(text_topic_files.most_common()),
        "textlike_theme_occurrence_counts": dict(text_topic_hits.most_common()),
        "keyword_caveat": "Raw binary keyword matches may be accidental; textlike counts exclude NUL/non-UTF8 files. Neither keyword hits nor filename test markers establish semantic coverage.",
        "errors": errors,
        "entries": entries,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {k: v for k, v in manifest.items() if k not in ("entries", "patterns")},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
