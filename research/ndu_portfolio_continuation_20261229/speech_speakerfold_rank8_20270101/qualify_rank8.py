"""Bounded synthetic qualification; no private data, model forward or training."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if any(os.environ.get(k) != "1" for k in
           ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise RuntimeError("one-thread numerical-library environment")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("available CPU required")
    os.sched_setaffinity(0, allowed[:1])
    def timed_out(signum, frame):
        raise TimeoutError("60-second synthetic qualification bound")
    signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, 60)
    start = time.monotonic()
    import numpy as np
    from rank8_math import (
        RIDGES, fit_subspace, fit_head, predict_and_check,
        speaker_folds, choose_lambda)
    from rank8_runtime import CAPS, Evidence

    class ActualControlMeter:
        def __init__(self):
            self.operations = []
            self.pending = {}
            self.completed = []
        def begin(self, kind, detail):
            token = len(self.operations)
            charge = Evidence._charge(None, kind, detail)
            self.operations.append(dict(kind=kind, charge=charge))
            self.pending[token] = kind
            return token
        def end(self, token, detail):
            if token not in self.pending:
                raise AssertionError("control operation identity")
            self.pending.pop(token)
            self.completed.append(token)

    meter = ActualControlMeter()
    checks = []
    def check(name, condition):
        checks.append(dict(name=name, passed=bool(condition)))
        if not condition:
            raise AssertionError(name)
    def rejected(name, fn, expected=(ValueError, ArithmeticError)):
        try:
            fn()
        except expected:
            checks.append(dict(name=name, passed=True))
        else:
            checks.append(dict(name=name, passed=False))
            raise AssertionError(name)

    error = None
    try:
        rng = np.random.default_rng(17012027)
        left = np.linalg.qr(rng.normal(size=(64, 16)))[0]
        right = np.linalg.qr(rng.normal(size=(64, 16)))[0]
        hidden = (left * np.geomspace(.7, .02, 16)) @ right.T
        coordinate = np.arange(4096)
        target = (.09 * left[:, 0, None] * np.cos(coordinate[None, :] / 17)
                  + .04 * left[:, 1, None] * np.sin(coordinate[None, :] / 31))
        lengths = np.tile(np.array([1024, 2048, 3072, 2048], dtype=np.int64), 16)
        target = np.where(coordinate[None, :] < lengths[:, None], target, 0)
        training, held = tuple(range(48)), tuple(range(48, 64))
        a = fit_subspace(hidden[:48].copy(), training, meter)
        changed_hidden, changed_target = hidden.copy(), target.copy()
        changed_hidden[48:] = -.3
        changed_target[48:] = .8
        b = fit_subspace(changed_hidden[:48].copy(), training, meter)
        check("held_rows_cannot_change_train_preprocessing", a.identities == b.identities)
        head_a = fit_head(a, target[:48].copy(), lengths[:48].copy(), 1.0, meter)
        head_b = fit_head(b, changed_target[:48].copy(), lengths[:48].copy(), 1.0, meter)
        check("held_targets_cannot_change_train_coefficients", head_a.identities == head_b.identities)
        prediction, parity = predict_and_check(hidden[48:].copy(), head_a, meter)
        check("paired_folded_prediction_finite_shape",
              prediction.shape == (16, 4096) and np.isfinite(prediction).all())
        check("folded_dimensions_unchanged",
              head_a.weight.shape == (4096, 64) and head_a.bias.shape == (4096,))
        check("folded_reduced_logit_consistency", parity["max_logit_error"] <= 2e-12)
        check("folded_reduced_output_consistency", parity["max_output_error"] <= 2e-12)
        check("empty_tail_mask_unique_regularized_solution",
              bool(np.all(head_a.coefficients[:, 3072:] == 0))
              and bool(np.all(prediction[:, 3072:] == 0)))
        check("ridge_residual_guard_observed",
              head_a.record["maximum_scaled_normal_residual"] <= 1e-10)
        check("pca_reconstruction_guard_observed",
              a.record["svd_scaled_reconstruction_residual"] <= 1e-10)
        check("pca_orthogonality_guard_observed",
              a.record["projection_orthogonal_max_error"] <= 1e-10)
        before_calls = len(meter.operations)
        bad = hidden[:48].copy(); bad[0, 0] = np.nan
        rejected("nonfinite_hidden_rejected", lambda: fit_subspace(bad, training, meter))
        check("nonfinite_rejection_before_svd", len(meter.operations) == before_calls)
        rejected("zero_rank_rejected_without_rank_fallback",
                 lambda: fit_subspace(np.zeros((48, 64)), training, meter))
        tie = np.zeros((64, 64))
        k = np.arange(1, 10)
        tie[:, :9] = .05*np.cos(np.pi*(np.arange(64)[:, None]+.5)*k[None, :]/64)
        rejected("rank_boundary_tie_rejected",
                 lambda: fit_subspace(tie, tuple(range(64)), meter))
        rejected("unknown_ridge_rejected", lambda: fit_head(a, target[:48], lengths[:48], .5, meter))
        rejected("duplicate_training_row_rejected",
                 lambda: fit_subspace(hidden[:48], tuple([0]*48), meter))
        altered = lengths[:48].copy(); altered[0] = 0
        rejected("invalid_valid_length_rejected",
                 lambda: fit_head(a, target[:48], altered, 1.0, meter))
        def mutate_head():
            head_b.weight.flags.writeable = True
            head_b.weight[0, 0] += 1
            head_b.check()
        rejected("mutated_fitted_head_rejected", mutate_head)

        records = [dict(source_row=g*64+j, speaker="train"+str(g))
                   for g in range(4) for j in range(16)]
        manifest = dict(samples_per_modality_per_split=64, speech=dict(
            selected_speakers_disjoint=True, split_records=dict(
                train=dict(selected_records=records),
                validation=dict(selected_records=[dict(speaker="validation") for _ in range(64)]),
                test=dict(selected_records=[dict(speaker="test") for _ in range(64)]))))
        folds = speaker_folds(manifest)
        check("actual_speaker_fold_sizes", all(len(t)==48 and len(h)==16 for t,h in folds))
        check("held_fold_exact_cover", sorted(i for _,h in folds for i in h)==list(range(64)))
        broken = json.loads(json.dumps(manifest))
        broken["speech"]["split_records"]["train"]["selected_records"][0]["speaker"] = "other"
        rejected("within_block_speaker_mismatch_rejected", lambda: speaker_folds(broken))
        broken = json.loads(json.dumps(manifest))
        broken["speech"]["split_records"]["test"]["selected_records"][0]["speaker"] = "train0"
        rejected("actual_cross_split_speaker_overlap_rejected", lambda: speaker_folds(broken))
        cv = [dict(ridge=x, summary=dict(common_ndu=dict(value=-.3))) for x in RIDGES]
        check("lambda_exact_tie_uses_ascending_value", choose_lambda(cv) == RIDGES[0])
        cv[2]["summary"]["common_ndu"]["value"] = -.2
        for row in cv:
            row["ignored_validation"] = 1e30 if row["ridge"] != 1 else -1e30
        check("lambda_uses_only_training_oof_ndu", choose_lambda(cv) == 1.0)
        cv[0]["summary"]["common_ndu"]["value"] = float("nan")
        rejected("nonfinite_oof_value_rejected", lambda: choose_lambda(cv))

        # This algebraic quote check executes no quoted model/root/solve operation.
        total = {k: 0 for k in CAPS}
        def quote(kind, detail, times=1):
            q = Evidence._charge(None, kind, detail)
            for key, value in q.items():
                total[key] += value * times
        quote("model", dict(kind="image", split="train", rows=8), 24)
        quote("model", dict(kind="speech", split="train", rows=8), 48)
        quote("pca", dict(rows=48, columns=64, rank=8), 4)
        quote("pca", dict(rows=64, columns=64, rank=8))
        for n, groups, copies in ((48, 49, 16), (64, 65, 1)):
            for count in [1]*(groups-1)+[4096-groups+1]:
                quote("ridge", dict(rows=n, dimension=9, columns=count), copies)
        quote("fold", dict(rank=8, hidden=64, outputs=4096), 17)
        quote("head", dict(rows=16, rank=8, hidden=64, outputs=4096), 16)
        quote("head", dict(rows=64, rank=8, hidden=64, outputs=4096), 3)
        quote("ndu", dict(atoms=128, bisections=80), 15)
        check("all_independent_worst_case_quotes_equal_caps", total == CAPS)
        check("all_actual_control_operations_closed", not meter.pending)
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:2048])

    charge_total = {}
    for op in meter.operations:
        for key, value in op["charge"].items():
            charge_total[key] = charge_total.get(key, 0) + value
    current = Path(__file__).resolve().parent
    sources = {}
    for name in ("rank8_math.py", "rank8_runtime.py", "run_rank8.py", "qualify_rank8.py"):
        raw = (current/name).read_bytes()
        sources[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    passed = bool(error is None and checks and all(c["passed"] for c in checks))
    result = dict(
        schema="hepta.speech-speakerfold-rank8-synthetic-qualification.v1",
        passed=passed, checks=checks, error=error,
        python=sys.version.split()[0], numpy=np.__version__,
        affinity=sorted(os.sched_getaffinity(0)), sources=sources,
        private_inputs_read=False, natural_model_calls=0,
        natural_training_calls=0, actual_ndu_roots=0,
        actual_control_operation_quotes=charge_total,
        actual_control_operation_count=len(meter.operations),
        actual_control_operations_completed=len(meter.completed),
        incomplete_control_operations=len(meter.pending),
        budget_quote_check_executed_quoted_science=False,
        elapsed_seconds=time.monotonic()-start,
        natural_science_qualification_inherited=False)
    output = Path(args.output)
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, allow_nan=False, indent=2)
        stream.write("\n")
    print(json.dumps(dict(passed=passed, checks=len(checks), error=error,
                          natural_model_calls=0, actual_ndu_roots=0,
                          elapsed_seconds=result["elapsed_seconds"])))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
