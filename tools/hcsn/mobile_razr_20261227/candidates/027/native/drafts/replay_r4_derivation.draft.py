#!/usr/bin/env python3
"""DRAFT, not executed: replay four exact R4->027 source edits in a separate directory.
No compiler, ADB, subprocess, environment change, networking or phone access.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def create_same_only(path, data):
    try:
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        return "created"
    except FileExistsError:
        if path.read_bytes() != data:
            raise RuntimeError("refuse to overwrite non-identical existing output: " + str(path))
        return "already_identical"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original-r4-source", type=Path, required=True)
    p.add_argument("--recipe", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    source = a.original_r4_source.resolve(strict=True)
    target = a.output.resolve()
    if target == source or source in target.parents:
        raise RuntimeError("output must be outside the frozen R4 source directory")
    recipe = json.loads(a.recipe.read_text(encoding="utf-8"))
    if recipe.get("schema") != "hepta.htp316.r4-cloud-derivation.v1":
        raise RuntimeError("unrecognized recipe")
    expected_names = {"lsq_qnn_bank.c", "lsq_qnn_bank.h", "probe_runtime.c", "probe_runtime.h"}
    if {f["name"] for f in recipe["files"]} != expected_names or len(recipe["files"]) != 4:
        raise RuntimeError("exact four-file derivation required")
    prepared = []
    for item in recipe["files"]:
        name = item["name"]
        if not re.fullmatch(r"[A-Za-z0-9_]+\.[ch]", name):
            raise RuntimeError("invalid basename")
        path = source / name
        data = path.read_bytes()
        if len(data) != item["input_bytes"] or sha256(data) != item["input_sha256"]:
            raise RuntimeError("original R4 byte/hash mismatch: " + name)
        text = data.decode("utf-8")
        for edit in item["edits"]:
            old, new = edit["from"], edit["to"]
            if not old or edit["required_occurrences"] != 1 or text.count(old) != 1:
                raise RuntimeError("missing or ambiguous derivation anchor: " + name)
            text = text.replace(old, new, 1)
        output = text.encode("utf-8")
        if len(output) != item["output_bytes"] or blob_sha(output) != item["output_git_blob_sha"]:
            raise RuntimeError("derived source differs from reviewed Git blob: " + name)
        prepared.append((path, data, name, output, item["output_git_blob_sha"]))
    target.mkdir(parents=True, exist_ok=True)
    results = []
    for path, original, name, data, git_sha in prepared:
        create_same_only(target / name, data)
        if path.read_bytes() != original:
            raise RuntimeError("original R4 source changed concurrently: " + name)
        results.append({"name": name, "bytes": len(data), "sha256": sha256(data),
                        "git_blob_sha": git_sha})
    for path, original, name, _, _ in prepared:
        if path.read_bytes() != original:
            raise RuntimeError("original R4 source changed before final report: " + name)
    report = {"schema": "hepta.htp316.r4-source-derivation-result.v1",
              "scope": "HOST-only source replay",
              "source_transformation_verified": True,
              "native_build_executed": False, "android_or_device_execution": False,
              "frozen_source_unchanged": True, "files": results}
    report_data = (json.dumps(report, indent=2) + "\n").encode()
    create_same_only(target / "DERIVATION-RESULT.json", report_data)
    print(report_data.decode(), end="")

if __name__ == "__main__":
    main()
