#!/usr/bin/env python3
"""Source/text identity readback only. Does not import or evaluate any candidate."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = HERE / "INDEPENDENT_MATH_REVIEW_V1.json"

def read(path, limit=65536):
    data = path.read_bytes()
    if len(data) > limit:
        raise ValueError("source identity input exceeds bound")
    return data

def identity(path):
    data = read(path)
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}

def save(name, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with (HERE / name).open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

def main():
    review = json.loads(read(REVIEW))
    before = review["source_identity"]
    rows = [before["source_freeze"], *before["frozen_files"], before["supplemental_design"]]
    after = [identity(Path(row["path"])) for row in rows]
    if after != rows:
        raise ValueError("source identity changed from the reviewed pins")
    freeze = json.loads(read(Path(before["source_freeze"]["path"])))
    expected = [{key: row[key] for key in ("path", "bytes", "sha256")} for row in freeze["files"]]
    if expected != before["frozen_files"]:
        raise ValueError("review does not cover the four author-frozen identities")
    if len(review["checks"]) != 24 or review["blockers"]:
        raise ValueError("unexpected review record")
    readback = {
        "schema": "hepta.encoder-control-reduction-review-source-readback.v1",
        "status": "SOURCE_IDENTITIES_EXACT",
        "before": rows, "after": after,
        "all_six_files_exact": True,
        "author_frozen_files": 4,
        "supplemental_cited_design_files": 1,
        "numeric_or_candidate_execution": False,
        "scope": "Local source/text hashing after symbolic review; no mathematical quantities evaluated."
    }
    save("SOURCE_IDENTITY_READBACK_V1.json", readback)
    names = ["INDEPENDENT_MATH_REVIEW_V1.json", "SOURCE_IDENTITY_READBACK_V1.json",
             "WRITE_READBACK_SOURCE_ONLY_V1.py"]
    manifest = {
        "schema": "hepta.encoder-control-reduction-review-manifest.v1",
        "status": review["status"],
        "files": [identity(HERE / name) for name in names],
        "checks": 24, "blocking_findings": 0,
        "candidate_imports": 0, "numeric_evaluations": 0,
        "model_calls": 0, "tensor_or_media_reads": 0
    }
    save("REVIEW_MANIFEST_V1.json", manifest)
    print(json.dumps({"review": identity(REVIEW),
                      "readback": identity(HERE / "SOURCE_IDENTITY_READBACK_V1.json"),
                      "manifest": identity(HERE / "REVIEW_MANIFEST_V1.json"),
                      "source_only": True}, ensure_ascii=False))

if __name__ == "__main__":
    main()
