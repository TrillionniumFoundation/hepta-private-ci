#!/usr/bin/env python3
"""Copy already-read source bytes into a review capsule; no source/test execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def unwrap(value):
    if value.get("status") == "fulfilled":
        return value["value"]
    return value


def text_result(result):
    result = unwrap(result)
    return next(item["text"] for item in result["content"] if item["type"] == "text")


def decoded(result):
    return json.loads(text_result(result))


def put(relative, content):
    path = ROOT / relative
    if path.is_absolute() and ROOT not in path.parents:
        raise ValueError("path outside review capsule")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = content.encode("utf-8")
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"refusing to replace different bytes: {relative}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    return hashlib.sha256(raw).hexdigest(), len(raw)


def main():
    before = json.loads((ROOT / "PREFREEZE_READS.json").read_text())
    frozen = json.loads((ROOT / "FROZEN_TOOL_READS.json").read_text())
    entries = []
    seen = set()

    def save_source(file, local, read_scope):
        digest, size = put(local, file["text"])
        if (digest, size) != (file["sha256"], file["size"]):
            raise ValueError(f"source bytes mismatch: {file['path']}")
        entries.append({"original_path": file["path"], "local_path": local,
                        "sha256": digest, "size": size,
                        "version": file.get("version"), "read_scope": read_scope})

    mf = decoded(frozen["frozen_manifest"])["files"][0]
    manifest = json.loads(mf["text"])
    save_source(mf, "IMPLEMENTER_MANIFEST.json", "complete frozen manifest")
    files = decoded(frozen["frozen_sources"])["files"]
    for file in files:
        if file["path"].endswith("/candidate.patch"):
            save_source(file, "candidate.patch", "complete seven-path patch")
            if (file["sha256"], file["size"]) != (manifest["patch"]["sha256"], manifest["patch"]["size"]):
                raise ValueError("frozen patch mismatch")
            continue
        relative = file["path"].split("/candidate-v1/source/", 1)[1]
        wanted = next(item for item in manifest["files"] if item["path"] == relative)
        if (file["sha256"], file["size"]) != (wanted["sha256"], wanted["size"]):
            raise ValueError(f"frozen manifest mismatch: {relative}")
        scope = "complete relevant file"
        if relative.endswith("/src/lib.rs"):
            scope = "changed export hunks; full unchanged file captured for identity only"
        save_source(file, "candidate_source/" + relative, scope)
        seen.add(relative)

    for group in before["reads"]:
        if group["key"] == "review9b_actual_dataset_identity_checks":
            continue
        obj = decoded(group["result"])
        for file in obj.get("files", []):
            relative = file["path"].split("/source/", 1)[1]
            if file["sha256"] == "1fb89e93cee4ae0926ff7a69c9993ce313aa96b33d1ab2cb47c5a823b50993c2":
                save_source(file, "history/STATE_BEFORE_SCOPE_FIX.rs", "complete pre-fix implementation")
                continue
            if relative in seen:
                continue
            save_source(file, "context_source/" + relative, "complete relevant context file")
            seen.add(relative)

    for file in decoded(frozen["protocol"])["files"]:
        save_source(file, "protocol/" + file["path"].split("/")[-1], "complete protocol/addendum")

    for item in frozen["partial_reads"]:
        identity = decoded(item["identity"])
        local = "excerpts/" + item["label"] + ".txt"
        digest, size = put(local, text_result(item["read"]) + "\n")
        entries.append({"original_path": identity["path"],
                        "original_sha256": identity["sha256"], "original_size": identity["size"],
                        "original_version": identity["version"], "local_path": local,
                        "sha256": digest, "size": size,
                        "read_scope": "only the line-numbered excerpt; full-file hash from separate h_file_info"})

    output = {"schema": "hepta.independent-fixed-anchor-source-read-manifest.v1",
              "reviewer": "/root/research_evidence", "date": "2026-12-21",
              "candidate_tree_as_reported_by_implementer": manifest["candidate_tree"],
              "candidate_codex_tree_as_reported_by_implementer": manifest["candidate_codex_tree"],
              "independent_scope": "Verified complete seven changed file bytes and patch against the frozen manifest; not a fresh whole-repository tree verification or runtime gate.",
              "entries": entries}
    put("SOURCE_READ_MANIFEST.json", json.dumps(output, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"result": "PASS_BYTE_MATERIALIZATION", "entries": len(entries),
                      "science_or_runtime_commands": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
