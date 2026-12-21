"""Score already-closed public outputs; never import generation or Torch.

Expected laws use static fixed comparators; actual paths use actual comparators.
This mapping is fixed before evaluation and is implemented in score_stats.
"""
import datetime
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np

from baseline_gate import retained_scores
from eval_common import (HERE, INPUT_SHA, OLD_SCORE_MANIFEST, OLD_SCORE_RECEIPT, PLAN, POLICIES, REFERENCE, SEEDS, TARGET_SHA,
    arrays, close_output, closed, dump, identity, npz, parser, require, source_gate)
from score_stats import METRICS, ROUTES, modes, tables

WIDTHS = (10, 100, 100, 10, 100)
COSTS = np.array([6080, 9568, 14496, 11296, 14496], dtype=np.int64)


def export_gate(args, sources):
    require(identity(args.export_receipt)["sha256"] == args.export_receipt_sha256, "Export receipt changed")
    receipt = json.loads(args.export_receipt.read_bytes())
    require(receipt["schema"] == "hepta.selected-trajectory-evaluation.export-exit.v1"
        and receipt["actual_exit_code"] == 0 and receipt["terminal_state"] == "succeeded"
        and all(receipt[key] is True for key in ("output_complete", "output_durable", "exit_confirmed"))
        and receipt["source_freeze_sha256"] == args.freeze_sha256
        and receipt["source_publication"] == args.publication, "A matching real export exit is required")
    files = closed(args.export, receipt["export_manifest_sha256"])
    require(identity(args.export / "RESULT.json")["sha256"] == receipt["export_result_sha256"], "Export result changed")
    result = json.loads((args.export / "RESULT.json").read_bytes())
    expected = [f"{seed}_{policy}" for seed in SEEDS for policy in POLICIES]
    require(result["schema"] == "hepta.selected-trajectory-evaluation.export.v1" and result["passed"] is True
        and result["exit_code"] == 0 and result["publication"] == args.publication and result["plan"] == PLAN
        and result["source_freeze_sha256"] == args.freeze_sha256 and result["completed"] == expected
        and set(result["policies"]) == set(expected) and result["targets_opened"] is False
        and result["test_or_external_opened"] is False and result["training_artifacts_unchanged"] is True,
        "Export did not close the fixed target-blind inventory")
    require(result["source_before"] == result["source_after"]
        and set(result["source_before"]) == set(sources) | {"reference"}
        and all(result["source_before"][name] == value for name, value in sources.items())
        and set(result["source_before"]["reference"]) == set(REFERENCE)
        and all(result["source_before"]["reference"][name]["sha256"] == digest for name, digest in REFERENCE.items())
        and result["input_before"] == result["input_after"] and result["input_before"]["sha256"] == INPUT_SHA,
        "Export source or public-input identity differs")
    for seed in SEEDS:
        for policy in POLICIES:
            key = f"{seed}_{policy}"
            info, folder = result["policies"][key], args.export / key
            closed(folder, files[key + "/MANIFEST.json"]["sha256"])
            require(info == json.loads((folder / "RESULT.json").read_bytes()) and info["passed"] is True
                and info["seed"] == seed and info["policy"] == policy and info["actual_paths"] == 359
                and info["static"] == (policy in ("static_T", "initial_static_T")), "Policy export incomplete")
            require(len(info["law_batches"]) == 6, "Incomplete law batches")
            for batch, offset in zip(info["law_batches"], range(0, 359, 64)):
                name = f"law_{offset:04d}.npz"
                require(batch == dict(file=name, offset=offset, rows=min(64, 359-offset),
                    identity=files[key + "/" + name]), "Law batch position or identity changed")
    data = arrays(args.export / "input_ids.npz")
    require(set(data) == {"id"}, "Unexpected identifier archive fields")
    ids = data["id"]
    require(ids.dtype == np.int64 and ids.shape == (359,) and len(np.unique(ids)) == 359
            and ((ids >= 0) & (ids < 1797)).all(), "Invalid exported input identifiers")
    return receipt, result, files, ids


def floating(value, shape, name, unit_interval=False):
    require(value.dtype == np.float64 and value.shape == shape and np.isfinite(value).all(), "Invalid F64 " + name)
    if unit_interval:
        require(((value >= 0) & (value <= 1)).all(), "Range error in " + name)


def image_error(images, target):
    clean = target.reshape((len(target),) + (1,) * (images.ndim - 2) + (64,))
    weights = 1.0 + 3.0 * clean
    return (((images - clean) ** 2) * weights).sum(-1) / weights.sum(-1)


