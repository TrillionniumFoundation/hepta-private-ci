"""Independent byte/scalar audit of the complete fixed-grid originals.

This does not import an experiment module, open NPZ, fit, or evaluate a model.
Remote array identities are checked against the preserved complete index only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def metrics(obj):
    risks = obj["risk_per_view_family"]
    return {"J": obj["J"], "data": obj["data"], "ridge": obj["ridge"],
            "weighted_mesh": obj["mesh"], "view0_L": risks[0][0],
            "view0_N": risks[0][1], "view1_L": risks[1][0], "view1_N": risks[1][1]}


def audit(base):
    wall, cpu = time.perf_counter(), time.process_time()
    evidence = base / "joint_step_evidence_v1"
    result_prefix = "functional_K20_GN_joint_finite_steps_v1/results/"
    read_log = []

    def read(path):
        raw = path.read_bytes()
        read_log.append({"path": str(path.relative_to(base)), "bytes": len(raw), "sha256": digest(raw)})
        return json.loads(raw)

    recovery = read(evidence / "LOCAL_RECOVERY.json")
    index_path = evidence / "functional_K20_GN_joint_finite_steps_complete_v1/INDEX.json"
    index = read(index_path)
    assert read_log[-1]["sha256"] == recovery["index_sha256"]
    index_rows = {r["name"]: r for r in index["members"]}
    assert len(index_rows) == len(index["members"]) == 269
    members = recovery["members"]
    assert len(members) == len({m["path"] for m in members}) == 215
    for member in members:
        path = evidence / member["path"]
        assert path.resolve().is_relative_to(evidence.resolve()) and path.suffix != ".npz"
        raw = path.read_bytes()
        assert len(raw) == member["bytes"] and digest(raw) == member["sha256"], member["path"]
        if member["complete_index_bound"]:
            original = index_rows[member["path"]]
            assert (original["size"], original["sha256"]) == (len(raw), digest(raw))
    remote = recovery["remote_original_NPZ"]
    assert len(remote) == len({r["name"] for r in remote}) == 56
    assert all(index_rows[r["name"]] == r for r in remote)
    assert {m["path"] for m in members if m["complete_index_bound"]} | {r["name"] for r in remote} == set(index_rows)
    raw = read(evidence / result_prefix / "RESULTS.json")
    collection = read(base / "JOINT_STEP_COLLECTION.json")
    returned = read(base / "joint_step_operation_v1/NUMERICAL_RETURN.json")
    expected = [f"{s}__{m}__{b}" for s in (930823, 930827) for m in (860201, 860203)
                for b in ("hcsn", "ordinary_linear")]
    assert [r["point"] for r in raw["rows"]] == expected
    assert [r["point"] for r in collection["all_eight_points"]] == expected
    assert raw["source_commit"] == "a447d16a797664da7d44794ac6a33d90b0a4e3a0"
    assert raw["source_manifest_sha256"] == collection["source_manifest_sha256"]
    summary_manifest = read(evidence / result_prefix / "MANIFEST.json")
    for name, pin in summary_manifest.items():
        original = index_rows[result_prefix + name]
        assert (pin["bytes"], pin["sha256"]) == (original["size"], original["sha256"])
    alphas = [.5, .25, .125, .0625, .03125]
    protected = ("view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh")
    trial_lookup = {(t["point"], t["alpha"]): t for t in collection["all_forty_trials"]}
    assert len(trial_lookup) == len(collection["all_forty_trials"]) == 40
    outcomes, arrays, array_bytes = [], 0, 0
    for row, reported in zip(raw["rows"], collection["all_eight_points"]):
        old = metrics(row["original_initial"])
        rebuilt = metrics(row["initial"]["initial"])
        assert old == rebuilt == reported["baseline"]
        assert all(v == 0 for v in row["initial"]["identity_linf_checks"].values())
        assert [t["alpha"] for t in row["trials"]] == alphas
        accepted = []
        for t in row["trials"]:
            original = t["original_J_trial"]
            candidate = metrics(original["proposal"])
            upper = {k: min(old[k], rebuilt[k]) for k in protected}
            rhs = min(old["J"], rebuilt["J"]) + 1e-4 * t["alpha"] * original["gradient_dot"]
            checks = {"original_J_gate": original["accepted"],
                      "J_strictly_below_historical": candidate["J"] < old["J"],
                      "J_strictly_below_reconstructed": candidate["J"] < rebuilt["J"],
                      "conservative_Armijo": candidate["J"] <= rhs}
            checks.update({k: candidate[k] <= upper[k] for k in protected})
            assert original["armijo_c"] == 1e-4 and rhs == t["conservative_Armijo_rhs"]
            assert upper == t["conservative_protected_upper"] and checks == t["checks"]
            assert t["positive_gate_tolerance"] == 0 and not t["raw_slopes_used_for_gate"]
            assert all(checks.values()) == t["joint_accepted"]
            assert original["solver"]["rank"] == 26 and original["solver"]["numerically_full_rank"]
            assert original["qr"]["status"] == "PASS"
            scalar = trial_lookup[row["point"], t["alpha"]]
            assert scalar["candidate"] == candidate and scalar["checks"] == checks
            rejected = {k for k, passed in checks.items() if not passed}
            assert len(scalar["rejection_items"]) == len(rejected) and set(scalar["rejection_items"]) == rejected
            assert scalar["margins_candidate_minus_upper"] == {k: candidate[k] - upper[k] for k in protected}
            if all(checks.values()):
                accepted.append(t)
        selected = max(accepted, key=lambda t: t["alpha"]) if accepted else None
        assert row["selected_alpha"] == reported["selected_alpha"] == (selected["alpha"] if selected else None)
        final = metrics(row["final"]["final"])
        assert final == reported["selected_or_held"] == (metrics(selected["original_J_trial"]["proposal"]) if selected else rebuilt)
        for name, part in [("initial", row["initial"]), *[(f"trial{i:02}", t) for i, t in enumerate(row["trials"], 1)], ("final", row["final"])]:
            folder = evidence / result_prefix / row["point"] / name
            manifest = read(folder / "MANIFEST.json")
            assert read_log[-1]["sha256"] == part["checkpoint"]["manifest_sha256"]
            record = read(folder / "RECORD.json")
            for member, pin in manifest["members"].items():
                full = (folder / member).relative_to(evidence).as_posix()
                assert (pin["bytes"], pin["sha256"]) == (index_rows[full]["size"], index_rows[full]["sha256"])
            assert all(part[k] == v for k, v in record["record"].items())
            arrays += len(record["array_index"])
            array_bytes += sum(a["bytes"] for a in record["array_index"])
        outcomes.append({"point": row["point"], "passes": len(accepted), "rejects": 5 - len(accepted), "selected_alpha": row["selected_alpha"]})
    assert (arrays, array_bytes) == (3568, 29425504)
    assert sum(r["passes"] for r in outcomes) == 15
    cost = returned["cost_including_summary_io"]
    assert cost == collection["raw_cost"]
    for key, value in {"attempted_A": 40, "attempted_rank_svd": 40, "attempted_qr": 40,
                       "completed_solves": 40, "objective_evaluations": 88, "joint_trial_rejected": 25,
                       "joint_point_numeric_stops": 0, "selected_points": 3}.items():
        assert cost[key] == raw["cost_before_summary_io"][key] == value
    for key in ("new_future", "new_teacher", "new_encoder_or_kernel", "new_scientific_cohort", "new_direction", "new_gradient_or_curvature"):
        assert raw[key] == 0
    assert raw["known_named_fits_including_this_run"] == 832
    assert raw["known_block_fits_including_this_run"] == 424
    assert raw["authority"] == "UNANCHORED" and raw["adoption"] == "HOLD" and raw["retention"] == "NOT_ASSESSED"
    pairs = []
    for h, o, reported in zip(raw["rows"][::2], raw["rows"][1::2], collection["paired_absolute_quality"]):
        ratio = [a / b for a, b in zip(h["final"]["final"]["risk_per_family"], o["final"]["final"]["risk_per_family"])]
        assert ratio == reported["H_over_ordinary_by_family"]
        pairs.append({"seed": h["seed"], "model": h["model"], "H_over_ordinary_L_N": ratio})
    return {"schema": "hepta.root-joint-step-metadata-audit.v1", "status": "PASS", "metadata_files": 215,
            "metadata_bytes": sum(m["bytes"] for m in members), "remote_NPZ_index_only": 56,
            "full_archive_sha256": recovery["remote_full_archive_sha256"], "points": outcomes,
            "paired_absolute_quality": pairs, "array_descriptors": arrays, "array_bytes_described": array_bytes,
            "new_fits": 0, "new_objective_evaluations": 0, "NPZ_opened": 0, "authority_created": False,
            "known_predictive_fits": 832, "known_block_fits": 424, "scientific_N_added": 0,
            "byte_scalar_reads": read_log, "wall_seconds_before_encoding": time.perf_counter() - wall,
            "CPU_seconds_before_encoding": time.process_time() - cpu}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.base)
    with args.output.open("x") as file:
        json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "byte_scalar_reads"}, ensure_ascii=False))
