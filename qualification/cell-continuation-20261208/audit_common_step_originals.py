"""Independent finite-return audit: original bytes, scalar gates, and costs.

No experiment imports, NPZ decoding, fit, gradient, or new model evaluation.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time


def metrics(value):
    risks = value["risk_per_view_family"]
    return {"J": value["J"], "view0_L": risks[0][0], "view0_N": risks[0][1],
        "view1_L": risks[1][0], "view1_N": risks[1][1], "weighted_mesh": value["mesh"]}


def main(base, destination):
    started, cpu = time.perf_counter(), time.process_time()
    base, destination = Path(base), Path(destination)
    evidence = base / "common_step_evidence_v1"
    restore = json.loads((evidence / "LOCAL_RESTORE.json").read_bytes())
    originals = {}
    for pin in restore["files"]:
        name = pin["name"]
        assert ".." not in Path(name).parts and not Path(name).is_absolute() and not name.endswith(".npz")
        raw = (evidence / name).read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (pin["bytes"], pin["sha256"])
        originals[name] = raw
    assert len(originals) == 229 and sum(map(len, originals.values())) == 7288950
    archive = "functional_K20_common_joint_finite_steps_complete_v1/"
    prefix = "functional_K20_common_joint_finite_steps_v1/results/"
    index_raw = originals[archive + "INDEX.json"]
    assert hashlib.sha256(index_raw).hexdigest() == "652372c3393f010bbd91301fbc2906cb343da58a3756d69631a415ca6d28ddd0"
    index = json.loads(index_raw)
    assert index["original_job_id"] == "1a256d936d3-e37d-1d72a"
    assert index["request_digest"] == "48cca2fd761786b7d252f8c6c5434f78ff4ad836e1cd586bcfe9164bf9506d7e"
    indexed = {row["name"]: row for row in index["members"]}
    assert len(indexed) == len(index["members"]) == 283
    for name, pin in indexed.items():
        if not name.endswith(".npz"):
            raw = originals[name]
            assert (len(raw), hashlib.sha256(raw).hexdigest()) == (pin["size"], pin["sha256"])
    assert len([name for name in indexed if name.endswith(".npz")]) == 56
    read = lambda name: json.loads(originals[name])
    result = read(prefix + "RESULTS.json")
    assert result["source_commit"] == "cefc098330bd2ba0c09fda65053cf9eebaeffe23"
    assert result["source_manifest_sha256"] == "8becbd37efb73b6c14f83d878b03de1ae8c2161fbafbe52dcfd4ee99507b896c"
    assert result["known_named_fits_including_this_run"] == 872 and result["known_block_fits_including_this_run"] == 464
    assert result["new_future_teacher_encoder_kernel_science_N"] == result["new_direction_gradient_curvature"] == 0
    assert result["prior_common_KKT_solves"] == 504 and result["original_UNKNOWN_execution_effect_and_cost"] == "UNKNOWN"
    assert result["original_UNKNOWN_directory_absent_after"] and not result["interval_certificate"]
    assert (result["authority"], result["adoption"], result["retention"]) == ("UNANCHORED", "HOLD", "NOT_ASSESSED")
    expected = [f"{s}__{m}__{backend}" for s in (930823, 930827) for m in (860201, 860203) for backend in ("hcsn", "ordinary_linear")]
    assert [row["point"] for row in result["rows"]] == expected
    alphas, protected = [.5, .25, .125, .0625, .03125], ["view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]
    outcomes, violations, counts = [], Counter(), Counter()
    for row in result["rows"]:
        old, baseline = metrics(row["original_initial"]), metrics(row["initial"]["initial"])
        assert old == baseline and all(v == 0 for v in row["initial"]["identity_linf_checks"].values())
        assert row["complete_common_direction_bytes_unchanged_after_trials"]
        assert [trial["alpha"] for trial in row["trials"]] == alphas
        accepted = []
        for trial in row["trials"]:
            actual = trial["original_J_trial"]
            candidate = metrics(actual["proposal"])
            gradient = row["initial"]["common_gradient_dot"]
            assert struct.pack("<d", actual["gradient_dot"]) == struct.pack("<d", gradient)
            assert gradient < 0 and all(math.isfinite(v) and v >= 0 for v in candidate.values())
            assert actual["armijo_c"] == 1e-4 and actual["solver"]["rank"] == 26 and actual["solver"]["numerically_full_rank"]
            assert actual["qr"]["status"] == "PASS"
            upper = {key: min(old[key], baseline[key]) for key in protected}
            rhs = min(old["J"], baseline["J"]) + 1e-4 * trial["alpha"] * gradient
            original_J_gate = candidate["J"] < baseline["J"] and candidate["J"] <= baseline["J"] + 1e-4 * trial["alpha"] * gradient
            assert actual["accepted"] == original_J_gate
            checks = {"original_J_gate": original_J_gate, "J_strictly_below_historical": candidate["J"] < old["J"],
                "J_strictly_below_reconstructed": candidate["J"] < baseline["J"], "conservative_Armijo": candidate["J"] <= rhs,
                **{key: candidate[key] <= upper[key] for key in protected}}
            assert checks == trial["checks"] and rhs == trial["conservative_Armijo_rhs"] and upper == trial["conservative_protected_upper"]
            assert trial["positive_gate_tolerance"] == 0 and not trial["common_alpha_one_ever_executed"]
            assert not trial["new_direction_or_gradient"] and not trial["numerical_interval_certificate"]
            assert all(checks.values()) == trial["joint_accepted"]
            assert trial["status"] == ("PASS_FINITE_J_AND_ALL_PROTECTIONS" if all(checks.values()) else "REJECTED_FINITE_JOINT_GATE")
            violations.update(key for key, value in checks.items() if not value)
            if trial["joint_accepted"]:
                accepted.append(trial)
        chosen = max(accepted, key=lambda trial: trial["alpha"]) if accepted else None
        assert row["selected_alpha"] == (chosen["alpha"] if chosen else None)
        assert metrics(row["final"]["final"]) == (metrics(chosen["original_J_trial"]["proposal"]) if chosen else baseline)
        for stage, value in [("initial", row["initial"]), *[(f"trial{i:02d}", t) for i, t in enumerate(row["trials"], 1)], ("final", row["final"])]:
            folder = prefix + row["point"] + "/" + stage + "/"
            manifest = read(folder + "MANIFEST.json")
            record, intent = read(folder + "RECORD.json"), read(folder + "INTENT.json")
            assert hashlib.sha256(originals[folder + "MANIFEST.json"]).hexdigest() == value["checkpoint"]["manifest_sha256"]
            assert manifest["intent_sha256"] == value["checkpoint"]["intent_sha256"]
            assert intent["point"] == row["point"] and intent["source_commit"] == result["source_commit"]
            assert record["record"] == {k: v for k, v in value.items() if k not in ("checkpoint", "cost_including_checkpoint")}
            assert set(manifest["members"]) == {"INTENT.json", "RECORD.json", "ARRAYS.npz"}
            for name, pin in manifest["members"].items():
                original = indexed[folder + name]
                assert (pin["bytes"], pin["sha256"]) == (original["size"], original["sha256"])
            assert len(record["array_index"]) == len({a["key"] for a in record["array_index"]})
            counts.update(checkpoints=1, arrays=len(record["array_index"]), array_bytes=sum(a["bytes"] for a in record["array_index"]))
        outcomes.append({"point": row["point"], "passes": len(accepted), "rejects": 5-len(accepted), "selected_alpha": row["selected_alpha"], "final": metrics(row["final"]["final"])})
    assert counts == {"checkpoints": 56, "arrays": 3592, "array_bytes": 29431648}
    assert sum(point["passes"] for point in outcomes) == 17
    assert [p["selected_alpha"] for p in outcomes] == [.5, None, .125, None, .5, None, .25, None]
    cost = result["cost_before_summary_io"]
    for key, expected in {"completed_solves": 40, "attempted_A": 40, "attempted_B": 0, "attempted_qr": 40, "attempted_rank_svd": 40, "objective_evaluations": 88, "joint_trial_accepted": 17, "joint_trial_rejected": 23, "joint_point_numeric_stops": 0, "selected_points": 4}.items():
        assert cost[key] == expected
    assert all(cost.get(key, 0) <= cap for key, cap in result["caps"].items())
    ratios = []
    for h, o in zip(result["rows"][::2], result["rows"][1::2], strict=True):
        ratios.append({"seed": h["seed"], "model": h["model"], "H_over_ordinary_L_N": [a/b for a, b in zip(h["final"]["final"]["risk_per_family"], o["final"]["final"]["risk_per_family"], strict=True)]})
    output = {"schema": "hepta.root-independent-common-finite-original-audit.v1", "status": "PASS", "metadata_members": len(originals), "metadata_bytes": sum(map(len, originals.values())), "counts": dict(counts), "points": outcomes, "failed_gate_counts": dict(violations), "absolute_error_ratios": ratios, "original_predictive_fits_known": 872, "old_unknown_cost": "UNKNOWN", "local_NPZ_reads": 0, "new_fits_or_model_evaluations": 0, "new_science_N": 0, "wall_seconds": time.perf_counter()-started, "CPU_seconds": time.process_time()-cpu}
    with destination.open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in output.items() if key != "points"}))


if __name__ == "__main__":
    main(*sys.argv[1:])