def leaf_payoffs(packed, target, labels, static):
    n = len(target)
    floating(packed["image0"], (n, 64), "image0", True)
    floating(packed["p0"], (n, 10), "p0", True)
    floating(packed["pt"], (n, 10, 10), "pt", True)
    correct0 = (np.arange(10)[None, :] == labels[:, None]).astype(np.float64)
    correct1 = np.broadcast_to(correct0[:, None, :], (n, 10, 10)).reshape(n, 100)
    error0 = image_error(packed["image0"], target)
    error_t = np.broadcast_to(error0[:, None], (n, 100))
    if static:
        return correct1, error_t
    floating(packed["image_i"], (n, 10, 64), "image_i", True)
    floating(packed["image_ti"], (n, 10, 64), "image_ti", True)
    for name, shape in (("pit", (n, 10, 10)), ("a0", (n, 10, 3)),
                        ("at", (n, 10, 10, 3)), ("ai", (n, 10, 3))):
        floating(packed[name], shape, name, True)
    error_i, error_ti = image_error(packed["image_i"], target), image_error(packed["image_ti"], target)
    # In row-major (i,j) order, I keeps image indexed by i; TI uses image indexed by j.
    errors = (np.broadcast_to(error0[:, None], (n, 10)), error_t,
              np.broadcast_to(error_ti[:, None, :], (n, 10, 10)).reshape(n, 100), error_i,
              np.broadcast_to(error_i[:, :, None], (n, 10, 10)).reshape(n, 100))
    return np.concatenate((correct0, correct1, correct1, correct0, correct1), -1), np.concatenate(errors, -1)


def validate_metrics(values, n):
    require(set(values) == set(METRICS) | {"route_probability"}, "Metric inventory differs")
    for key in METRICS:
        floating(values[key], (n,), key)
    floating(values["route_probability"], (n, 5), "route_probability")
    require(np.max(np.abs(values["route_probability"].sum(-1) - 1)) <= PLAN["mass_atol"]
            and (values["route_probability"] >= 0).all()
            and ((values["macs"] >= 0) & (values["macs"] <= 18000)).all(), "Invalid scoring mass or cost")


def law_scores(packed, target, labels, ids, static):
    base = {"id", "image0", "p0", "pt", "route_macs"}
    wanted = base | ({"mass_fixed"} if static else
        {"mass_stochastic", "mass_greedy", "image_i", "image_ti", "pit", "a0", "at", "ai"})
    require(set(packed) == wanted and packed["id"].dtype == np.int64
            and np.array_equal(packed["id"], ids), "Law members or input order differ")
    costs = np.full(100, 8992, dtype=np.int64) if static else np.repeat(COSTS, WIDTHS)
    require(packed["route_macs"].dtype == np.int64 and np.array_equal(packed["route_macs"], costs), "Route cost changed")
    correct, errors = leaf_payoffs(packed, target, labels, static)
    routes = np.ones(100, dtype=np.int64) if static else np.repeat(np.arange(5), WIDTHS)
    output = {}
    for mode in (("fixed",) if static else ("stochastic", "greedy")):
        mass = packed["mass_" + mode]
        floating(mass, (len(ids), len(costs)), "mass_" + mode)
        require((mass >= 0).all() and np.max(np.abs(mass.sum(-1)-1)) <= PLAN["mass_atol"], "Invalid law")
        quality = (mass * correct * (1.0 - errors)).sum(-1)
        macs = np.full(len(ids), 8992.0) if static else (mass * costs).sum(-1)
        output[mode] = dict(quality=quality, utility=quality-PLAN["fee"]*macs, macs=macs,
            text_accuracy=(mass*correct).sum(-1), foreground_mse=(mass*errors).sum(-1),
            route_probability=np.stack([mass[:, routes == route].sum(-1) for route in range(5)], -1))
        validate_metrics(output[mode], len(ids))
    return output


def actual_scores(samples, target, labels, ids, info):
    n = len(ids)
    require(set(samples) == {"id", "token", "image", "macs", "route"}, "Unexpected sampled output fields")
    for key in ("id", "token", "macs", "route"):
        require(samples[key].dtype == np.int64 and samples[key].shape == (n,), "Invalid sample integer array")
    require(np.array_equal(samples["id"], ids) and np.isin(samples["token"], np.arange(10)).all()
            and np.isin(samples["route"], np.arange(5)).all(), "Invalid sampled identity or category")
    floating(samples["image"], (n, 64), "actual image", True)
    expected = np.full(n, 8992, dtype=np.int64) if info["static"] else COSTS[samples["route"]]
    require(np.array_equal(samples["macs"], expected) and (not info["static"] or (samples["route"] == 1).all())
        and info["policy_macs"] == int(samples["macs"].sum())
        and info["route_counts"] == {route: int(np.count_nonzero(samples["route"] == i)) for i, route in enumerate(ROUTES)},
        "Actual-path cost or route ledger differs")
    accuracy = (samples["token"] == labels).astype(np.float64)
    error, macs = image_error(samples["image"], target), samples["macs"].astype(np.float64)
    quality = accuracy * (1.0-error)
    result = dict(quality=quality, utility=quality-PLAN["fee"]*macs, macs=macs,
        text_accuracy=accuracy, foreground_mse=error, route_probability=np.eye(5)[samples["route"]])
    validate_metrics(result, n)
    return result


