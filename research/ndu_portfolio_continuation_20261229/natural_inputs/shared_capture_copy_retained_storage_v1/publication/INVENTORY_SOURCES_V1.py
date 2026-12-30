import hashlib
import json
from pathlib import Path
import sys

def pin(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "lines": len(text.splitlines())}

def main(config):
    target = Path(config["output"])
    target.mkdir(exist_ok=False)
    (target / "INVENTORY_SOURCES_V1.py").write_text(config["source"])
    result = []
    science = Path(config["science"])
    freeze = json.loads((science / "SOURCE_FREEZE_V2.json").read_bytes())
    for item in freeze["files"]:
        path = science / item["relative_path"]
        row = pin(path)
        assert row["bytes"] == item["bytes"] and row["sha256"] == item["sha256"]
        result.append({**row, "section": "frozen_source", "relative_path": item["relative_path"]})
    for section, root_name in config["roots"].items():
        root = Path(root_name)
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                if path.suffix not in {".json", ".jsonl", ".py", ".md", ".patch", ".log"}:
                    continue
                row = pin(path)
                result.append({**row, "section": section, "relative_path": path.relative_to(root).as_posix()})
    for name in ("SOURCE_FREEZE_V2.json", "SOURCE_CANDIDATE_V2.json", "SOURCE_LOCATIONS_V2.json"):
        result.append({**pin(science / name), "section": "frozen_source", "relative_path": name})
    assert len({row["path"] for row in result}) == len(result)
    document = {"schema": "hepta.storage210-publication-inventory.v1", "files": result, "new_science": 0, "torch_imports": 0}
    destination = target / "INVENTORY_V1.json"
    destination.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"inventory": pin(destination), "files": len(result), "sections": {name: sum(row["section"] == name for row in result) for name in sorted({row["section"] for row in result})}}))

if __name__ == "__main__":
    main(json.load(sys.stdin))
