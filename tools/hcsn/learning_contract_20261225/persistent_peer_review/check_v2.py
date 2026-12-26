"""Execute real CTMC/EM/Torch work, then inject declared failures at six boundaries."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import torch
from audit import CallLedger
from em_v2 import em_step, ORIGINAL
from runner_v2 import run_case
from source_guard import load

HERE = Path(__file__).resolve().parent
CORE = load("persistent")


def fixture(seed, count):
    rng = np.random.default_rng(seed)
    features = rng.uniform(-.4, .4, (count, 3, 3))
    features[:, :, 0] = .4
    durations = rng.uniform(.1, .3, (count, 3))
    symbols = rng.choice([-1., 1.], (count, 4))
    symbols[:, 0], symbols[:, 1], symbols[:, 2] = -1., 1., -1.
    grid = CORE.Grid(spacing=.1, cells=8, reset_distance=.3, sigma=.35, drift_limit=1.2)
    teacher = CORE.PersistentWrite(CORE.Observation(features, durations, symbols, np.ones(count)), grid)
    probabilities = teacher.evidence([.4, -.2, .3])
    labels = np.where(rng.random(count) < probabilities, 1., -1.)
    return CORE.PersistentWrite(CORE.Observation(features, durations, symbols, labels), grid)


class InjectAfterComputation:
    """Declared audit fault: call's scientific result already returned to the ledger."""
    def __init__(self, phase, kind, role, occurrence):
        self.target = phase, kind, role
        self.occurrence, self.matches = occurrence, 0

    def __call__(self, record, result):
        if (record["phase"], record["kind"], record["role"]) == self.target:
            self.matches += 1
            if self.matches == self.occurrence:
                assert record["computation_returned"] and result is not None
                raise ArithmeticError("declared audit failure after actual "+"/".join(self.target))


def run():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    start = time.perf_counter()
    model, validation = fixture(97813, 10), fixture(97814, 12)
    old, new = np.zeros(model.dim), np.zeros(model.dim)
    lo, hi = np.full(model.dim, -.7), np.full(model.dim, .7)
    ledger = CallLedger(100, 60.)
    equivalence = []
    for _ in range(3):
        old, old_audit = ORIGINAL.em_step(model, old, lo, hi, maxiter=80)
        new, new_audit = em_step(model, new, lo, hi, ledger, maxiter=80)
        error = float(np.max(abs(old-new)))
        assert error == 0.
        assert all(new_audit[key] == value for key, value in old_audit.items())
        expected_q = old_audit["surrogate_optimizer_calls"]+2+old_audit["backtracking_trials"]
        assert new_audit["conditional_q_attempts"] == new_audit["conditional_q_completed"] == expected_q
        equivalence.append({"parameter_max_error": error, "full_original_audit_equal": True,
                            "expected_q_calls": expected_q, "recorded_q_calls": new_audit["conditional_q_completed"]})
    successful = {method: run_case(model, validation, method, max_outer=3, max_seconds=60.)
                  for method in ("analytic", "torch_ad", "marked_em")}
    assert all(row["validation_status"] == "completed" for row in successful.values())
    faults = [
        ("analytic", "training", "sensitivity", "direct_optimizer", 2),
        ("marked_em", "training", "surrogate", "optimizer", 2),
        ("marked_em", "training", "sensitivity", "post_gem", 1),
        ("analytic", "validation", "sensitivity", "final_training_check", 1),
        ("analytic", "validation", "evidence", "held_out_score", 1),
        ("marked_em", "training", "posterior", "E", 1),
    ]
    failures = []
    for method, phase, kind, role, occurrence in faults:
        fault = InjectAfterComputation(phase, kind, role, occurrence)
        row = run_case(model, validation, method, max_outer=3, max_seconds=60., after_compute=fault)
        all_rows = row["all_accounting"]["call_history"]
        failed = [r for r in all_rows if r["status"] == "failed"]
        assert fault.matches >= occurrence and len(failed) == 1
        assert failed[0]["computation_returned"] and failed[0]["wall_seconds"] > 0
        assert all(r["phase"] == "training" for r in row["training_accounting"]["call_history"])
        assert all(r["status"] in ("failed", "completed") for r in all_rows)
        assert row["training_seconds"] > 0 and row["training_accounting"]["full_pass_attempts"] >= 1
        if kind == "posterior":
            assert row["weights"] is None and row["validation_status"] == "skipped_no_completed_weights"
        else:
            assert row["weights"] is not None and row["training_accounting"]["best_completed_weights"] is not None
        if role == "post_gem":
            assert len(row["step_history"]) == 1 and row["step_history"][0]["sensitivity_status"] == "pending"
        if phase == "validation":
            assert row["training_status"] == "optimizer_returned" and row["status"] == "validation_failure"
        failures.append({"injection": [method, phase, kind, role, occurrence], "result": row})
    budget = run_case(model, validation, "analytic", max_full_passes=1, max_outer=3, max_seconds=60.)
    assert budget["training_status"] == "full_pass_budget"
    assert budget["training_accounting"]["full_pass_attempts"] == 1
    assert budget["training_accounting"]["full_pass_completed"] == 1
    assert len(budget["training_accounting"]["budget_events"]) == 1
    assert budget["weights"] is not None and budget["validation_status"] == "completed"
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir()
               if p.suffix == ".py" or p.name in ("ORIGINAL_SNAPSHOT.json", "HISTORICAL_Q_CORRECTION.json")}
    report = {"schema": "hcsn.persistent_peer_review.v2_checks.v1", "original_em_equivalence": equivalence,
              "successful_real_models": successful, "after_computation_failure_cases": failures,
              "pre_attempt_budget_case": budget, "source_sha256": sources,
              "torch_version": torch.__version__, "elapsed_seconds": time.perf_counter()-start}
    (HERE/"CHECKS_V2.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"em_bit_exact_steps": len(equivalence), "real_model_successes": len(successful),
                      "after_compute_failures": len(failures), "budget_record_preserved": True,
                      "seconds": report["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    run()
