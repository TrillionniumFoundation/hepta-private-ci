"""Admission diagnostics; the original qualification file stays unchanged."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from ..direct_stem_20261227.program import FAMILIES
from ..leased_stem_20261230.model import Stem
from .drift_guard import assess
from .editor import propose, replay
from .qualify import episodes


def with_rates(base, factor):
    return Stem(base.config, base.core, base.readout, base.rates*factor, base.memory_weights,
                encoder=base.encoder, backend=base.backend, parent=base.identity,
                contract=base.contract, exact_receipt=base.exact_receipt)


def qualify():
    here = Path(__file__).parent
    frozen = here / "QUALIFICATION.json"
    frozen_hash = hashlib.sha256(frozen.read_bytes()).hexdigest()
    original = json.loads(frozen.read_text())
    base = Stem.direct("smoke")
    core = {k: v.copy() for k, v in base.core.items()}
    core["input_projection.weight"][:, :4] *= np.float32(1.1)
    core["blocks.0.drive.bias"] += np.float32(.2)
    changed = Stem(base.config, core, base.readout, base.rates*1.3, base.memory_weights,
                   encoder=base.encoder, backend=base.backend, parent=base.identity,
                   contract=base.contract, exact_receipt=base.exact_receipt)
    protected = episodes(6123001, "protect/", [2]*6)
    edits = episodes(6123002, "edit/", [2]*2)
    _, targets = replay(base, edits)
    targets[:, 4*FAMILIES.index("ACT")] += .05
    compensated, _ = propose(base, changed, protected, edits, targets)
    small_rate = with_rates(base, 1+2.**-26)
    w = base.readout.copy()
    w[4*FAMILIES.index("ACT"), -1] += np.float32(2.**-20)
    small_readout = base.replace_readout(w)
    large_w = base.readout.copy()
    large_w[4:8] *= np.float32(2.**14)
    amplified = base.replace_readout(large_w)
    amplified_rate = with_rates(amplified, 1+2.**-12)
    diagnostics = episodes(6123003, "old-holdout-now-diagnostic/", [3, 5, 9, 17]*3)
    cases = {
        "original_compensated_core_edit": (base, compensated),
        "small_rate_only_edit": (base, small_rate),
        "small_readout_only_edit": (base, small_readout),
        "large_readout_amplifies_small_rate_edit": (amplified, amplified_rate),
    }
    result = {
        "schema": "hepta.hcsn.replayed-feature-drift-guard-qualification.v1",
        "original_qualification_sha256": frozen_hash,
        "original_qualification_unchanged": False,
        "protocol": {"drift_budget": .001, "max_events": 17, "input_bound": 1.,
                     "diagnostic_rows": 102, "diagnostic_histories_refitted": False,
                     "diagnostic_scope": "reuse of original holdout as a known failure probe, not a new blind evaluation",
                     "small_rate_factor": 1+2.**-26, "small_readout_bias_delta": 2.**-20,
                     "amplified_readout_factor": 2.**14, "amplified_rate_factor": 1+2.**-12,
                     "numeric_comparison_slack": 1e-11,
                     "slack_is_a_uniform_roundoff_proof": False},
        "cases": {},
    }
    for name, (old, new) in cases.items():
        guard = assess(old, new, max_events=17, drift_budget=.001)
        _, before = replay(old, diagnostics)
        _, after = replay(new, diagnostics)
        drift = float(np.max(np.abs(after-before)))
        result["cases"][name] = {"guard": guard, "observed_diagnostic_max_abs_drift": drift,
                                "observed_exceeds_declared_budget": drift > .001,
                                "observed_within_envelope_plus_comparison_slack":
                                    drift <= guard["output_linf_upper_bound"]+1e-11}
    result["original_qualification_unchanged"] = hashlib.sha256(frozen.read_bytes()).hexdigest() == frozen_hash
    unsafe = result["cases"]["original_compensated_core_edit"]
    positive = [result["cases"][name] for name in ("small_rate_only_edit", "small_readout_only_edit")]
    amplified_case = result["cases"]["large_readout_amplifies_small_rate_edit"]
    result["checks"] = {
        "old_result_reproduced": abs(unsafe["observed_diagnostic_max_abs_drift"]-
                                     original["holdout"]["compensated_max_abs_change"]) <= 1e-13,
        "unsafe_edit_denied": unsafe["guard"]["decision"] == "REJECT_DRIFT_ENVELOPE",
        "unsafe_edit_observed_failure_retained": unsafe["observed_exceeds_declared_budget"],
        "nonzero_small_edits_pass_real_bound": all(c["guard"]["mathematical_gate_passed"] for c in positive),
        "small_edits_still_require_numerical_qualification": all(
            c["guard"]["decision"] == "NUMERICAL_QUALIFICATION_REQUIRED" for c in positive),
        "amplified_edit_denied": amplified_case["guard"]["decision"] == "REJECT_DRIFT_ENVELOPE",
        "amplified_edit_observed_failure": amplified_case["observed_exceeds_declared_budget"],
        "all_diagnostic_drifts_within_envelopes": all(
            c["observed_within_envelope_plus_comparison_slack"] for c in result["cases"].values()),
        "no_production_admission_claimed": all(not c["guard"]["production_admissible"] for c in result["cases"].values()),
        "original_result_unchanged": result["original_qualification_unchanged"],
    }
    result["source_sha256"] = {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                               for name in ("drift_guard.py", "qualify_guard.py", "editor.py", "qualify.py")}
    result["passed"] = all(result["checks"].values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": result["passed"], "checks": result["checks"],
                      "cases": {k: {"decision": v["guard"]["decision"],
                                     "bound": v["guard"]["output_linf_upper_bound"],
                                     "observed": v["observed_diagnostic_max_abs_drift"]}
                                for k, v in result["cases"].items()}}, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
