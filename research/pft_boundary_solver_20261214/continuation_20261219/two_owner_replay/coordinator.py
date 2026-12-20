"""Frozen coordinator for a numeric two-owner replay; no owner connection code.

The SPD solve consumes the actual returned small Grams. The independent final
check reads the private original D, concatenates returned owner actions, and
checks the original action equation. It does not replace either owner's work.
"""

import argparse
import hashlib
import json
import math
import platform
import resource
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from owner_worker import canonical, digest, run as owner_run


INPUT_SHA256 = "88cea33b215e46b736486b2270e7f4b3adb21241e72ef22f7ccea55e892fffa8"
SOURCE_COMMIT = "9c214f2933d48e2bddb15534040437ea9d6b1990"
BRIDGE_SHA256 = "8560bc632667061bf0fcd309a0179568d7c5809496a7f33def31f46a1c8a7bcc"
OWNERS = ("owner0", "owner1")


def save_new(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def decode(record):
    arrays = {}
    for name, item in record["arrays"].items():
        value = np.asarray(item["values"], dtype=np.dtype(item["dtype"]))
        if list(value.shape) != item["shape"] or digest(value.tobytes(order="C")) != item["c_order_bytes_sha256"]:
            raise ValueError("source array identity mismatch: " + name)
        if not np.isfinite(value).all():
            raise ValueError("nonfinite source array")
        arrays[name] = value
    return arrays


def source_stages(path):
    raw = path.read_bytes()
    if digest(raw) != INPUT_SHA256:
        raise ValueError("unexpected source payload")
    payload = json.loads(raw)
    if payload["source_commit"] != SOURCE_COMMIT:
        raise ValueError("unexpected source commit")
    stages = []
    for case in ("gpt", "pythia"):
        ref = decode(payload["datasets"][case]["reference"])
        pol = decode(payload["datasets"][case]["policy"])
        if ref["J"].shape != (6, 2, 116) or pol["P"].shape != (6, 2, 2):
            raise ValueError("unexpected archive dimensions")
        for k in range(5):
            d = .01 * ref["J"][k + 1]
            p, ell, f = pol["P"][k + 1], pol["ell"][k + 1], ref["F"][k]
            b = ref["B"][k]
            if np.linalg.norm(b.T @ b - np.eye(2)) > 1e-10 or np.linalg.norm(ref["D"][k] @ b.T - d) > 1e-10:
                raise ValueError("archive lift mismatch")
            expected = np.column_stack((-b @ pol["K"][k], b @ pol["v"][k]))
            stages.append({"id": case + "/" + str(k), "D": d, "P": p,
                           "q": np.column_stack((p @ f, ell)), "expected": expected})
    return stages


def norms(value):
    scale = np.max(np.abs(value), axis=0)
    unit = np.divide(value, scale, out=np.zeros_like(value), where=scale > 0)
    return scale * np.linalg.norm(unit, axis=0)


def relative(top, bottom):
    top, bottom = np.asarray(top), np.asarray(bottom)
    out = np.divide(top, bottom, out=np.full_like(top, np.inf), where=bottom > 0)
    out[(top == 0) & (bottom == 0)] = 0
    return out


def difference(actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ValueError("invalid comparison shapes or numbers")
    delta = actual - expected
    norm = float(np.linalg.norm(expected))
    absolute = float(np.max(np.abs(delta)))
    rel = float(np.linalg.norm(delta) / norm) if norm else absolute
    if not math.isfinite(absolute) or not math.isfinite(rel):
        raise ValueError("nonfinite comparison")
    return {"max_absolute": absolute, "relative_frobenius": rel}


def finite_matrix(value, shape):
    out = np.asarray(value, dtype=np.float64)
    if out.shape != shape or not np.isfinite(out).all():
        raise ValueError("unexpected returned matrix")
    return out


def summed(terms):
    return np.array([[math.fsum(float(t[i, j]) for t in terms) for j in range(terms[0].shape[1])]
                     for i in range(terms[0].shape[0])])


def solve_from_grams(grams, p, q, protocol):
    """Same D-range SPD algebra as the pinned bridge, using returned Grams."""
    gram = summed(grams)
    eps = np.finfo(float).eps
    for value, label in [(gram, "Gram"), (p, "P")]:
        if value.shape != (2, 2) or not np.isfinite(value).all():
            raise ValueError("invalid " + label)
        tol = 128 * eps * max(1.0, np.linalg.norm(value, 2))
        if not math.isfinite(tol) or np.linalg.norm(value - value.T, 2) > tol:
            raise ValueError("asymmetric " + label)
        if np.linalg.eigvalsh((value + value.T) / 2)[0] < -tol:
            raise ValueError("indefinite " + label)
    gram = (gram + gram.T) / 2
    psym = (p + p.T) / 2
    eigen, basis = np.linalg.eigh(gram)
    keep = eigen > protocol["rank_relative_tolerance"] * max(0.0, float(eigen[-1]))
    a = protocol["effort"]
    if not np.any(keep):
        dual = np.zeros_like(q)
        condition = 1.0
    else:
        root = basis[:, keep] * np.sqrt(eigen[keep])
        inverse_root = basis[:, keep] / np.sqrt(eigen[keep])
        small = a * np.eye(np.count_nonzero(keep)) + root.T @ psym @ root
        lower = np.linalg.cholesky((small + small.T) / 2)
        dual = inverse_root @ np.linalg.solve(lower.T, np.linalg.solve(lower, root.T @ q))
        condition = float(np.linalg.cond(small))
    shift = -gram @ dual
    q_effective = q + p @ shift
    if not all(np.isfinite(x).all() for x in (dual, shift, q_effective)):
        raise ValueError("nonfinite coordinator solve")
    return dual, shift, q_effective, {"retained_rank": int(np.count_nonzero(keep)),
                                    "condition_number": condition}


def check_result(result, phase, owner, shard_raw, protocol_raw, expected_stage_ids, source_sha, message_raw=None):
    if result["schema"] != "hepta.pft.numeric-owner-result.v1" or result["owner"] != owner or result["phase"] != phase:
        raise ValueError("unexpected returned identity")
    if result["protocol_sha256"] != digest(protocol_raw) or result["raw_input_sha256"] != digest(shard_raw):
        raise ValueError("returned input pin mismatch")
    if result["raw_input_bytes"] != len(shard_raw) or [x["id"] for x in result["stages"]] != expected_stage_ids:
        raise ValueError("returned shape or stage mismatch")
    if source_sha is not None and result["worker_source_sha256"] != source_sha:
        raise ValueError("unexpected executed source")
    if phase == 2 and result["message_sha256"] != digest(message_raw):
        raise ValueError("returned message mismatch")


def coordinate(stages, phase1, shard_raws, protocol_raw, phase1_raws, source_sha=None):
    protocol = json.loads(protocol_raw)
    for owner in OWNERS:
        check_result(phase1[owner], 1, owner, shard_raws[owner], protocol_raw, protocol["stage_ids"], source_sha)
    msgs = {owner: {"schema": "hepta.pft.numeric-owner-message.v1", "owner": owner,
                   "protocol_sha256": digest(protocol_raw), "shard_sha256": digest(shard_raws[owner]),
                   "phase1_result_sha256": {other: digest(phase1_raws[other]) for other in OWNERS},
                   "stages": []} for owner in OWNERS}
    diagnostics = []
    start = time.perf_counter()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    for k, stage in enumerate(stages):
        grams = [finite_matrix(phase1[owner]["stages"][k]["gram"], (2, 2)) for owner in OWNERS]
        dual, shift, q_effective, info = solve_from_grams(grams, stage["P"], stage["q"], protocol)
        for owner in OWNERS:
            msgs[owner]["stages"].append({"id": stage["id"], "dual": dual.tolist(), "q_effective": q_effective.tolist()})
        diagnostics.append({"id": stage["id"], "predicted_shift": shift.tolist(), **info})
    after = resource.getrusage(resource.RUSAGE_SELF)
    cost = {"spd_compute_wall_seconds": time.perf_counter() - start,
            "spd_compute_cpu_user_seconds": after.ru_utime - usage.ru_utime,
            "spd_compute_cpu_system_seconds": after.ru_stime - usage.ru_stime}
    return msgs, diagnostics, cost


def verify(stages, phase1, phase2, messages, shard_raws, protocol_raw, coord, source_sha=None):
    protocol = json.loads(protocol_raw)
    for owner in OWNERS:
        check_result(phase2[owner], 2, owner, shard_raws[owner], protocol_raw,
                     protocol["stage_ids"], source_sha, canonical(messages[owner]))
    result = []
    start = time.perf_counter()
    for k, stage in enumerate(stages):
        d, p, q = stage["D"], stage["P"], stage["q"]
        a = protocol["effort"]
        actions = [finite_matrix(phase2[owner]["stages"][k]["actions"], (58, 3)) for owner in OWNERS]
        shifts = [finite_matrix(phase2[owner]["stages"][k]["shift"], (2, 3)) for owner in OWNERS]
        full = np.vstack(actions)
        actual_shift = d @ full
        returned_shift = summed(shifts)
        predicted_shift = np.asarray(coord[k]["predicted_shift"])
        initial = d.T @ q
        gradient = a * full + d.T @ (q + p @ actual_shift)
        gram = d @ d.T
        curvature_floor = a + min(0.0, float(np.linalg.eigvalsh((p + p.T) / 2)[0])) * float(np.linalg.eigvalsh(gram)[-1])
        if curvature_floor <= 0:
            raise ValueError("nonpositive actual strong-convexity floor")
        relative_gradient = relative(norms(gradient), norms(initial))
        relative_action_bound = relative(norms(gradient) / curvature_floor, norms(full))
        dense = np.linalg.solve(a * np.eye(116) + d.T @ p @ d, -initial)
        comps = {"archive_lift": difference(full, stage["expected"]),
                 "independent_dense_solve": difference(full, dense),
                 "returned_shift_vs_original_D_action": difference(returned_shift, actual_shift),
                 "returned_shift_vs_gram_prediction": difference(returned_shift, predicted_shift),
                 "returned_gram_vs_original_D": difference(summed([np.asarray(phase1[o]["stages"][k]["gram"]) for o in OWNERS]), gram)}
        owner_checks = []
        for owner_index, owner in enumerate(OWNERS):
            part = d[:, 58 * owner_index:58 * (owner_index + 1)]
            effective = np.asarray(messages[owner]["stages"][k]["q_effective"])
            recorded = np.asarray(phase2[owner]["stages"][k]["residual_norm_using_supplied_q_effective"])
            recomputed = norms(a * actions[owner_index] + part.T @ effective)
            owner_checks.append({"owner": owner,
                                 "shift_reconstruction": difference(shifts[owner_index], part @ actions[owner_index]),
                                 "reported_local_residual_norm": recorded.tolist(),
                                 "independent_local_residual_norm": recomputed.tolist()})
            if np.any(np.abs(recorded - recomputed) > protocol["absolute_comparison_tolerance"]):
                raise ValueError("owner residual norm mismatch")
        all_comps = list(comps.values()) + [x["shift_reconstruction"] for x in owner_checks]
        if any(x["max_absolute"] > protocol["absolute_comparison_tolerance"] or
               x["relative_frobenius"] > protocol["relative_comparison_tolerance"] for x in all_comps):
            raise ValueError("two-owner returned-array comparison failed")
        if not np.all(relative_gradient <= protocol["relative_gradient_tolerance"]) or not np.all(relative_action_bound <= protocol["relative_action_tolerance"]):
            raise ValueError("original action equation rejected returned owner actions")
        result.append({"id": stage["id"], "comparisons": comps, "owner_checks": owner_checks,
                       "relative_original_gradient_per_rhs": relative_gradient.tolist(),
                       "relative_action_error_bound_per_rhs": relative_action_bound.tolist(),
                       "actual_action_error_bound_per_rhs": (norms(gradient) / curvature_floor).tolist(),
                       "accepted": True})
    return {"stages": result, "independent_verification_wall_seconds": time.perf_counter() - start,
            "maximum_relative_original_gradient": max(max(x["relative_original_gradient_per_rhs"]) for x in result),
            "maximum_relative_action_error_bound": max(max(x["relative_action_error_bound_per_rhs"]) for x in result),
            "maximum_archive_lift_absolute_error": max(x["comparisons"]["archive_lift"]["max_absolute"] for x in result),
            "maximum_archive_lift_relative_error": max(x["comparisons"]["archive_lift"]["relative_frobenius"] for x in result),
            "maximum_shift_prediction_relative_error": max(x["comparisons"]["returned_shift_vs_gram_prediction"]["relative_frobenius"] for x in result),
            "passed": True, "floating_point_diagnostic_only": True}


def prepare(source, private_dir, public_dir):
    stages = source_stages(source)
    protocol = {"schema": "hepta.pft.two-physical-owner-protocol.v1", "task": "pft-owner-replay-20261219-c51f8ab4",
                "source_input_sha256": INPUT_SHA256, "source_commit": SOURCE_COMMIT,
                "reference_bridge_sha256": BRIDGE_SHA256, "field_dimension": 2, "full_action_dimension": 116,
                "owners": 2, "column_partitions": {"owner0": [0, 58], "owner1": [58, 116]},
                "stage_ids": [x["id"] for x in stages], "rhs_per_stage": 3,
                "rhs_definition": "[P_next @ F, ell_next]", "action_sign": "[-lifted_K, lifted_v]",
                "step": .01, "effort_weight": .03, "effort": .0003,
                "rank_relative_tolerance": 128 * np.finfo(float).eps,
                "relative_gradient_tolerance": 1e-9, "relative_action_tolerance": 1e-7,
                "absolute_comparison_tolerance": 1e-9, "relative_comparison_tolerance": 1e-9,
                "owner_numeric_backend": "python-stdlib-math.fsum", "coordinator_numeric_backend": "numpy-float64",
                "implementation_choice": "Both owners use the same standard-library code; the existing second-host interpreter has no NumPy. No package installation or further host probe.",
                "limits_per_owner_phase": {"cpu_quota_percent": 100, "cpu_affinity_count": 1,
                                           "memory_max_bytes": 536870912, "timeout_seconds": 120},
                "scope": "Two physical owners, coordinator-mediated transport, frozen archived stages; no new model training, full Riccati recursion, privacy claim, native HIA or speedup claim.",
                "unknown_policy": "Observe original durable identity only; no alternate-key replay of unknown work."}
    protocol_raw = canonical(protocol)
    shard_raws = {}
    for owner in OWNERS:
        lo, hi = protocol["column_partitions"][owner]
        shard = {"schema": "hepta.pft.numeric-owner-shard.v1", "owner": owner,
                 "source_input_sha256": INPUT_SHA256, "column_range": [lo, hi],
                 "stages": [{"id": s["id"], "D": s["D"][:, lo:hi].tolist()} for s in stages]}
        shard_raws[owner] = canonical(shard)
    # Actual archived matrices, with the same owner implementation, before freezing.
    phase1 = {o: owner_run(1, shard_raws[o], protocol_raw) for o in OWNERS}
    phase1_raws = {o: canonical(phase1[o]) for o in OWNERS}
    messages, diagnostics, cost = coordinate(stages, phase1, shard_raws, protocol_raw, phase1_raws)
    phase2 = {o: owner_run(2, shard_raws[o], protocol_raw, canonical(messages[o])) for o in OWNERS}
    preflight = verify(stages, phase1, phase2, messages, shard_raws, protocol_raw, diagnostics)
    preflight["scope"] = "Local preflight of the actual 10 archived stages; not the physical-host result."
    public_dir.mkdir(parents=True, exist_ok=True)
    private_dir.mkdir(parents=True, exist_ok=True)
    save_new(public_dir / "PROTOCOL_FROZEN.json", protocol_raw)
    for owner in OWNERS:
        save_new(private_dir / (owner + "_shard.json"), shard_raws[owner])
    source_names = ("owner_worker.py", "bootstrap.py", "coordinator.py")
    manifest = {"schema": "hepta.pft.two-physical-owner-freeze.v1", "protocol_sha256": digest(protocol_raw),
                "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                "source_sha256": {name: digest((Path(__file__).parent / name).read_bytes()) for name in source_names},
                "source_input_sha256": INPUT_SHA256,
                "shards": {o: {"sha256": digest(shard_raws[o]), "utf8_bytes": len(shard_raws[o]),
                               "float64_value_bytes": 10 * 2 * 58 * 8} for o in OWNERS},
                "environment": {"python": platform.python_version(), "numpy": np.__version__},
                "frozen_before_physical_owner_execution": True}
    save_new(public_dir / "FREEZE_MANIFEST.json", canonical(manifest))
    save_new(public_dir / "LOCAL_PREFLIGHT.json", canonical(preflight))
    print(json.dumps({"preflight_passed": preflight["passed"], "stages": len(stages),
                      "maximum_relative_original_gradient": preflight["maximum_relative_original_gradient"],
                      "maximum_archive_lift_absolute_error": preflight["maximum_archive_lift_absolute_error"],
                      "manifest_sha256": digest(canonical(manifest))}, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "coordinate", "verify"])
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--public-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source, args.private_dir, args.public_dir)
        return
    protocol_raw = (args.public_dir / "PROTOCOL_FROZEN.json").read_bytes()
    manifest = json.loads((args.public_dir / "FREEZE_MANIFEST.json").read_bytes())
    if digest(protocol_raw) != manifest["protocol_sha256"]:
        raise ValueError("frozen protocol changed")
    for name, expected in manifest["source_sha256"].items():
        if digest((Path(__file__).parent / name).read_bytes()) != expected:
            raise ValueError("frozen source changed")
    shard_raws = {o: (args.private_dir / (o + "_shard.json")).read_bytes() for o in OWNERS}
    if any(digest(shard_raws[o]) != manifest["shards"][o]["sha256"] for o in OWNERS):
        raise ValueError("frozen shard changed")
    stages = source_stages(args.source)
    phase1_raws = {o: (args.private_dir / (o + "_phase1_result.json")).read_bytes() for o in OWNERS}
    phase1 = {o: json.loads(phase1_raws[o]) for o in OWNERS}
    source_sha = manifest["source_sha256"]["owner_worker.py"]
    if args.command == "coordinate":
        messages, diagnostics, cost = coordinate(stages, phase1, shard_raws, protocol_raw, phase1_raws, source_sha)
        message_hashes = {}
        for owner in OWNERS:
            raw = canonical(messages[owner])
            save_new(args.private_dir / (owner + "_phase2_message.json"), raw)
            message_hashes[owner] = {"sha256": digest(raw), "utf8_bytes": len(raw)}
        save_new(args.private_dir / "COORDINATOR_PRIVATE.json", canonical({"diagnostics": diagnostics, "cost": cost}))
        save_new(args.public_dir / "PHASE2_INPUTS_FROZEN.json", canonical({"phase1_result_sha256": {o: digest(phase1_raws[o]) for o in OWNERS},
                    "messages": message_hashes, "cost": cost, "frozen_before_phase2_execution": True}))
        print(json.dumps({"phase2_inputs_frozen": True, **cost}))
    else:
        phase2 = {o: json.loads((args.private_dir / (o + "_phase2_result.json")).read_bytes()) for o in OWNERS}
        messages = {o: json.loads((args.private_dir / (o + "_phase2_message.json")).read_bytes()) for o in OWNERS}
        coord = json.loads((args.private_dir / "COORDINATOR_PRIVATE.json").read_bytes())["diagnostics"]
        result = verify(stages, phase1, phase2, messages, shard_raws, protocol_raw, coord, source_sha)
        save_new(args.public_dir / "NUMERICAL_VERIFICATION.json", canonical(result))
        print(json.dumps({k: v for k, v in result.items() if k != "stages"}, indent=2))


if __name__ == "__main__":
    main()
