import hashlib
import json
from pathlib import Path
import subprocess
import sys

def main(config):
    output = Path(config["output"])
    output.mkdir(exist_ok=False)
    (output / "VERIFY_BASIS_REFERENCES_V1.py").write_text(config["source"])
    repo = Path(config["repo"])
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo).decode().strip()
    assert head == config["head"]
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", head, "--", "research/ndu_portfolio_continuation_20261229"], cwd=repo)
    by_blob = {}
    for row in tree.split(b"\0"):
        if not row:
            continue
        info, path = row.split(b"\t", 1)
        mode, kind, digest = info.decode().split()
        if kind == "blob":
            by_blob.setdefault(digest, []).append(path.decode())
    rows = []
    for item in config["basis"]:
        raw = Path(item["path"]).read_bytes()
        assert len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        matches = by_blob.get(blob, [])
        installed = "/site-packages/torch/" in item["path"]
        assert matches or installed, item["path"]
        rows.append({**item, "git_blob_sha1": blob, "published_paths_at_head": matches,
                     "classification": "installed dependency identity; source not republished" if installed else "previously published exact source"})
    document = {"schema": "hepta.storage210-basis-publication-map.v1", "head": head,
                "basis_count": len(rows), "files": rows, "source_bytes_copied": 0,
                "candidate_imports": 0, "scientific_executions": 0}
    path = output / "BASIS_REFERENCE_MAP_V1.json"
    raw = (json.dumps(document, sort_keys=True, indent=2) + "\n").encode()
    path.write_bytes(raw)
    print(json.dumps({"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "basis_count": len(rows), "published": sum(bool(row["published_paths_at_head"]) for row in rows)}))

if __name__ == "__main__":
    main(json.load(sys.stdin))
