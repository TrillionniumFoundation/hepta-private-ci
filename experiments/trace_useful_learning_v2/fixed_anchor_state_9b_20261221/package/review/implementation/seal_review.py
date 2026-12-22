#!/usr/bin/env python3
"""Package existing static-review bytes only; no Rust or scientific execution."""
import hashlib
import json
from pathlib import Path
import re
import tarfile

root = Path(__file__).resolve().parent


def info(path):
    raw = path.read_bytes()
    return {"size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def create(path, obj):
    with path.open("x", encoding="utf-8") as out:
        json.dump(obj, out, ensure_ascii=False, indent=2)
        out.write("\n")


source = json.loads((root / "SOURCE_READ_MANIFEST.json").read_text())
for entry in source["entries"]:
    if info(root / entry["local_path"]) != {k: entry[k] for k in ("size", "sha256")}:
        raise RuntimeError("source copy mismatch: " + entry["local_path"])
links = []
for doc in [root / "README.md", *sorted((root / "protocol").glob("*.md"))]:
    for target in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
        if "://" in target or target.startswith("#"):
            continue
        dest = (doc.parent / target.split("#", 1)[0]).resolve()
        if root not in dest.parents or not dest.is_file():
            raise RuntimeError("invalid local link: " + target)
        links.append({"from": str(doc.relative_to(root)), "target": target})
create(root / "BYTE_CHECKS.json", {
    "result": "PASS_BYTE_AND_LINK_CHECKS_ONLY",
    "source_entries": len(source["entries"]), "local_links": links,
    "rust_or_science_commands_executed": 0,
    "scope": "Artifact identity only; does not assert runtime correctness."})
files = sorted(p for p in root.rglob("*") if p.is_file())
manifest = {"schema": "hepta.independent-fixed-anchor-review.v1", "files": [
    {"path": str(p.relative_to(root)), **info(p)} for p in files]}
create(root / "CAPSULE_MANIFEST.json", manifest)
with (root / "CAPSULE_MANIFEST.sha256").open("x") as out:
    out.write(info(root / "CAPSULE_MANIFEST.json")["sha256"] + "  CAPSULE_MANIFEST.json\n")
archive = root.parent / (root.name + ".tar.gz")
with archive.open("xb") as raw:
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        tar.add(root, arcname=root.name)
receipt = {
    "archive": {"path": str(archive), **info(archive)},
    "report": {"path": str(root / "README.md"), **info(root / "README.md")},
    "source_read_manifest": info(root / "SOURCE_READ_MANIFEST.json"),
    "capsule_manifest": info(root / "CAPSULE_MANIFEST.json"),
    "file_count": len(files) + 2, "source_entries": len(source["entries"]),
    "links_checked": len(links), "rust_or_science_commands_executed": 0}
create(root.parent / (root.name + ".receipt.json"), receipt)
print(json.dumps(receipt, ensure_ascii=False))
