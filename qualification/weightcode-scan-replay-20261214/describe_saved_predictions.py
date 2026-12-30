"""Post hoc descriptive strata from existing predictions; no model calls or update."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--upstream-source", type=Path, required=True)
    parser.add_argument("--program", type=Path, required=True)
    parser.add_argument("--model-spec", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    binding = json.loads((root / "SOURCE_BINDINGS.json").read_text())
    expected = binding["expected"]
    if hashlib.sha256(args.program.read_bytes()).hexdigest() != expected["program_sha256"]:
        raise ValueError("PROGRAM_HASH_MISMATCH")
    spec_hash = next(x["sha256"] for x in binding["hf"]["files"] if x["path"].endswith("/model_spec.json"))
    if hashlib.sha256(args.model_spec.read_bytes()).hexdigest() != spec_hash:
        raise ValueError("MODEL_SPEC_HASH_MISMATCH")
    source_record = json.loads((root / "UPSTREAM_SOURCE_FILES.json").read_text())
    for item in source_record["files"]:
        path = args.upstream_source / item["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("UPSTREAM_SOURCE_CHANGED:" + item["path"])
    sys.path.insert(0, str(args.upstream_source.resolve()))
    from weightcode.data import scan
    spec = importlib.util.spec_from_file_location("reviewed_grammar_only", args.program)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    grammar = module._commands()
    queried = {s for s in grammar if "jump" not in s.split()} | set(
        [s for s in grammar if "jump" in s.split() and s != "jump"][::8])
    archive_path = args.artifact_dir / "science_artifacts.zip"
    with zipfile.ZipFile(archive_path) as z:
        with np.load(io.BytesIO(z.read("science/paired_predictions.npz")), allow_pickle=False) as f:
            paired = {k: f[k] for k in f.files}
        with np.load(io.BytesIO(z.read("science/output_only_predictions.npz")), allow_pickle=False) as f:
            head = {k: f[k] for k in f.files}
    classes = json.loads(args.model_spec.read_text())["classes"]
    commands = scan.decode(paired["new__x"])
    rows = np.array([command in queried for command in commands])
    right, base = paired["new__child_correct"], paired["new__base_correct"]
    strata = {}
    for label, mask in (("program_queried_input_form", rows), ("program_did_not_query_input_form", ~rows)):
        strata[label] = {"n": int(mask.sum()), "base_correct": int(base[mask].sum()),
                         "full_child_correct": int(right[mask].sum()),
                         "output_only_correct": int(head["new__correct"][mask].sum())}
    errors = []
    for i in np.flatnonzero(~right):
        mask = paired["new__y"][i] != -1
        errors.append({"row_index": int(i), "command": commands[i], "input_queried_by_program": bool(rows[i]),
                       "target": [classes[int(x)] for x in paired["new__y"][i][mask]],
                       "full_child_prediction": [classes[int(x)] for x in paired["new__child_prediction"][i][mask]],
                       "output_only_correct": bool(head["new__correct"][i])})
    result = {"schema": "weightcode-scan-posthoc-descriptive-strata-v1", "posthoc_descriptive_only": True,
              "new_model_forwards": 0, "new_program_updates": 0, "candidate_selection_performed": False,
              "source_artifact_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
              "new_input_strata": strata, "new_full_child_failures": errors,
              "scope": "Input-form query means the fixed program actually calls the model on that command; "
                       "all test strings belong to its enumerated grammar. Final test labels were not given "
                       "to the fixed update program."}
    dest = args.artifact_dir / "posthoc_descriptive_strata.json"
    data = json.dumps(result, indent=2) + "\n"
    if dest.exists() and dest.read_text() != data:
        raise ValueError("EXISTING_DESCRIPTIVE_RESULT_CHANGED")
    dest.write_text(data)
    print(json.dumps({"new_input_strata": strata, "failed_commands": [x["command"] for x in errors],
                      "result_sha256": hashlib.sha256(data.encode()).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