def score_policy(args, seed, policy, info, target, labels, ids, record):
    folder = args.export / f"{seed}_{policy}"
    selected_modes = modes(policy)
    chunks = {mode: {key: [] for key in (*METRICS, "route_probability")} for mode in selected_modes if mode != "actual"}
    for batch in info["law_batches"]:
        start, stop = batch["offset"], batch["offset"] + batch["rows"]
        record["active"] = dict(seed=seed, policy=policy, stage="law", offset=start)
        values = law_scores(arrays(folder / batch["file"]), target[start:stop], labels[start:stop], ids[start:stop], info["static"])
        for mode, row in values.items():
            for key, value in row.items():
                chunks[mode][key].append(value)
        record["law_batches_scored"] += 1
    result = {mode: {key: np.concatenate(parts) for key, parts in values.items()} for mode, values in chunks.items()}
    record["active"] = dict(seed=seed, policy=policy, stage="actual")
    result["actual"] = actual_scores(arrays(folder / "samples.npz"), target, labels, ids, info)
    record["actual_paths_scored"] += len(ids)
    require(set(result) == set(selected_modes), "Scored modes differ")
    for mode, values in result.items():
        validate_metrics(values, 359)
        npz(args.output / "per_input" / f"{seed}_{policy}_{mode}.npz", dict(id=ids, label=labels, **values))
    return result


def main():
    options = parser(__doc__)
    for name in ("export", "export-receipt", "targets", "baselines", "baseline-receipt"):
        options.add_argument("--" + name, type=Path, required=True)
    options.add_argument("--export-receipt-sha256", required=True)
    args = options.parse_args()
    require(all(not args.output.resolve().is_relative_to(p.resolve())
                for p in (HERE, args.export, args.baselines, args.targets.parent)), "Score output must be isolated")
    args.output.mkdir(parents=True, exist_ok=False)
    started, code, receipt, files = time.monotonic(), 1, None, None
    record = dict(schema="hepta.selected-trajectory-evaluation.score.v1", publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, plan=PLAN, targets_opened=False,
        target_gate_preceded_by_complete_export=False, completed=[], law_batches_scored=0, actual_paths_scored=0,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), model_executed=False,
        training_performed=False, automatic_retry=False, python=sys.version, numpy=np.__version__)
    try:
        require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Invalid publication")
        record["source_before"] = source_gate(args.freeze_sha256)
        receipt, export, files, ids = export_gate(args, record["source_before"])
        record.update(export_execution=receipt, export_members=len(files), target_gate_preceded_by_complete_export=True)
        dump(args.output / "START.json", record)
        record["targets_opened"] = True
        record["target_before"] = identity(args.targets)
        require(record["target_before"]["sha256"] == TARGET_SHA, "Validation target identity changed")
        data = arrays(args.targets)
        require(set(data) == {"target", "label", "id"} and data["target"].dtype == np.float32
            and data["target"].shape == (359, 64) and np.isfinite(data["target"]).all()
            and ((data["target"] >= 0) & (data["target"] <= 1)).all()
            and data["label"].dtype == np.int64 and data["label"].shape == (359,)
            and np.isin(data["label"], np.arange(10)).all() and data["id"].dtype == np.int64
            and np.array_equal(data["id"], ids), "Target fields or original input order differ")
        target, labels, scores = data["target"].astype(np.float64), data["label"], {}
        retained, record["baseline_evidence"] = retained_scores(args.baselines, args.baseline_receipt, ids, labels)
        (args.output / "per_input").mkdir()
        for seed in SEEDS:
            for policy in POLICIES:
                key = f"{seed}_{policy}"
                values = score_policy(args, seed, policy, export["policies"][key], target, labels, ids, record)
                scores.update({(seed, policy, mode): row for mode, row in values.items()})
                record["completed"].append(key)
                print(json.dumps(dict(scored_policy=key, modes=list(values))), flush=True)
        require(record["law_batches_scored"] == 54 and record["actual_paths_scored"] == 3231, "Scoring incomplete")
        record["tables"] = tables(args.output, scores, retained, ids, labels,
                                  export["training_gate"], record["baseline_evidence"])
        record.update(per_input_groups=len(scores), input_ids=ids.tolist(), validation_previously_used=True,
            no_validation_selection=True, inference_latency_claimed=False)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        record["source_after"] = source_gate(args.freeze_sha256)
        require(record["source_before"] == record["source_after"], "Scoring source changed")
        if receipt is not None:
            require(closed(args.export, receipt["export_manifest_sha256"]) == files
                and identity(args.export_receipt)["sha256"] == args.export_receipt_sha256, "Export or receipt changed during scoring")
            record["export_unchanged"] = True
        if "baseline_evidence" in record:
            closed(args.baselines, OLD_SCORE_MANIFEST)
            require(identity(args.baseline_receipt)["sha256"] == OLD_SCORE_RECEIPT, "Retained score receipt changed")
            record["retained_scores_unchanged"] = True
        if record["targets_opened"]:
            record["target_after"] = identity(args.targets)
            require(record["target_before"] == record["target_after"], "Target changed during scoring")
    except BaseException:
        code = 1
        record["identity_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic()-started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / "RESULT.json", record)
    close_output(args.output)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_policies=len(record["completed"]))), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
