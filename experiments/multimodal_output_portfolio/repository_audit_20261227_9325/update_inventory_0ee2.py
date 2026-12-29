"""Extend the previously complete inventory with exactly pinned changed subtrees."""
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from verify_inventory import tree_oid

ROOT = Path(__file__).resolve().parent
base = json.loads(gzip.decompress((ROOT / "MAIN_0B508_INVENTORY.json.gz").read_bytes()))
assert base["summary"]["head"] == "0b508458f7fa0d5b6ac3345eae5100e21929410f"
assert len(base["files"]) == 22030
base_tree = {}
for row in base["files"]:
    node = base_tree
    for part in row["path"].split("/")[:-1]:
        node = node.setdefault(part, {})
    node[row["path"].split("/")[-1]] = (row["mode"].lstrip("0"), row["sha"])
assert tree_oid(base_tree) == base["summary"]["tree"] == "19cae9330095927a5b87c899fd771af12f7fd6ff"
base_result = {"head": base["summary"]["head"]}
packet = json.loads((ROOT / "MAIN_0EE2_API_PACKET.json").read_text())
assert packet["head"] == packet["commit"]["sha"] == "0ee2e903989acacb471fdb183b163f6d6208fd88"
assert packet["compare"]["status"] == "ahead" and packet["compare"]["behind_by"] == 0
files = {x["path"]: x for x in base["files"]}
old = dict(files)
for entry in packet["subtrees"]:
    prefix = entry["prefix"]
    assert not entry["tree"]["truncated"]
    files = {k: v for k, v in files.items() if not k.startswith(prefix + "/")}
    for row in entry["tree"]["tree"]:
        if row["type"] == "tree":
            continue
        name = prefix + "/" + row["path"]
        assert name not in files
        assert all(t not in ("", ".", "..") for t in name.split("/"))
        files[name] = {"path": name, "mode": row["mode"], "type": row["type"], "sha": row["sha"]}
root = {}
for name, row in files.items():
    node = root
    for part in name.split("/")[:-1]:
        node = node.setdefault(part, {})
    node[name.split("/")[-1]] = (row["mode"].lstrip("0"), row["sha"])
rebuilt = tree_oid(root)
assert rebuilt == packet["commit"]["tree"]["sha"]
changed = sorted(k for k in old.keys() | files.keys() if old.get(k) != files.get(k))
# The prior snapshot may retain additional non-identity fields, so compare identity only.
def identity(x):
    return None if x is None else (x["mode"], x["type"], x["sha"])
changed = sorted(k for k in old.keys() | files.keys() if identity(old.get(k)) != identity(files.get(k)))
assert changed == sorted(x["filename"] for x in packet["compare"]["files"])
counts = Counter(k.split("/")[0] for k in files)
extensions = Counter(Path(k).suffix for k in files)
summary = {"head": packet["head"], "base_head": base_result["head"], "tree": rebuilt,
           "file_count": len(files), "changed_paths": len(changed),
           "added": sum(k not in old for k in changed), "removed": sum(k not in files for k in changed),
           "modified": sum(k in old and k in files for k in changed),
           "top_level_counts": dict(counts), "extension_counts": dict(extensions),
           "complete_tree_identity_verified": True, "semantic_scope": "NDU/HCSN/runtime primary sources; inventory is not line-by-line semantic review"}
inventory = {"summary": summary, "files": [files[k] for k in sorted(files)]}
for name, value in (("MAIN_0EE2_INVENTORY.json.gz", inventory), ("MAIN_0EE2_API_PACKET.json.gz", packet)):
    with (ROOT / name).open("xb") as f:
        f.write(gzip.compress(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))
with (ROOT / "MAIN_0EE2_SUMMARY.json").open("x") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(json.dumps(summary, ensure_ascii=False, indent=2))
