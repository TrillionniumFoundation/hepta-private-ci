"""Read-only arithmetic audit of the already completed v5 confirmation.

This imports no study/model code, generates no data and performs no training.
The output is a new descriptive receipt, never a replacement scientific result.
"""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import platform


PINS = {
    "cold-once/confirmation/RESULT.json": "f4173959c64300f639256a54822369e62416bf1e4d6a59275516ca40d2b132d6",
    "cold-once/COLD_VERIFY.json": "2b4da97afee339b73689164380eb6fa2ab49ebf404435c8e88ba1673e4e14fef",
    "fit0/image/source/research/seven_cell_audit_20261219/joint_continual_protocol_v2.json": "4a404c75cb668f6eb11cefef336c86469e3e692e30156237b5b6d45726153c3e",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_json(path, expected, seen):
    raw = path.read_bytes()
    if sha(raw) != expected:
        raise ValueError(f"input identity mismatch: {path}")
    seen[path] = expected
    return json.loads(raw)


def mean(values):
    values = list(values)
    if not values or not all(math.isfinite(x) for x in values):
        raise ValueError("empty or nonfinite descriptive sample")
    return math.fsum(values) / len(values)


def close(actual, expected):
    if not math.isclose(actual, expected, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError(f"arithmetic discrepancy: {actual} != {expected}")


def dense_only(costs):
    result = {k: v for k, v in costs.items() if k.endswith("_dense_mac")}
    if any(type(v) is not int or v < 0 for v in result.values()):
        raise ValueError("dense product counters must be nonnegative integers")
    return result


def audit(root, output):
    seen = {}
    result, verified, p = [
        checked_json(root / name, expected, seen) for name, expected in PINS.items()
    ]
    if result["inferential_claims"] or verified["inferential_claims"]:
        raise ValueError("this audit only accepts the descriptive frozen result")
    seeds, rhos, arms = p["confirmation_seeds"], p["correlations"], p["arms"]
    run = root / "cold-once/confirmation"
    expected_cases = {f"{s}-{i}" for s in seeds for i in range(len(rhos))}
    actual_cases = {path.parent.name for path in run.glob("*/CONFIRMATION.json")}
    if actual_cases != expected_cases or len(expected_cases) != 24:
        raise ValueError("incomplete or extra confirmation case")
    family = p["confirmation_families"]
    row_keys = {
        (phase, task, f)
        for phase in range(len(p["phases"]))
        for task in set(p["phases"][: phase + 1])
        for f in family
    }
    h, t = p["hidden_dim"], p["episode_length"]
    head = (h + 1) * h + 2 * h
    mem, pred = 22, 3 * t * (5 * h + h * h) + head
    pred_step = t * (30 * h + 9 * h * h) + 3 * head + 1
    batches = len(p["phases"]) * p["batches_per_phase"]
    rounds = batches - p["feedback_delay_batches"]
    train_mem = (2 * p["mem_steps"] + 2) * mem * p["train_rows"]
    train_pred = p["pred_steps"] * pred_step * p["train_rows"]
    expected_fit = {
        "online_dense_mac": batches * p["train_rows"] * (mem + pred),
        "training_dense_mac": rounds * (train_mem + train_pred),
        "gate_dense_mac": rounds * 4 * p["gate_rows"] * (mem + pred),
        "observation_dense_mac": rounds
        * p["train_rows"]
        * (mem + 3 * t * (5 * h + h * h)),
    }
    warmup = {
        "training_dense_mac": p["warmup_rows"]
        * ((2 * p["warmup_steps"] + 2) * mem + p["warmup_steps"] * pred_step),
        "initial_gate_dense_mac": p["gate_rows"] * (mem + pred),
    }
    confirm = len(row_keys) * p["confirmation_rows"] * (mem + pred)
    interaction = rounds * len(family) * 2 * p["confirmation_rows"] * (mem + pred)
    shared_confirm = len(family) * p["confirmation_rows"] * (mem + pred)
    by_seed, cases, dense_totals = (
        defaultdict(lambda: defaultdict(list)),
        [],
        defaultdict(int),
    )
    for seed in seeds:
        for rho, correlation in enumerate(rhos):
            key = f"{seed}-{rho}"
            reports = {}
            for filename in ("CONFIRMATION.json", "TRAINING_TRACE.json"):
                rel = f"{key}/{filename}"
                reports[filename] = checked_json(
                    run / rel, verified["input_sha256"][rel], seen
                )
            c, trace = reports["CONFIRMATION.json"], reports["TRAINING_TRACE.json"]
            if any(
                x["seed"] != seed or x["correlation"] != correlation for x in (c, trace)
            ):
                raise ValueError("case identity mismatch")
            if set(c["arms"]) != set(arms) or set(trace["arms"]) != set(arms):
                raise ValueError("missing or extra arm")
            if dense_only(trace["common_warmup_cost"]) != warmup:
                raise ValueError("warmup dense product count mismatch")
            if c["shared_confirmation_cost"] != {
                "confirmation_dense_mac": shared_confirm
            }:
                raise ValueError("shared confirmation count mismatch")
            item = dict(seed=seed, rho_index=rho, arm_nll={}, arm_dense_mac={})
            for arm in arms:
                a, fitted = c["arms"][arm], trace["arms"][arm]
                rows = a["rows"]
                keys = [(r["phase"], r["task"], r["family"]) for r in rows]
                if len(keys) != len(set(keys)) or set(keys) != row_keys:
                    raise ValueError("duplicate or incomplete phase/task/family rows")
                phase = [
                    mean(r["nll"] for r in rows if r["phase"] == phase)
                    for phase in range(len(p["phases"]))
                ]
                for got, original in zip(phase, a["phase_nll"], strict=True):
                    close(got, original)
                value = mean(phase)
                close(value, a["primary_nll"])
                by_seed[seed][arm].append(value)
                item["arm_nll"][arm] = value
                fit_expected = dict(expected_fit)
                if arm == "frozen":
                    fit_expected = {
                        "online_dense_mac": expected_fit["online_dense_mac"]
                    }
                if dense_only(fitted["costs"]) != fit_expected:
                    raise ValueError("fit dense product count mismatch")
                final_expected = dict(fit_expected, confirmation_dense_mac=confirm)
                if arm != "frozen":
                    final_expected["confirmation_interaction_dense_mac"] = interaction
                if dense_only(a["costs"]) != final_expected:
                    raise ValueError("final dense product count mismatch")
                if len(fitted["events"]) != (0 if arm == "frozen" else rounds):
                    raise ValueError("proposal round count mismatch")
                for event in fitted["events"]:
                    if event["training_operator_costs"] != dict(
                        mem_dense_mac=train_mem, pred_dense_mac=train_pred
                    ) or event["gate_operator_costs"] != dict(
                        mem_dense_mac=4 * mem * p["gate_rows"],
                        pred_dense_mac=4 * pred * p["gate_rows"],
                    ):
                        raise ValueError("operator cost receipt mismatch")
                item["arm_dense_mac"][arm] = dict(
                    fit=fit_expected, through_confirmation=final_expected
                )
                dense_totals[arm] += sum(final_expected.values())
            dense_totals["shared_warmup"] += sum(warmup.values())
            dense_totals["shared_confirmation"] += shared_confirm
            cases.append(item)
    seed_rows = []
    for seed in seeds:
        if any(len(by_seed[seed][arm]) != len(rhos) for arm in arms):
            raise ValueError("seed does not contain every declared correlation")
        values = {arm: mean(by_seed[seed][arm]) for arm in arms}
        seed_rows.append(
            dict(
                seed=seed,
                arms=values,
                joint_minus_enumeration=values["joint"] - values["enumeration"],
            )
        )
    for original in (result, verified):
        rows = original["seed_aggregates"]
        if len(rows) != len(seeds) or {r["seed"] for r in rows} != set(seeds):
            raise ValueError("published seed set is incomplete or duplicated")
        indexed = {r["seed"]: r for r in rows}
        for row in seed_rows:
            for arm, value in row["arms"].items():
                close(value, indexed[row["seed"]]["arms"][arm])
            close(
                row["joint_minus_enumeration"],
                indexed[row["seed"]]["joint_minus_enumeration"],
            )
        close(
            mean(r["joint_minus_enumeration"] for r in seed_rows),
            original["primary_mean_delta"],
        )
    for path, expected in seen.items():
        if sha(path.read_bytes()) != expected:
            raise ValueError("input changed during arithmetic audit")
    out = dict(
        status="READ_ONLY_DESCRIPTIVE_ARITHMETIC_VERIFIED",
        audit_script_sha256=sha(Path(__file__).read_bytes()),
        python=platform.python_version(),
        original_input_sha256={
            str(path.relative_to(root)): value for path, value in seen.items()
        },
        training_performed=False,
        labels_generated=False,
        model_forward_performed=False,
        inferential_claims=False,
        sampling_units=len(seeds),
        cases=len(cases),
        confirmation_rows_per_arm_case=len(row_keys),
        phase_panel_counts=[2, 4, 6, 6],
        seed_aggregates=seed_rows,
        grand_arm_means={
            arm: mean(row["arms"][arm] for row in seed_rows) for arm in arms
        },
        primary_mean_delta=mean(row["joint_minus_enumeration"] for row in seed_rows),
        joint_worse_seeds=sum(r["joint_minus_enumeration"] > 0 for r in seed_rows),
        joint_better_seeds=sum(r["joint_minus_enumeration"] < 0 for r in seed_rows),
        dense_mac_totals=dict(dense_totals),
        dense_mac_total=sum(dense_totals.values()),
        case_details=cases,
        fit_shard_clocks=result["fit_shard_clocks"],
        cost_scope=result["cost_scope"],
        cpu_accounting=result["cpu_accounting"],
        limits="Checks saved metric arithmetic and declared dense-product counts only. Does not replay optimizer steps, generate labels, re-run models, establish label custody, estimate energy or physical total cost, or provide statistical significance. 1e-12 is a numerical comparison tolerance, not an acceptance threshold.",
    )
    with output.open("x") as stream:
        json.dump(out, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        json.dumps(
            {
                k: out[k]
                for k in (
                    "status",
                    "cases",
                    "sampling_units",
                    "primary_mean_delta",
                    "dense_mac_total",
                )
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.root, args.output)
