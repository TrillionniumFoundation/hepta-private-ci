"""Retained functional derivative, optimizer-equivalence and failure fixtures."""

from pathlib import Path

import neural_fit as original
import regularized_fit as changed
from fixture_barriers import run as barrier_fixture
from fixture_numerics import data, finite_difference, objective
from learning_core import Budget
from reg_cost import absorb_failure
from reg_io import add, arrays, clock, timing, write


def fitted(output, name, module, parent, batch, order, costs, receipts):
    try:
        model, receipt = module.fit_pair(parent, batch, 3, order, Budget(72, 10000000))
    except Exception as error:
        partial = absorb_failure(costs, error, "fit")
        write(
            output / (name + "_FAILURE.json.gz"),
            {"error": repr(error), "partial": partial},
        )
        raise
    add(costs, "fit", receipt["costs"])
    pin = write(output / (name + "_RECEIPT.json.gz"), receipt)
    receipts[name] = {"receipt_pin": pin, "costs_already_in_total": True}
    arrays(output / (name + "_MODEL.npz"), **module.arrays(model))
    return model, receipt


def failure_prefix(output, batch, costs):
    parent = changed.initial_pair(84037, l2=0.1)
    before = changed.pair_identity(parent)
    method = changed.Model.fit_step

    def injected(*args, **kwargs):
        raise RuntimeError("declared fixture interruption at GRU fit_step entry")

    write(
        output / "FAILURE_FIXTURE_INTENT.json",
        {
            "parent": before,
            "injection": "GRU fit_step entry after the actual MEM update",
            "expected_completed_mem_updates": 1,
            "automatic_retry": False,
        },
    )
    changed.Model.fit_step = injected
    failure = None
    try:
        changed.fit_pair(parent, batch, 3, "parallel_joint", Budget(72, 10000000))
    except changed.CandidateFailure as error:
        failure = error
    finally:
        changed.Model.fit_step = method
    if failure is None:
        raise AssertionError("declared GRU interruption did not occur")
    retained = absorb_failure(costs, failure, "fit")
    pin = write(output / "FAILURE_FIXTURE_RECEIPT.json.gz", retained)
    row = failure.receipt
    known = row["costs"]
    expected = {
        "dense_mac": 1287 * batch.rows + 24,
        "gradient_loss_rows": batch.rows,
        "mem_updates": 1,
        "incomplete_calls": 1,
        "incomplete_dense_mac_upper_bound": 3187 * batch.rows + 556,
    }
    if any(known.get(key) != value for key, value in expected.items()):
        raise AssertionError("actual MEM prefix or incomplete GRU bound was lost")
    if (
        not row["parent_unchanged"]
        or changed.pair_identity(parent) != before
        or row["completed_iterations"]
    ):
        raise AssertionError(
            "failure changed the parent or claimed a completed iteration"
        )
    if (
        known.get("pred_gradient_calls", 0) != 0
        or known.get("pred_adam_updates", 0) != 0
    ):
        raise AssertionError("interrupted GRU was counted as completed")
    return {
        "receipt_pin": pin,
        "known_completed_and_incomplete": expected,
        "costs_already_in_total": True,
        "scope": "Declared interruption fixture; incomplete bound is not completed MAC.",
    }


def run(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    start, costs, counters, receipts = clock(), {}, {}, {}
    write(
        output / "INTENT.json",
        {
            "fixture": True,
            "study_samples": 0,
            "constructed_fixture_labels": 12,
            "native_calls": 0,
            "orders": ["parallel_joint", "coupled_joint"],
            "cycles": 3,
            "formal_generator_called": False,
            "automatic_retry": False,
        },
    )
    try:
        batch = data()
        arrays(
            output / "INPUT.npz",
            episodes=batch.episodes,
            labels=batch.labels,
            weights=batch.weights,
            mem_features=batch.mem_features,
        )
        for order in ("parallel_joint", "coupled_joint"):
            a, old = fitted(
                output,
                order + "_old",
                original,
                original.initial_pair(84037),
                batch,
                order,
                costs,
                receipts,
            )
            b, new = fitted(
                output,
                order + "_zero",
                changed,
                changed.initial_pair(84037),
                batch,
                order,
                costs,
                receipts,
            )
            aa, bb = original.arrays(a), changed.arrays(b)
            if set(aa) != set(bb) or any(
                aa[k].tobytes() != bb[k].tobytes() for k in aa
            ):
                raise AssertionError(
                    "zero factor changed original parameter/Adam bytes"
                )
            if new["costs"]["dense_mac"] != old["costs"]["dense_mac"] + 302:
                raise AssertionError(
                    "zero factor changed more than terminal diagnostic norm cost"
                )
            parent = changed.initial_pair(84037, l2=0.1)
            before = changed.pair_identity(parent)
            candidate, regularized = fitted(
                output,
                order + "_regularized",
                changed,
                parent,
                batch,
                order,
                costs,
                receipts,
            )
            if changed.pair_identity(parent) != before:
                raise AssertionError("source changed")
            if (
                abs(
                    regularized["final"]["objective"]
                    - objective(candidate, batch, counters)
                )
                > 1e-13
            ):
                raise AssertionError("terminal full objective differs")
            if regularized["costs"]["dense_mac"] != new["costs"]["dense_mac"] + 906:
                raise AssertionError("penalty dot cost differs")
            for row in regularized["iterations"]:
                expected = (
                    row["mem_before"] if order == "parallel_joint" else row["mem_after"]
                )
                if row["pred_peer_mem_identity"] != expected:
                    raise AssertionError("updated/old peer mismatch")
        failed = failure_prefix(output, batch, costs)
        derivative = finite_difference(batch, output, counters)
        barriers = barrier_fixture(output, output.parent)
        record = {
            "status": "PASS",
            "fixture": True,
            "study_samples": 0,
            "constructed_fixture_labels": 12,
            "native_calls": 0,
            "derivative": derivative,
            "failure_prefix": failed,
            "barrier_fixture": barriers,
            "receipts": receipts,
            "costs": costs,
            "diagnostic_counters": counters,
            "timing": timing(start),
            "scope": "Fixed functional checks; declared fit MAC and diagnostic call counters, not all copies/IO; no quality evidence.",
        }
        pin = write(output / "RESULT.json", record)
        return {"status": "PASS", "path": str(output / "RESULT.json"), "sha256": pin}
    except Exception as error:
        write(
            output / "FAILURE.json",
            {
                "status": "failed",
                "error": repr(error),
                "costs": costs,
                "diagnostic_counters": counters,
                "receipts": receipts,
                "timing": timing(start),
                "automatic_retry": False,
            },
        )
        raise
