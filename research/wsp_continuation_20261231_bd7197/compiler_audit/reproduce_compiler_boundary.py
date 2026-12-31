"""Run upstream WSP compiler on small exact-oracle counterexamples.

This audits a pinned implementation; it is not a paper benchmark reproduction.
No training or gradients are executed. Original upstream sources stay untouched.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("WSP_AUDIT_DEPS", str(ROOT / "_deps")))
sys.path.insert(0, str(ROOT / "official"))

import numpy as np
import torch
from torch import nn

from wsp_compiler.python_mlp import compile_python_mlp, splice


def strict_positive(obs):
    if obs[0] > 0:
        return [1.0]
    else:
        return [0.0]


def inclusive_positive(obs):
    if obs[0] >= 0:
        return [1.0]
    else:
        return [0.0]


def gated_value(obs):
    if obs[0] > 0:
        return [obs[1]]
    return [0.0]


def git_blob_digest(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify_sources():
    manifest = json.loads((ROOT / "source_manifest.json").read_text())
    records = []
    for entry in manifest["source_files"]:
        data = (ROOT / "official" / entry["path"]).read_bytes()
        actual = git_blob_digest(data)
        records.append({"path": entry["path"], "expected": entry["blob"], "actual": actual,
                        "bytes": len(data), "matched": actual == entry["blob"]})
    if not all(r["matched"] for r in records):
        raise RuntimeError("Source snapshot does not match Git blob IDs: " + json.dumps(records))
    return manifest, records


def make_base(dead=False):
    model = nn.Sequential(nn.Linear(1, 2, dtype=torch.float64), nn.ReLU(),
                          nn.Linear(2, 1, dtype=torch.float64))
    with torch.no_grad():
        model[0].weight.copy_(torch.tensor([[1000.0], [1.0]], dtype=torch.float64))
        model[0].bias.zero_()
        model[2].weight.copy_(torch.tensor([[0.0 if dead else 0.001, 1.0]], dtype=torch.float64))
        model[2].bias.zero_()
    return model


def make_zero_patch():
    patch = nn.Sequential(nn.Linear(1, 1, dtype=torch.float64), nn.ReLU(),
                          nn.Linear(1, 1, dtype=torch.float64))
    with torch.no_grad():
        patch[0].weight.fill_(1.0)
        patch[0].bias.zero_()
        patch[2].weight.zero_()
        patch[2].bias.zero_()
    return patch


def main():
    started = time.perf_counter()
    torch.set_num_threads(1)
    manifest, source_checks = verify_sources()
    with torch.no_grad():
        strict = compile_python_mlp(strict_positive, 1, 1, dtype=torch.float64)
        inclusive = compile_python_mlp(inclusive_positive, 1, 1, dtype=torch.float64)
        threshold_cases = []
        for x in [-0.1, -0.0125, -1e-6, -1e-9, -1e-12, 0.0, 1e-12, 1e-9, 1e-6, 0.0125, 0.1]:
            t = torch.tensor([[x]], dtype=torch.float64)
            got_gt, got_ge = strict(t).item(), inclusive(t).item()
            expect_gt, expect_ge = strict_positive([x])[0], inclusive_positive([x])[0]
            threshold_cases.append({"x": x, "python_gt": expect_gt, "python_ge": expect_ge,
                                    "compiled_gt": got_gt, "compiled_ge": got_ge,
                                    "gt_error": got_gt - expect_gt, "ge_error": got_ge - expect_ge})
        all_tensors_identical = all(torch.equal(a, b) for a, b in zip(strict.state_dict().values(), inclusive.state_dict().values()))
        boundary = next(r for r in threshold_cases if r["x"] == 0.0)
        assert all_tensors_identical, "Upstream now distinguishes > and >=; revise historical finding"
        assert boundary["python_gt"] == 0 and boundary["python_ge"] == 1
        assert boundary["compiled_gt"] == boundary["compiled_ge"] == 0.5

        gate = compile_python_mlp(gated_value, 2, 1, dtype=torch.float64)
        gate_cases = []
        for trigger in [-1.0, 1.0]:
            for value in [-100.0, -51.0, -50.0, -49.0, 0.0, 49.0, 50.0, 51.0, 100.0]:
                actual = gate(torch.tensor([[trigger, value]], dtype=torch.float64)).item()
                oracle = gated_value([trigger, value])[0]
                gate_cases.append({"trigger": trigger, "value": value,
                                   "python_oracle": oracle, "compiled": actual, "error": actual-oracle})
        leaking = [r for r in gate_cases if r["trigger"] < 0 and abs(r["error"]) > 1e-12]
        bounded = [r for r in gate_cases if abs(r["value"]) <= 50]
        assert len(leaking) == 4
        assert all(abs(r["error"]) <= 1e-12 for r in bounded)

        zero_patch = make_zero_patch()
        splice_cases, splice_reports = [], []
        for dead in [False, True]:
            base = make_base(dead=dead)
            edited, report = splice(base, zero_patch, select="min_norm")
            group = []
            for x in [-1.0, 0.0, 1.0, 2.0, 10.0]:
                t = torch.tensor([[x]], dtype=torch.float64)
                original = base(t).item()
                patch_value = zero_patch(t).item()
                actual = edited(t).item()
                oracle = original + patch_value
                row = {"dead_slot_control": dead, "x": x, "base": original,
                       "patch": patch_value, "oracle_base_plus_patch": oracle,
                       "edited": actual, "preservation_error": actual-oracle,
                       "base_threshold_decision": original > 1.5,
                       "edited_threshold_decision": actual > 1.5}
                group.append(row)
                splice_cases.append(row)
            splice_reports.append({"dead_slot_control": dead, "report": report})
            if dead:
                assert all(abs(r["preservation_error"]) <= 1e-12 for r in group)
            else:
                at_one = next(r for r in group if r["x"] == 1)
                assert at_one["base"] == 2 and at_one["edited"] == 1
                assert at_one["base_threshold_decision"] != at_one["edited_threshold_decision"]

    result = {
        "study": "Pinned upstream WSP compiler boundary and preservation audit",
        "repository": manifest["repository"], "commit": manifest["commit"],
        "scope": manifest["scope"], "source_checks": source_checks,
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "torch": torch.__version__, "device": "cpu", "torch_threads": 1,
                        "default_dtype_used": "float64"},
        "backward_passes": 0, "optimizer_steps": 0,
        "threshold": {"strict_and_inclusive_weights_identical": all_tensors_identical,
                      "case_count": len(threshold_cases), "cases": threshold_cases},
        "conditional_value": {"case_count": len(gate_cases), "false_branch_leak_count": len(leaking),
                              "max_false_branch_abs_error": max(abs(r["error"]) for r in leaking),
                              "bounded_domain_control_exact": all(abs(r["error"]) <= 1e-12 for r in bounded),
                              "cases": gate_cases},
        "splice": {"case_count": len(splice_cases), "cases": splice_cases, "reports": splice_reports},
        "elapsed_seconds": time.perf_counter()-started,
        "interpretation": {
            "threshold": "Finite ReLU networks are continuous, so an exact discontinuous comparison needs an explicit discrete or margin-restricted domain contract.",
            "gate": "The backend documents |value|<=M, but Python lowering uses M=50 without verifying the input/value domain.",
            "splice": "Small outgoing norm is not deadness; large incoming activation can make a selected neuron functionally important.",
            "limits": "Small implementation counterexamples only. No paper-wide replication or HeptaTrader profit claim."
        }
    }
    output = ROOT / "compiler_boundary_results.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"result_path": str(output), "commit": manifest["commit"],
                      "source_checks_passed": len(source_checks),
                      "threshold_equal_outputs": boundary,
                      "false_branch_leak_count": len(leaking),
                      "min_norm_non_dead_at_one": next(r for r in splice_cases if not r["dead_slot_control"] and r["x"]==1),
                      "dead_slot_control_exact": True, "seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
