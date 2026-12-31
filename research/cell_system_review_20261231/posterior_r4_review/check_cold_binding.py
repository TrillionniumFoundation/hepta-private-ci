"""Check only cold-consumer identity predicates with literal array fixtures.

No R4 run, generator, filter, predictor, core or scientific panel is imported or
invoked. AST extraction selects the original cold assertion block and the four
candidate lines. This is a boundary unit check, not a scientific run.
"""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
DURABLE = HERE.parents[1]
REL = Path("tools/hcsn/posterior_validation_20261230_r4/verify.py")
BASE = DURABLE / REL
CANDIDATE = HERE / REL


def function_body(path):
    tree = ast.parse(path.read_text())
    return next(n.body for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "verify")


def selected_code(path, start, end):
    statements = [n for n in function_body(path) if start <= n.lineno <= end]
    return compile(ast.fix_missing_locations(ast.Module(body=statements, type_ignores=[])), str(path), "exec")


def digest(array):
    return hashlib.sha256(array.tobytes(order="C")).hexdigest()


def main(base_source, candidate_source, output):
    assert hashlib.sha256(base_source.read_bytes()).hexdigest() == "0c6ecedd476b923aef1f1a61ae225bfdd136fcce693d727595492dfda2bb3da8"
    assert hashlib.sha256(candidate_source.read_bytes()).hexdigest() == "876c9ca95d48d581cc8aff34fe289ab2b4509b72446d96049899d8151d0404bc"
    old = selected_code(base_source, 113, 120)
    new = selected_code(candidate_source, 129, 132)
    # A literal numeric32 history; no RNG or registered seed is used.
    original = np.zeros((64, 32), dtype="<f8")
    original[:, 0] = 1.
    different = original.copy()
    different[-1, 31] = .5
    expected = {"features": {"fixture": 0.}, "joint": [1.], "scores": {"fixture": 0.}, "core_calls": 130}
    field_sha = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
    base_cold = {
        "prediction": expected, "source_unchanged": True, "source_sha256": {"fixture": "same"},
        "field_archive_sha256": field_sha, "input_sha256": digest(original),
        "ledger": {"core_calls_completed": 130, "core_call_attempts": 130,
                   "bayes_updates_completed": 64, "bayes_update_attempts": 64,
                   "hypothesis_updates_completed": 768},
    }
    result = {"source_sha256": {"fixture": "same"}, "ledger": {
        "core_calls_completed": 251904, "bayes_updates_completed": 122880,
        "hypothesis_updates_completed": 1474560,
    }}
    cases = [
        ("unchanged", original, digest(original), True),
        ("receipt_input_digest_only_changed", original, digest(different), False),
        ("retained_input_only_changed", different, digest(original), False),
        ("input_and_receipt_changed_first_episode_unchanged", different, digest(different), False),
        ("input_shape_changed", original[:-1].copy(), digest(original), False),
        ("input_dtype_changed", original.astype("<f4"), digest(original), False),
    ]
    outcomes = []
    with TemporaryDirectory(prefix="cold-binding-fixture-", dir=output.parent) as temporary:
        directory = Path(temporary)
        for name, inputs, claimed_hash, expected_pass in cases:
            np.save(directory / "COLD_INPUTS.npy", inputs, allow_pickle=False)
            cold = copy.deepcopy(base_cold)
            cold["input_sha256"] = claimed_hash
            namespace = {
                "np": np, "hashlib": hashlib, "directory": directory, "cold": cold,
                "expected_cold": expected, "result": result,
                "rows": [{"observation_input_f64le_sha256": digest(original)}],
                "C": SimpleNamespace(FIELDS_SHA=field_sha, SCENARIOS=(("fixture", "static", 64),)),
            }
            exec(old, namespace)
            try:
                exec(new, namespace)
                accepted = True
            except AssertionError:
                accepted = False
            assert accepted == expected_pass, (name, accepted)
            outcomes.append({
                "case": name, "original_cold_predicate_accepts": True,
                "candidate_cold_identity_accepts": accepted,
                "expected_candidate_accepts": expected_pass,
            })
    base_text = base_source.read_text()
    assert 'cold["input_sha256"]' not in base_text and '"COLD_INPUTS.npy"' not in base_text
    report = {
        "schema": "hepta.hcsn.r4-cold-identity-boundary-review.v1",
        "base_commit": "4316505c3c540dcf183de84d7a827a99d3d1c908",
        "base_sha256": hashlib.sha256(base_source.read_bytes()).hexdigest(),
        "candidate_sha256": hashlib.sha256(candidate_source.read_bytes()).hexdigest(),
        "method": "AST-extracted identity predicates only; six literal-array fixtures",
        "cases": outcomes, "passed": len(outcomes), "failed": 0,
        "scientific_workers_started": 0, "registered_seed_generations": 0,
        "predictor_or_filter_calls": 0, "core_calls": 0,
        "scope": "Not a full scientific checker execution. If an original full check accepts, changing only the ignored cold input hash leaves its result unchanged. Predictor output equality does not establish numeric32 input identity.",
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-source", type=Path, default=BASE)
    parser.add_argument("--candidate-source", type=Path, default=CANDIDATE)
    parser.add_argument("--output", type=Path, default=HERE / "CONSTRUCTED_COUNTEREXAMPLES.json")
    args = parser.parse_args()
    main(args.base_source, args.candidate_source, args.output)
