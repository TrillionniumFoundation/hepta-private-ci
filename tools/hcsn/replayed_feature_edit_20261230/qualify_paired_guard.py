"""Real-stem output rejection diagnostics, without changing the original fit."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

from ..direct_stem_20261227.program import FAMILIES
from ..leased_stem_20261230.model import Stem
from .editor import propose, replay
from .paired_guard import PairedOutputGuard
from .qualify import episodes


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
    w = base.readout.copy()
    w[4*FAMILIES.index("ACT"), -1] += np.float32(2.**-20)
    small = base.replace_readout(w)
    diagnostics = episodes(6123003, "known-failure-probe/", [3, 5, 9, 17]*3)
    _, baseline = replay(base, diagnostics)
    budget = Fraction(.001)
    cases = {}
    for name, candidate in (("original_compensated_core_edit", compensated),
                            ("small_readout_only_edit", small)):
        _, raw = replay(candidate, diagnostics)
        outputs, receipts = [], []
        for episode in diagnostics:
            guard = PairedOutputGuard(base, candidate, drift_budget=float(budget))
            for observation, dt in zip(episode.inputs, episode.elapsed, strict=True):
                output, receipt = guard.step(observation, elapsed=dt)
                outputs.append(output)
                receipts.append(receipt)
        outputs = np.asarray(outputs)
        differences = [max(abs(Fraction(float(a))-Fraction(float(b)))
                           for a, b in zip(row, reference, strict=True))
                       for row, reference in zip(outputs, baseline, strict=True)]
        cases[name] = {
            "rows": len(outputs), "decisions": dict(Counter(r["decision"] for r in receipts)),
            "raw_candidate_max_abs_drift": float(np.max(np.abs(raw-baseline))),
            "released_numeric_max_abs_drift_exact": str(max(differences)),
            "released_numeric_max_abs_drift_display": float(max(differences)),
            "all_released_numeric_vectors_within_budget": all(x <= budget for x in differences),
            "receipts_agree_with_independent_replay": all(
                str(d) == r["released_numeric_drift_exact"]
                for d, r in zip(differences, receipts, strict=True)),
            "model_activated": False,
        }
    bad_rates = np.full_like(base.rates, np.finfo(np.float64).max)
    arithmetic_failure = Stem(base.config, base.core, base.readout, bad_rates, base.memory_weights,
                              encoder=base.encoder, backend=base.backend, parent=base.identity,
                              contract=base.contract, exact_receipt=base.exact_receipt)
    guard = PairedOutputGuard(base, arithmetic_failure, drift_budget=float(budget))
    observation = np.zeros(32)
    before, state, _ = base.step(observation, elapsed=1e6)
    first, first_receipt = guard.step(observation, elapsed=1e6)
    following, _, _ = base.step(observation, state, elapsed=.25)
    second, second_receipt = guard.step(observation, elapsed=.25)
    unsafe, positive = cases.values()
    checks = {
        "raw_failure_preserved": abs(unsafe["raw_candidate_max_abs_drift"]-
                                      original["holdout"]["compensated_max_abs_change"]) <= 1e-13,
        "unsafe_candidate_is_actually_denied": unsafe["decisions"].get("BASE_FALLBACK_DRIFT", 0) > 0,
        "all_released_outputs_meet_exact_budget": all(
            c["all_released_numeric_vectors_within_budget"] for c in cases.values()),
        "exact_receipts_match_independent_replay": all(
            c["receipts_agree_with_independent_replay"] for c in cases.values()),
        "small_candidate_selected_on_all_rows": positive["decisions"] == {"CANDIDATE_WITHIN_NUMERIC_BUDGET": 102},
        "candidate_arithmetic_failure_falls_back": first_receipt["decision"] == "BASE_FALLBACK_CANDIDATE_ERROR",
        "failed_candidate_stays_disabled": second_receipt["decision"] == "BASE_ONLY_AFTER_CANDIDATE_ERROR",
        "baseline_continues_with_correct_state": bool(np.array_equal(before, first) and np.array_equal(following, second)),
        "original_result_unchanged": hashlib.sha256(frozen.read_bytes()).hexdigest() == frozen_hash,
    }
    return {
        "schema": "hepta.hcsn.paired-output-guard-qualification.v1",
        "protocol": {"budget_exact": str(budget), "drift_budget": float(budget),
                     "original_holdout_is_now_known_diagnostic": True,
                     "diagnostic_histories_refitted": False,
                     "same_realized_input_history_reference": True,
                     "per_event_numeric_guard_only": True,
                     "whole_model_or_semantic_admission": False,
                     "production_owner_integration": False,
                     "two_model_forwards_per_event_while_shadow_enabled": True},
        "original_qualification_sha256": frozen_hash, "cases": cases,
        "arithmetic_failure_control": {"first_receipt": first_receipt, "second_receipt": second_receipt,
                                       "source": "finite maximum-F64 rates overflow at elapsed 1e6"},
        "checks": checks, "passed": all(checks.values()),
        "source_sha256": {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                          for name in ("paired_guard.py", "qualify_paired_guard.py", "editor.py", "qualify.py")},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": result["passed"], "cases": result["cases"], "checks": result["checks"]}, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
