"""Strict, opt-in reaggregation of the frozen four-seed assessment V1 format.

Reads saved status/gap data only: no actor, optimizer, DP or training imports.
Empty triggered sets are explicitly not_applicable, with a false pass flag.
This fixes summary scope, not the original actor's primary quality failures.
"""
import argparse
import datetime
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

CONTRACT_COMMIT = "10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0"
PREFIX = ("experiments/multimodal_output_portfolio/residual_controller_20261229/"
          "results_rog_v1/results/assess/")
SEEDS = (291201, 291202, 291203, 291204)
HELDOUT, TOTAL = 36, 37
TRIGGER, TARGET = 0.005, 0.00001
RAW = "raw_observed_root_budgeted_gap"
REFINED = "refined_observed_root_budgeted_gap"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _field(record, key, kind):
    _require(isinstance(record, dict) and key in record, f"missing field: {key}")
    value = record[key]
    _require(type(value) is kind, f"invalid type: {key}")
    return value


def _number(record, key):
    _require(isinstance(record, dict) and key in record, f"missing number: {key}")
    value = record[key]
    _require(type(value) in (int, float), f"invalid number: {key}")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"unrepresentable number: {key}") from exc
    _require(math.isfinite(value), f"nonfinite number: {key}")
    return value


def _sha(record, key):
    value = _field(record, key, str)
    _require(len(value) == 64 and all(c in "0123456789abcdef" for c in value),
             f"invalid SHA-256: {key}")
    return value


def _array(arrays, key, shape):
    _require(key in arrays, f"missing array: {key}")
    value = np.asarray(arrays[key])
    _require(value.shape == shape and value.dtype.kind == "f" and value.itemsize == 8,
             f"expected finite float64 {shape}: {key}")
    _require(bool(np.isfinite(value).all()), f"nonfinite array: {key}")
    return value


def _group(items):
    triggered = [x for x in items if x["triggered"]]
    failed = [x for x in triggered if not x["target_passed"]]
    verdict = "not_applicable" if not triggered else ("failed" if failed else "passed")
    return {
        "items": len(items), "triggered": len(triggered),
        "untriggered": len(items) - len(triggered),
        "target_passed": len(triggered) - len(failed), "target_failed": len(failed),
        "optimizer_failed": sum(not x["optimizer_success"] for x in triggered),
        "verdict": verdict,
        "all_triggered_refinement_targets_passed": bool(triggered) and not failed,
        "failed_items": [{"seed": x["seed"], "context_index": x["context_index"],
                          "observed_gap": x["observed_gap"]} for x in failed],
    }


