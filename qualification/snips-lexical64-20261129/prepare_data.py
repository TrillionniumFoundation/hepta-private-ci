import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMIT = "b86ac7f1577868c42158d0dec77db50956046696"
SEED = "snips-lexical64-v1-20261129"
plan = json.loads((ROOT / "SOURCE_FILES.json").read_text())

def digest(data):
    return hashlib.sha256(data).hexdigest()

def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

files = []
all_rows = []
for entry in plan:
    destination = ROOT / "raw" / entry["path"]
    raw = destination.read_bytes()
    actual_git = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual_git != entry["sha"] or len(raw) != entry["size"]:
        raise ValueError(f"raw integrity mismatch {entry['path']}: {actual_git}, {len(raw)}")
    label = Path(entry["path"]).parent.name
    split = "train" if Path(entry["path"]).name.startswith("train_") else "validation"
    source_encoding = "utf-8"
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        if actual_git != "5edfe98915eec8b920c120e6396e93c81ff39556":
            raise
        # This pinned source has one CESU-8 surrogate pair, D83C DF55 (pizza).
        # Combine well-formed pairs; isolated surrogate code units remain fatal.
        decoded = raw.decode("utf-8", "surrogatepass").encode("utf-16-le", "surrogatepass").decode("utf-16-le")
        source_encoding = "utf-8 with one pinned CESU-8 surrogate pair combined"
    parsed = json.loads(decoded)
    if list(parsed) != [label] or not isinstance(parsed[label], list):
        raise ValueError(f"unexpected top-level schema: {entry['path']}")
    entity_parts = 0
    for index, sample in enumerate(parsed[label]):
        parts = sample["data"]
        if not isinstance(parts, list) or not all(isinstance(p, dict) and isinstance(p.get("text"), str) for p in parts):
            raise ValueError(f"unexpected text schema: {entry['path']}:{index}")
        text = "".join(p["text"] for p in parts)
        norm = normalized(text)
        entity_parts += sum("entity" in p for p in parts)
        all_rows.append({
            "source_id": f"{entry['path']}#{index:06d}",
            "split": split,
            "label": label,
            "text": text,
            "normalized_text": norm,
            "text_sha256": digest(text.encode()),
            "normalized_sha256": digest(norm.encode()),
        })
    files.append({
        "path": entry["path"], "git_blob": actual_git, "bytes": len(raw),
        "sha256": digest(raw), "row_count": len(parsed[label]), "source_encoding": source_encoding,
        "entity_annotated_parts_ignored": entity_parts,
        "url": f"https://github.com/sonos/nlu-benchmark/blob/{COMMIT}/{entry['path']}",
    })

groups = {"train": defaultdict(list), "validation": defaultdict(list)}
for row in all_rows:
    groups[row["split"]][row["normalized_text"]].append(row)

def split_stats(split):
    g = groups[split]
    conflicts = {key: rows for key, rows in g.items() if len({r["label"] for r in rows}) > 1}
    return {
        "raw_rows": sum(map(len, g.values())),
        "nonempty_normalized_groups": sum(bool(key) for key in g),
        "empty_rows": len(g.get("", [])),
        "duplicate_groups": sum(len(rows) > 1 for rows in g.values()),
        "excess_duplicate_rows": sum(len(rows) - 1 for rows in g.values()),
        "conflicting_label_groups": len(conflicts),
        "conflicting_rows": sum(map(len, conflicts.values())),
        "class_raw_counts": dict(sorted(Counter(r["label"] for r in all_rows if r["split"] == split).items())),
    }

training = []
for key, rows in sorted(groups["train"].items()):
    if key and len({r["label"] for r in rows}) == 1:
        training.append(min(rows, key=lambda r: r["source_id"]))

# Holdout decisions never remove or change training examples based on validation labels.
validation = []
for key, rows in sorted(groups["validation"].items()):
    if key and key not in groups["train"] and len({r["label"] for r in rows}) == 1:
        validation.append(min(rows, key=lambda r: r["source_id"]))

dev_ids = set()
for label in sorted({r["label"] for r in training}):
    rows = [r for r in training if r["label"] == label]
    ranked = sorted(rows, key=lambda r: (digest((SEED + ":dev:" + r["normalized_text"]).encode()), r["source_id"]))
    n = math.floor(len(ranked) * 0.2)
    if n < 1 or n == len(ranked):
        raise ValueError(f"insufficient class size for frozen development split: {label}")
    dev_ids.update(r["source_id"] for r in ranked[:n])

derived = []
for row in training:
    derived.append(dict(row, role="dev" if row["source_id"] in dev_ids else "fit"))
for row in validation:
    derived.append(dict(row, role="holdout"))
derived.sort(key=lambda r: r["source_id"])
serialized = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n" for r in derived).encode()
(ROOT / "derived_rows.jsonl").write_bytes(serialized)

overlap = set(groups["train"]) & set(groups["validation"])
conflicting_cross = [key for key in overlap if len({r["label"] for r in groups["train"][key] + groups["validation"][key]}) > 1]
manifest = {
    "schema": "snips.lexical64.data-manifest.v1",
    "source_repository": "sonos/nlu-benchmark", "source_commit": COMMIT,
    "source_license": "CC0-1.0", "source_license_git_blob": "670154e3538863b2d9891fd5483160fbdfc89164",
    "task": "derived seven-class intent classification from original per-intent slot-filling corpus",
    "input_reconstruction": "concatenate data[].text with empty separator; ignore entity fields",
    "normalization": "Unicode NFKC, Python str.casefold, whitespace split/join using single ASCII space",
    "seed": SEED,
    "training_dedup": "exclude empty and within-training conflicting canonical text; retain smallest source_id per canonical text",
    "holdout_dedup": "exclude empty, within-validation conflicts, and any normalized text seen in original training; retain smallest source_id",
    "development_split": "per-class lowest floor(0.2*n) SHA256(seed + ':dev:' + normalized_text), ties by source_id",
    "files": files,
    "raw_total_bytes": sum(f["bytes"] for f in files),
    "split_integrity": {split: split_stats(split) for split in groups},
    "cross_split": {
        "normalized_overlap_groups": len(overlap),
        "validation_rows_with_training_overlap": sum(len(groups["validation"][key]) for key in overlap),
        "conflicting_label_overlap_groups": len(conflicting_cross),
        "overlap_key_sha256": sorted(digest(key.encode()) for key in overlap),
        "conflicting_overlap_key_sha256": sorted(digest(key.encode()) for key in conflicting_cross),
    },
    "derived": {
        "rows": len(derived), "jsonl_sha256": digest(serialized), "jsonl_bytes": len(serialized),
        "role_counts": dict(sorted(Counter(r["role"] for r in derived).items())),
        "role_class_counts": {role: dict(sorted(Counter(r["label"] for r in derived if r["role"] == role).items())) for role in ("fit", "dev", "holdout")},
    },
}
manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
(ROOT / "DATA_MANIFEST.json").write_bytes(manifest_bytes)
print(json.dumps({"manifest_sha256": digest(manifest_bytes), **{key: manifest[key] for key in ("raw_total_bytes", "split_integrity", "cross_split", "derived")}}, sort_keys=True))
