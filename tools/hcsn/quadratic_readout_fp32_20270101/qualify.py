"""Frozen-input numerical qualification; optional unchanged-producer replay."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(name, "1")
import numpy as np
import scipy

from consumer import Kernel, build_kernel, prepare_words, sha, witness, write_json
from reference import bits, exact_score, rational, software_scores

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def source_check():
    binding_raw = (ROOT / "SOURCE_BINDING.json").read_bytes()
    binding = json.loads(binding_raw)
    receipts = [dict(path="SOURCE_BINDING.json", sha256=sha(binding_raw), bytes=len(binding_raw))]
    require(binding["schema"] == "hepta.hcsn.q77.source-binding.v1", "binding schema")
    for row in binding["files"]:
        path = ROOT / row["path"]
        require(path.resolve().is_relative_to(ROOT), "binding path outside capsule")
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == row["git_blob"], "source identity: " + row["path"])
        receipts.append(dict(path=row["path"], git_blob=blob, bytes=len(raw), sha256=sha(raw)))
    return receipts


def load_data():
    result = {}
    for name in ("LP_INPUT_ARRAYS", "RETENTION_INPUTS"):
        with np.load(ROOT / "frozen_inputs" / (name + ".npz"), allow_pickle=False) as archive:
            result[name] = {k: archive[k].copy() for k in archive.files}
    p = result["LP_INPUT_ARRAYS"]
    idx, truth, mask = (p[k] for k in ("selected_old_correct_indices", "all_terminal_truth",
                                     "old_correct_mask"))
    require(p["A"].shape == (639, 11) and p["b"].shape == (639,), "frozen constraint shape")
    require(len(idx) == 637 and np.array_equal(idx, np.flatnonzero(mask)), "old637 selection")
    native_labels = np.where(p["all_terminal_native_margin"] > 0, 1, -1)
    require(np.array_equal(mask, native_labels == truth) and not mask[0], "parent labels")
    h = np.vstack((p["all_terminal_features"][0], p["all_terminal_features"][idx],
                   p["cold_terminal_h"]))
    labels = np.r_[truth[0], truth[idx], 1].astype(np.int8)
    require(labels[0] == 1 and (h * labels[:, None]).tobytes() == p["A"].tobytes(),
            "unsigned feature / signed row identity")
    require(p["b"][0] == .020001 and np.all(p["b"][1:] == .0001), "original right hand side")
    rows = json.loads((ROOT / "frozen_inputs/CONSTRAINT_ROWS.json").read_text())
    require(len(rows) == 639 and rows[0]["role"] == "target"
            and [x["label"] for x in rows] == labels.tolist(), "constraint metadata")
    result.update(h=h, labels=labels, rows=rows)
    return result


def exact_checks(data, kernel, coefficients, scores):
    records, mismatch = [], []
    p, h, labels = data["LP_INPUT_ARRAYS"], data["h"], data["labels"]
    high_h = h.astype(np.float32).astype(np.float64)
    for i, (row, label, bound) in enumerate(zip(h, labels, p["b"])):
        exact = exact_score(row, coefficients)
        exact_slack = int(label) * exact - Fraction(float(bound))
        require(exact_slack > 0, "frozen P3 exact feasibility changed")
        software = software_scores(row, kernel.hi, kernel.lo)
        for mode, expected in zip(("single_word", "two_word"), software):
            if bits(scores[mode][i]) != bits(expected):
                mismatch.append([i, mode])
        actual = Fraction(float(scores["two_word"][i]))
        error = abs(actual - exact)
        records.append(dict(row=i, role=data["rows"][i]["role"], label=int(label),
            exact_score=rational(exact), bound_hex=float(bound).hex(),
            single_word_score_hex=float(scores["single_word"][i]).hex(),
            two_word_score_hex=float(scores["two_word"][i]).hex(),
            two_word_exact_slack=rational(int(label) * actual - Fraction(float(bound))),
            error=rational(error), reserve_pass=4 * error <= exact_slack,
            reserve_ratio=float(4 * error / exact_slack),
            exact_single_weight_slack=float(int(label) * exact_score(row, kernel.hi)
                                           - Fraction(float(bound))),
            exact_single_input_slack=float(int(label) * exact_score(high_h[i], coefficients)
                                          - Fraction(float(bound)))))
    return records, mismatch


def margin_report(scores, data):
    p, labels = data["LP_INPUT_ARRAYS"], data["labels"]
    signed = scores.astype(np.float64) * labels
    bad = np.flatnonzero(signed < p["b"]).tolist()
    return dict(strict_639=len(bad) == 0, violated_rows=bad,
                min_strict_slack=float(np.min(signed - p["b"])),
                target_margin=float(scores[0]), target_operational=float(scores[0]) >= .02,
                old637_signs=bool(np.all(signed[1:-1] > 0)), cold_sign=float(scores[-1]) > 0)


def refusal_checks(kernel, output, artifact, library, witness_path):
    checks = []
    bad_inputs = [("empty", np.zeros((0, 11))), ("width", np.zeros((1, 10))),
                  ("dtype", np.zeros((1, 11), dtype=np.float32)),
                  ("nonfinite", np.full((1, 11), np.nan)),
                  ("range", np.full((1, 11), 17.)), ("capacity", np.zeros((50001, 11)))]
    for name, value in bad_inputs:
        try:
            kernel.predict(value)
            checks.append(dict(name=name, rejected=False))
        except ValueError:
            checks.append(dict(name=name, rejected=True))
    try:
        kernel.predict(np.zeros((1, 11)), "automatic")
        checks.append(dict(name="profile", rejected=False))
    except ValueError:
        checks.append(dict(name="profile", rejected=True))
    hi, lo = np.zeros((2, 11), dtype="<f4"), np.zeros((2, 11), dtype="<f4")
    hi[1, 0] = np.nan
    sentinel = np.full(2, 123., dtype="<f4")
    status = kernel.lib.q77_predict(2, hi, lo, kernel.hi, kernel.lo, 2, sentinel)
    checks.append(dict(name="native_batch_no_partial_write",
                       rejected=status == 2 and bool(np.all(sentinel == 123.))))
    with np.load(artifact, allow_pickle=False) as archive:
        altered = {k: archive[k].copy() for k in archive.files}
    k = int(np.flatnonzero(altered["coeff_hi"])[0])
    altered["coeff_hi"][k] = np.nextafter(altered["coeff_hi"][k], np.float32(np.inf))
    bad_path = output / "MUTATED_WORDS_NEGATIVE_TEST.npz"
    np.savez_compressed(bad_path, **altered)
    try:
        Kernel(library, bad_path, witness_path)
        checks.append(dict(name="serialized_parameter_mutation", rejected=False))
    except ValueError:
        checks.append(dict(name="serialized_parameter_mutation", rejected=True))
    return checks


def evaluation(data, kernel):
    p, retained = data["LP_INPUT_ARRAYS"], data["RETENTION_INPUTS"]
    ids = retained["retention_row_ids"]
    require(np.array_equal(ids, np.delete(np.arange(49985), 64)), "retention row identity")
    groups = dict(cold=ids >= 49920, other767=(ids >= 65) & (ids < 49920),
                  target_nonterminal=ids < 64)
    teacher = retained["actual_retention_teacher"]
    teacher_margin = teacher[:, 1] - teacher[:, 0]
    summary, arrays = {}, {}
    for mode in ("single_word", "two_word"):
        terminal = kernel.predict(p["all_terminal_features"], mode)
        event = kernel.predict(retained["retention_h"], mode)
        predicted = np.where(terminal > 0, 1, -1)
        correct = predicted == p["all_terminal_truth"]
        errors = event.astype(np.float64) - teacher_margin
        metrics = {name: dict(rows=int(np.sum(mask)), rmse=float(np.sqrt(np.mean(errors[mask]**2))),
                              original_gate_applies=name in ("cold", "other767"),
                              rmse_le_001=bool(np.mean(errors[mask]**2) <= .01**2))
                   for name, mask in groups.items()}
        summary[mode] = dict(correct_768=int(np.sum(correct)),
            old637_lost_indices=np.flatnonzero(p["old_correct_mask"] & ~correct).tolist(),
            repaired_indices=np.flatnonzero(~p["old_correct_mask"] & correct).tolist(),
            event_retention=metrics, original_retention_gate=all(metrics[k]["rmse_le_001"] for k in ("cold", "other767")))
        arrays[mode + "_terminal"] = terminal
        arrays[mode + "_retention"] = event
    return summary, arrays


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replay", choices=("none", "cold", "full"), default="none")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        before = source_check()
        write_json(args.output / "SOURCE_FREEZE.json", dict(files=before))
        require(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0"
                and sys.byteorder == "little"
                and platform.machine() == "x86_64", "frozen NumPy/producer platform")
        write_json(args.output / "ENVIRONMENT.json",
                   dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                        machine=platform.machine(), byteorder=sys.byteorder,
                        platform=platform.platform()))
        data = load_data()
        witness_path = ROOT / "frozen_inputs/EXACT_WITNESS_ARRAYS.npz"
        artifact = args.output / "READOUT_WORDS.npz"
        prepare_words(witness_path, artifact)
        library = build_kernel(args.output / "build")
        kernel = Kernel(library, artifact, witness_path)
        scores = {mode: kernel.predict(data["h"], mode) for mode in ("single_word", "two_word")}
        records, mismatch = exact_checks(data, kernel, witness(witness_path), scores)
        refusals = refusal_checks(kernel, args.output, artifact, library, witness_path)
        write_json(args.output / "PRECISION_ROWS.json", records)
        write_json(args.output / "REFUSALS.json", refusals)
        np.savez_compressed(args.output / "CONSTRAINT_SCORES.npz", **scores)
        summary, arrays = evaluation(data, kernel)
        gates = {mode: margin_report(value, data) for mode, value in scores.items()}
        precision_ok = all(r["reserve_pass"] for r in records)
        qualified = (gates["two_word"]["strict_639"] and precision_ok and not mismatch
                     and all(row["rejected"] for row in refusals))
        write_json(args.output / "FINITE_INPUT_RESULT.json",
                   dict(qualified=qualified, terminal_gates=gates, evaluation=summary,
                        precision_reserve_pass=precision_ok, software_bit_mismatches=mismatch,
                        exact_single_weight_failed_rows=[r["row"] for r in records if r["exact_single_weight_slack"] < 0],
                        exact_single_input_failed_rows=[r["row"] for r in records if r["exact_single_input_slack"] < 0],
                        new_model_steps=0, new_training_calls=0))
        np.savez_compressed(args.output / "FROZEN_OUTPUTS.npz",
            **arrays, **{k + "_constraints": v for k, v in scores.items()})
        replay = dict(status="not_executed", new_model_steps=0)
        if args.replay != "none":
            from replay import run_replay
            replay = run_replay(ROOT, args.output, kernel, data, arrays, args.replay)
        require(source_check() == before, "source/input bytes changed during execution")
        result = dict(schema="hepta.hcsn.q77.fp32-qualification.v1",
            execution_complete=True, finite_input_consumer_qualified=qualified,
            producer_replay=replay, terminal_gates=gates, evaluation=summary,
            precision=dict(reserve_gate=precision_ok,
                max_reserve_ratio=max(r["reserve_ratio"] for r in records),
                software_bit_mismatches=mismatch,
                exact_single_weight_failed_rows=[r["row"] for r in records if r["exact_single_weight_slack"] < 0],
                exact_single_input_failed_rows=[r["row"] for r in records if r["exact_single_input_slack"] < 0]),
            artifact_sha256=kernel.artifact_sha256, source_and_inputs_unchanged=True,
            new_LP_calls=0, new_QP_calls=0, new_training_calls=0,
            new_model_steps=replay["new_model_steps"], fitted_on_new_inputs=False,
            generalization="not_evaluated; all panels already exposed", live_adopted=False,
            seconds=time.perf_counter() - started)
        write_json(args.output / "RESULT.json", result)
        print(json.dumps(dict(qualified=qualified, replay=replay["status"],
                              new_model_steps=replay["new_model_steps"]), sort_keys=True))
        return 0 if qualified and replay.get("passed", True) else 2
    except BaseException as error:
        write_json(args.output / "FAILURE.json",
                   dict(error=type(error).__name__, detail=str(error), traceback=traceback.format_exc(),
                        seconds=time.perf_counter() - started))
        raise


if __name__ == "__main__":
    raise SystemExit(main())