def summarize(assessment, arrays):
    """Validate required V1 fields and arrays, then include heldout AND known."""
    _require(_field(assessment, "schema", str) == "hepta.residual-controller-heldout.v1",
             "unsupported assessment schema")
    _require(_field(assessment, "execution_complete", bool), "incomplete assessment")
    _require(_field(assessment, "heldout_contexts", int) == HELDOUT,
             "expected 36 heldout contexts")
    _require(_field(assessment, "known_regression_index", int) == HELDOUT,
             "known regression must be context 36")
    training_sha = _sha(assessment, "training_sha256")
    legacy = _field(assessment, "all_triggered_refinement_targets_passed", bool)
    raw_primary = _field(assessment, "all_raw_primary_gates_passed", bool)
    rows = _field(assessment, "seeds", list)
    _require(len(rows) == len(SEEDS), "expected all four seeds")
    _require(tuple(_field(row, "seed", int) for row in rows) == SEEDS,
             "seed identities/order must match the frozen profile")
    contexts = _array(arrays, "contexts", (TOTAL, 3))
    expected = list(itertools.product((.375, .875, 1.25, 1.875),
                                     (.27, .52, .73), (.03, .13, .28)))
    expected.append((1.0, .35, .15))
    _require(bool(np.array_equal(contexts, expected)), "context identities/order mismatch")
    raw = _array(arrays, RAW, (len(SEEDS), TOTAL))
    refined = _array(arrays, REFINED, (len(SEEDS), TOTAL))
    _require(bool((raw >= 0).all() and (refined >= 0).all()), "negative observed gap")
    all_items, seed_summaries, raw_flags = [], [], []
    for axis, (seed, row) in enumerate(zip(SEEDS, rows)):
        weight_sha = _sha(row, "weight_sha256")
        statuses = _field(row, "refinement", list)
        _require(len(statuses) == TOTAL, "missing or extra context status")
        failed_raw = _field(row, "raw_failed_contexts", list)
        _require(all(type(x) is int for x in failed_raw), "invalid raw context index")
        expected_failed = np.flatnonzero(raw[axis, :HELDOUT] > TRIGGER).tolist()
        _require(failed_raw == expected_failed, "raw failed-context indices mismatch")
        for key, value in (("raw_max_gap", raw[axis, :HELDOUT].max()),
                           ("raw_mean_gap", raw[axis, :HELDOUT].mean())):
            _require(math.isclose(_number(row, key), float(value), rel_tol=0, abs_tol=1e-12),
                     f"saved raw summary mismatch: {key}")
        primary = _field(row, "raw_primary_gate_passed", bool)
        _require(primary == (not expected_failed), "raw primary flag mismatch")
        raw_flags.append(primary)
        items = []
        for index, status in enumerate(statuses):
            triggered = _field(status, "triggered", bool)
            _require(triggered == bool(raw[axis, index] > TRIGGER), "trigger/gap mismatch")
            item = {"seed": seed, "context_index": index, "triggered": triggered}
            if triggered:
                target_passed = _field(status, "target_passed", bool)
                gap = _number(status, "observed_gap")
                _require(gap >= 0 and math.isclose(gap, float(refined[axis, index]),
                                                   rel_tol=0, abs_tol=1e-12),
                         "refinement status/array gap mismatch")
                _require(target_passed == (gap <= TARGET)
                         and target_passed == bool(refined[axis, index] <= TARGET),
                         "target flag/gap mismatch")
                optimizer_success = _field(status, "optimizer_success", bool)
                iterations = _field(status, "iterations", int)
                calls = _field(status, "function_calls", int)
                _require(0 <= iterations <= 40 and calls >= 0, "invalid optimizer counters")
                _field(status, "message", str)
                item.update(target_passed=target_passed, observed_gap=gap,
                            optimizer_success=optimizer_success)
            else:
                _require(set(status) == {"triggered"}, "unexpected untriggered status fields")
                _require(math.isclose(float(raw[axis, index]), float(refined[axis, index]),
                                      rel_tol=0, abs_tol=1e-12),
                         "untriggered gap changed")
            items.append(item)
        heldout, known = _group(items[:HELDOUT]), _group(items[HELDOUT:])
        _require(_field(row, "refinement_target_failures", int) == heldout["target_failed"],
                 "legacy heldout failure count mismatch")
        seed_summaries.append({"seed": seed, "weight_sha256": weight_sha,
                               "heldout": heldout, "known_regression": known})
        all_items.extend(items)
    _require(raw_primary == all(raw_flags), "raw aggregate flag mismatch")
    heldout = _group([x for x in all_items if x["context_index"] < HELDOUT])
    known = _group([x for x in all_items if x["context_index"] == HELDOUT])
    combined = _group(all_items)
    return {
        "schema": "hepta.residual-controller-assessment-summary.v2",
        "contract_commit": CONTRACT_COMMIT, "training_sha256": training_sha,
        "trigger_observed_gap_above": TRIGGER, "target_observed_gap_at_most": TARGET,
        "known_regression_index": HELDOUT,
        "heldout": heldout, "known_regression": known, "combined": combined,
        "all_triggered_refinement_targets_passed":
            combined["all_triggered_refinement_targets_passed"],
        "source_v1_heldout_only_flag": legacy,
        "source_all_raw_primary_gates_passed": raw_primary,
        "seeds": seed_summaries,
        "scope": "Refinement-target reaggregation only; no new actor adoption, training, "
                 "optimizer, DP, model evaluation or numeric qualification.",
        "empty_triggered_semantics": "not_applicable; pass boolean is false",
    }


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_summary(assessment_bytes, actor_bytes):
    assessment = json.loads(assessment_bytes, object_pairs_hook=_unique_object)
    archive = np.load(io.BytesIO(actor_bytes), allow_pickle=False)
    _require(isinstance(archive, np.lib.npyio.NpzFile), "actor evaluation must be NPZ")
    with archive:
        _require(len(archive.files) == len(set(archive.files)), "duplicate NPZ member")
        arrays = {key: archive[key] for key in ("contexts", RAW, REFINED) if key in archive}
    return summarize(assessment, arrays)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--git-commit")
    inputs.add_argument("--assessment", type=Path)
    parser.add_argument("--actor-evaluation", type=Path)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        if args.git_commit:
            _require(args.actor_evaluation is None, "file and Git inputs cannot be mixed")
            _require(len(args.git_commit) == 40
                     and all(c in "0123456789abcdef" for c in args.git_commit),
                     "full immutable commit ID required")
            source = {"mode": "git", "commit": args.git_commit, "repo": str(args.repo.resolve()),
                      "assessment": PREFIX + "ASSESSMENT.json",
                      "actor_evaluation": PREFIX + "ACTOR_EVALUATION.npz"}
            data = [subprocess.check_output(
                ["git", "show", args.git_commit + ":" + source[key]],
                cwd=args.repo, stderr=subprocess.PIPE)
                for key in ("assessment", "actor_evaluation")]
        else:
            _require(args.actor_evaluation is not None, "--actor-evaluation is required")
            source = {"mode": "files", "assessment": str(args.assessment.resolve()),
                      "actor_evaluation": str(args.actor_evaluation.resolve())}
            data = [args.assessment.read_bytes(), args.actor_evaluation.read_bytes()]
        summary = read_summary(*data)
        identities = {key: {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
                      for key, value in zip(("assessment", "actor_evaluation"), data)}
        receipt = {
            "schema": "hepta.residual-controller-summary-reader-receipt.v2",
            "summary_completed": True, "scientific_executions": 0,
            "source": source, "inputs": identities,
            "reader_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "argv": [sys.executable] + (["-B"] if sys.dont_write_bytecode else []) + sys.argv,
            "python": sys.version, "numpy": np.__version__,
            "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "read_and_validation_seconds": time.perf_counter() - started,
            "all_triggered_refinement_targets_passed":
                summary["all_triggered_refinement_targets_passed"],
            "source_all_raw_primary_gates_passed":
                summary["source_all_raw_primary_gates_passed"],
            "exit_semantics": "0: complete valid summary, not a policy-quality approval; "
                              "2: invalid/incomplete input or output error",
        }
        summary_bytes = (json.dumps(summary, indent=2, allow_nan=False) + "\n").encode()
        receipt["summary_sha256"] = hashlib.sha256(summary_bytes).hexdigest()
        args.output_dir.mkdir(parents=True, exist_ok=False)
        (args.output_dir / "SUMMARY_V2.json").write_bytes(summary_bytes)
        (args.output_dir / "RUN_RECEIPT_V2.json").write_text(
            json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        print(json.dumps(summary, separators=(",", ":"), allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, OverflowError, subprocess.CalledProcessError) as exc:
        print(f"assessment summary rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

