"""Rebuild the official Sparks experiment-4 edit, without running its simulator.

Inputs are CC-BY-4.0 release artifacts from RikiyaT/lm_understand-logs.
This verifier performs no fitting, gradients, or evaluation-set selection.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent


def read_actor(text: str) -> dict[str, np.ndarray]:
    pattern = r"(?m)^((?:embed|actor\d+|actor_head)\.[Wb]) \(([\d x]+)\), scale ([-+\deE.]+):[^\n]*\n"
    matches = list(re.finditer(pattern, text))
    weights = {}
    for i, match in enumerate(matches):
        shape = tuple(map(int, match[2].split(" x ")))
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end():end]
        values = []
        for line in body.strip().splitlines():
            if line.strip():
                line = re.sub(r"^\d+:\s*", "", line)
                # Preserve a signed zero if a future input contains one.
                # This released prompt has none, unlike its reference NPZ.
                values.extend(map(float, line.split()))
        if len(values) != int(np.prod(shape)):
            raise ValueError("tensor shape mismatch: " + match[1])
        weights[match[1]] = np.asarray(values, dtype=np.float64).reshape(shape) * float(match[3])
    if len(weights) != 14:
        raise ValueError("expected 14 actor tensors")
    return weights


def index(node: ast.expr):
    if isinstance(node, ast.Tuple):
        return tuple(index(v) for v in node.elts)
    if isinstance(node, ast.Slice):
        return slice(*(ast.literal_eval(v) if v is not None else None for v in (node.lower, node.upper, node.step)))
    value = ast.literal_eval(node)
    if type(value) is not int:
        raise ValueError("index must be integer")
    return value


def apply_edits(base: dict[str, np.ndarray], code: str):
    out = {k: v.copy() for k, v in base.items()}
    statements = ast.parse(code).body
    for stmt in statements:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target, operation = stmt.targets[0], "set"
        elif isinstance(stmt, ast.AugAssign) and isinstance(stmt.op, (ast.Add, ast.Sub, ast.Mult)):
            target, operation = stmt.target, type(stmt.op).__name__
        else:
            raise ValueError("unsupported edit statement")
        if not isinstance(target, ast.Subscript) or not isinstance(target.value, ast.Attribute) or not isinstance(target.value.value, ast.Name):
            raise ValueError("tensor slice expected")
        key = target.value.value.id + "." + target.value.attr
        if key not in out:
            raise ValueError("unknown tensor: " + key)
        value = np.asarray(ast.literal_eval(stmt.value), dtype=np.float64)
        if not np.isfinite(value).all() or np.max(np.abs(value), initial=0) > 1e6:
            raise ValueError("invalid edit value")
        ix = index(target.slice)
        if operation == "set":
            out[key][ix] = value
        elif operation == "Add":
            out[key][ix] += value
        elif operation == "Sub":
            out[key][ix] -= value
        elif operation == "Mult":
            out[key][ix] *= value
    return out, len(statements)


def main():
    base = read_actor((ROOT / "prompt.txt").read_text())
    answer = (ROOT / "answer.md").read_text()
    blocks = re.findall(r"```edits\s*\n(.*?)```", answer, re.S)
    edited, count = apply_edits(base, blocks[-1])
    published = np.load(ROOT / "edited_actor.npz", allow_pickle=False)
    per_tensor = {k: {"entries": int(v.size), "changed": int(np.count_nonzero(v != base[k])),
                      "max_error_vs_published": float(np.max(np.abs(v - published[k]))),
                      "array_equal": bool(np.array_equal(v, published[k])),
                      "dtype_equal": v.dtype == published[k].dtype,
                      "bytes_equal": v.tobytes(order="C") == published[k].tobytes(order="C"),
                      "signed_zero_mismatches": int(np.sum((v == 0) & (published[k] == 0)
                                                           & (np.signbit(v) != np.signbit(published[k]))))}
                  for k, v in edited.items()}
    changed = sum(x["changed"] for x in per_tensor.values())
    total = sum(x["entries"] for x in per_tensor.values())
    numerator = sum(float(np.sum((edited[k] - base[k]) ** 2)) for k in base)
    denominator = sum(float(np.sum(base[k] ** 2)) for k in base)
    authors = json.loads((ROOT / "authors_oneshot_result.json").read_text())
    numeric_exact = all(v["array_equal"] and v["dtype_equal"] for v in per_tensor.values())
    bit_exact = all(v["bytes_equal"] for v in per_tensor.values())
    metrics_match = count == authors["edit_report"]["applied"] and changed == authors["changes"]["changed"] and total == authors["changes"]["entries"]
    report = {
        "scope": "numeric official artifact reconstruction; byte qualification reported separately; no physics rollouts",
        "pass_criterion": "numeric tensor equality and author edit-count agreement, not byte identity",
        "passed": numeric_exact and metrics_match,
        "statements_applied": count, "changed_weights": changed, "total_actor_weights": total,
        "fraction_changed": changed / total, "relative_frobenius_change": float(np.sqrt(numerator / denominator)),
        "all_tensors_numeric_equal_to_release": numeric_exact,
        "all_tensors_bit_equal_to_release": bit_exact,
        "signed_zero_mismatches": sum(v["signed_zero_mismatches"] for v in per_tensor.values()),
        "per_tensor": per_tensor,
        "authors_reported_test_success": {"value": authors["test"]["success"], "episodes": authors["test"]["episodes"],
                                          "independently_rerun_here": False},
        "sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                   for name in ("prompt.txt", "answer.md", "edited_actor.npz", "ppo_final_seed0.npz", "authors_oneshot_result.json")},
    }
    (ROOT / "sparks_car_reconstruction_result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("per_tensor", "sha256")}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
