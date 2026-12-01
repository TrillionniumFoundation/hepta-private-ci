#!/usr/bin/env python3
"""Describe the fixed original Qwen predictions; no model, fitting or new tests."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from typing import Sequence
import unicodedata

HERE = Path(__file__).resolve().parent
WORDINGS = ("train", "qa", "arrow", "word_answer")
ARMS = ("KEEP", "KEEP_ICL16", "FULL", "KEY_ONLY", "VALUE_ONLY")
PINS = {
    "author_common.original.py": (15602, "cec3da158c1e73fb9688c2aa313e82f991f992d9ec52e2bd25e33df2d984db88"),
    "QWEN_RESULT.original.json": (22075, "5b80604f9bfbf90b2bc39e44a6496e6e3b5e6f02b60b05ef9f120959e5e21b35"),
    "predictions": (390864, "a13d539081b76d464308ab76e2a67b8869a5ac2cfe63ba2ddca41dc63e890f10"),
}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pairs(a, b):
    """A versus B, on the same fixed country rows. Descriptive counts only."""
    out = Counter()
    for x, y in zip(a, b, strict=True):
        if (x["index"], x["x"], x["gold"]) != (y["index"], y["x"], y["gold"]):
            raise ValueError("pair identity mismatch")
        out[("a_correct" if x["correct"] else "a_wrong") + "_" +
            ("b_correct" if y["correct"] else "b_wrong")] += 1
        out["raw_generation_equal"] += x["raw_generation"] == y["raw_generation"]
        out["normalized_generation_equal"] += x["generation"] == y["generation"]
    keys = ("a_correct_b_correct", "a_correct_b_wrong", "a_wrong_b_correct",
            "a_wrong_b_wrong", "raw_generation_equal", "normalized_generation_equal")
    result = {k: out[k] for k in keys}
    result["n"] = len(a)
    result["net_correct_a_minus_b"] = out["a_correct_b_wrong"] - out["a_wrong_b_correct"]
    return result


def main():
    cpu, wall = time.process_time(), time.monotonic()
    if len(sys.argv) != 3:
        raise ValueError("prediction file and fresh output path required")
    paths = {"author_common.original.py": HERE / "author_common.original.py",
             "QWEN_RESULT.original.json": HERE / "QWEN_RESULT.original.json",
             "predictions": Path(sys.argv[1])}
    raw = {k: p.read_bytes() for k, p in paths.items()}
    pins = {k: pin(v) for k, v in raw.items()}
    for name, (size, digest) in PINS.items():
        if pins[name] != {"bytes": size, "sha256": digest}:
            raise ValueError("whole original input mismatch: " + name)
    # Execute only these two independently inspected stdlib function bodies.
    # Importing the author module would initialize torch; it is never imported.
    tree = ast.parse(raw["author_common.original.py"].decode("utf-8"))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name in ("normalize", "is_correct")]
    if [n.name for n in functions] != ["normalize", "is_correct"] or any(n.decorator_list for n in functions):
        raise ValueError("exact author scorer definitions")
    namespace = {"unicodedata": unicodedata, "re": re, "Sequence": Sequence}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "pinned-author-scorer-only", "exec"), namespace)
    normalize, correct = namespace["normalize"], namespace["is_correct"]
    rows = [json.loads(line) for line in raw["predictions"].decode("utf-8").splitlines()]
    original = json.loads(raw["QWEN_RESULT.original.json"])
    cells = {}
    mismatches = []
    row_schema = {"cell", "correct", "generation", "gold", "index", "raw_generation", "x"}
    if len(rows) != 2280 or original["status"] != "COMPLETE":
        raise ValueError("complete original record required")
    for ordinal, row in enumerate(rows):
        if set(row) != row_schema or type(row["correct"]) is not bool:
            raise ValueError("original row schema")
        if type(row["index"]) is not int or not isinstance(row["gold"], list):
            raise ValueError("original row types")
        cell = row["cell"]
        cells.setdefault(cell, []).append(row)
        if normalize(row["raw_generation"]) != row["generation"]:
            mismatches.append({"row": ordinal, "kind": "normalized_text"})
        if correct(row["raw_generation"], row["gold"]) != row["correct"]:
            mismatches.append({"row": ordinal, "kind": "correctness"})
    expected_cells = [f"{i * 5 + j:02d}_{wording}_{arm}"
                      for i, wording in enumerate(WORDINGS) for j, arm in enumerate(ARMS)]
    if list(cells) != expected_cells:
        raise ValueError("original fixed 20-cell order")
    reference_identity = None
    grouped = {}
    count_rows = []
    summary_cells = {c["cell"]: c for c in original["cells"]}
    if len(summary_cells) != 20 or set(summary_cells) != set(cells):
        raise ValueError("summary cells identity")
    for i, wording in enumerate(WORDINGS):
        grouped[wording] = {}
        for j, arm in enumerate(ARMS):
            name = f"{i * 5 + j:02d}_{wording}_{arm}"
            values = cells[name]
            if [r["index"] for r in values] != list(range(114)):
                raise ValueError("fixed complete 114 ordered rows")
            identity = [(r["x"], r["gold"]) for r in values]
            if reference_identity is None:
                reference_identity = identity
            if identity != reference_identity:
                raise ValueError("country identities differ between cells")
            count = sum(r["correct"] for r in values)
            summary = summary_cells[name]
            if (summary["correct"], summary["n"], summary["exact_accuracy"]) != (
                    count, 114, {"denominator": 114, "numerator": count}):
                mismatches.append({"cell": name, "kind": "summary_count"})
            if summary["accuracy"] != count / 114:
                mismatches.append({"cell": name, "kind": "summary_accuracy"})
            restoration = summary["transaction"]["restoration"]
            if not (summary["transaction"]["restoration_verified"] and
                    restoration["verified"] and restoration["parameters_restored"] and
                    restoration["registered_buffers_unchanged"] and
                    restoration["parameter_map_sha256"] == restoration["expected_parameter_map_sha256"] and
                    restoration["buffer_map_sha256"] == restoration["expected_buffer_map_sha256"]):
                mismatches.append({"cell": name, "kind": "reported_restoration"})
            grouped[wording][arm] = values
            count_rows.append({"wording": wording, "arm": arm, "correct": count, "n": 114})
    pair_rows = []
    interactions = []
    comparisons = (("FULL", "KEEP"), ("FULL", "KEEP_ICL16"),
                   ("FULL", "KEY_ONLY"), ("FULL", "VALUE_ONLY"),
                   ("KEY_ONLY", "KEEP"), ("VALUE_ONLY", "KEEP"))
    for wording in WORDINGS:
        arms = grouped[wording]
        for a, b in comparisons:
            pair_rows.append({"wording": wording, "a": a, "b": b, **pairs(arms[a], arms[b])})
        histogram = Counter()
        joint_only = 0
        for index in range(114):
            keep, full, key, value = [int(arms[a][index]["correct"]) for a in
                                      ("KEEP", "FULL", "KEY_ONLY", "VALUE_ONLY")]
            histogram[full - key - value + keep] += 1
            joint_only += full and not key and not value
        interactions.append({"wording": wording,
            "definition": "c_FULL-c_KEY_ONLY-c_VALUE_ONLY+c_KEEP, per original country",
            "histogram": {str(k): histogram[k] for k in sorted(histogram)},
            "sum": sum(k * v for k, v in histogram.items()),
            "full_correct_both_isolates_wrong": joint_only,
            "n": 114,
            "interpretation": "descriptive functional interaction of this fixed edit only; not unique circuit localization"})
    transfer = []
    for arm in ("FULL", "KEEP_ICL16"):
        for wording in WORDINGS[1:]:
            transfer.append({"arm": arm, "a_wording": "train", "b_wording": wording,
                             **pairs(grouped["train"][arm], grouped[wording][arm])})
    unchanged = all(paths[name].read_bytes() == value for name, value in raw.items())
    result = {
        "schema": "hepta-public-qwen-saved-text-paired-audit-v1",
        "status": "PASS_READ_ONLY_AUDIT" if not mismatches and unchanged else "FAILED_READ_ONLY_AUDIT",
        "input_pins": pins, "audit_source": pin(Path(__file__).read_bytes()),
        "scorer": {"repository": "y3nk0/weight-space-programming-study",
                   "commit": "82a218c340b4ba32b5f224d552100090cd70a69e", "path": "wsp/common.py",
                   "AST_function_names_only": [n.name for n in functions],
                   "capital_mode_SCORER": None, "author_module_imported": False,
                   "python": sys.version, "unicode_database": unicodedata.unidata_version},
        "original_rows_checked": len(rows), "normalized_text_checks": len(rows),
        "correctness_checks": len(rows), "summary_cells_checked": len(cells),
        "mismatches": mismatches, "original_files_unchanged": unchanged,
        "counts": count_rows, "pairs": pair_rows,
        "joint_interactions": interactions, "wording_transfer_pairs": transfer,
        "restoration_scope": "20 saved transaction reports checked; no new model hashing or restoration",
        "statistical_scope": "same 114 country examples reused across four formats; no independence claim across456, no new significance test or confidence interval",
        "scientific_work": {"model_loads": 0, "model_forwards": 0, "training": 0,
                            "weight_edits": 0, "new_examples": 0, "new_editor_calls": 0},
        "cost_before_output": {"cpu_seconds": time.process_time() - cpu,
                               "wall_seconds": time.monotonic() - wall},
        "cost_scope": "this local read-only audit including original-file rechecks; retrieval/staging and final output/exit tail not included",
    }
    output = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(sys.argv[2]).open("xb") as handle:
        handle.write(output)
    print(json.dumps({"status": result["status"], "output": pin(output), "mismatches": mismatches,
                      "counts": count_rows, "joint_interactions": interactions,
                      "pairs": pair_rows, "wording_transfer_pairs": transfer,
                      "cost_before_output": result["cost_before_output"]}, ensure_ascii=False))
    return 0 if result["status"] == "PASS_READ_ONLY_AUDIT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
