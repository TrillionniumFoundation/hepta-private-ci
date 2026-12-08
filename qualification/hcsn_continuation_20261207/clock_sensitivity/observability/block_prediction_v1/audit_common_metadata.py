"""Read original JSON/FP64 metadata only; never recompute a gradient or fit."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import time

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "common_protection_evidence_v1"
RUN = "functional_K20_common_protection_v1/"
ARCHIVE = "functional_K20_common_protection_complete_v1/"
ORDER = ["J", "L_dt0", "N_dt0", "L_dt1", "N_dt1", "mesh"]


def main():
    started, cpu = time.perf_counter(), time.process_time()
    index_raw = (EVIDENCE / ARCHIVE / "INDEX.json").read_bytes()
    assert hashlib.sha256(index_raw).hexdigest() == "dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930"
    indexed = {item["name"]: item for item in json.loads(index_raw)["members"]}
    cache, raw_cache = {}, {}

    def read(name):
        if name not in cache:
            raw = (EVIDENCE / name).read_bytes()
            pin = indexed[name]
            assert len(raw) == pin["size"] and hashlib.sha256(raw).hexdigest() == pin["sha256"]
            cache[name], raw_cache[name] = json.loads(raw), raw
        return cache[name]

    result = read(RUN + "results/RESULTS.json")
    small = read(ARCHIVE + "SELECTED_ORIGINAL_SCALARS.json")["points"]
    previous, rows, all_supports, chain = None, [], [], []
    statuses, failed_checks, groups = Counter(), Counter(), defaultdict(Counter)
    stages = ["gradients", "whitening"] + [f"support{mask:02}" for mask in range(1, 64)] + ["final_direction"]
    for row, scalars in zip(result["rows"], small, strict=True):
        point = row["point"]
        assert point == scalars["point"] and row["completed_support_masks"] == list(range(1, 64))
        assert [entry["stage"] for entry in row["checkpoints"]] == stages
        support_records = []
        point_statuses, point_failed = Counter(), Counter()
        for entry in row["checkpoints"]:
            directory = RUN + "results/" + point + "/" + entry["stage"] + "/"
            intent, record, manifest, post = [read(directory + name + ".json") for name in ("INTENT", "RECORD", "MANIFEST", "POST")]
            for name in ("INTENT.json", "RECORD.json"):
                raw = raw_cache[directory + name]
                assert {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == manifest["members"][name]
            remote_npz = indexed[directory + "ARRAYS.npz"]
            assert manifest["members"]["ARRAYS.npz"] == {"bytes": remote_npz["size"], "sha256": remote_npz["sha256"]}
            assert intent["previous"] == record["record"]["original_previous"] == post["previous"] == previous
            assert entry["checkpoint"] == post["checkpoint"] and entry["status"] == post["status"] == record["record"]["status"]
            assert hashlib.sha256(raw_cache[directory + "MANIFEST.json"]).hexdigest() == entry["checkpoint"]["manifest_sha256"]
            assert hashlib.sha256(raw_cache[directory + "POST.json"]).hexdigest() == entry["post_receipt"]["sha256"]
            assert manifest["intent_sha256"] == entry["checkpoint"]["intent_sha256"]
            assert sum(item["bytes"] for item in record["array_index"]) == entry["checkpoint"]["numeric_array_bytes"]
            assert not intent["new_model_fit_or_finite_trial_authorized"]
            previous = {"manifest_sha256": entry["checkpoint"]["manifest_sha256"], "post_sha256": entry["post_receipt"]["sha256"]}
            chain.append(entry)
            actual = record["record"]
            if entry["stage"].startswith("support"):
                status = actual["status"]
                statuses[status] += 1
                point_statuses[status] += 1
                failed = [key for key, value in actual["checks"].items() if not value]
                failed_checks.update(failed)
                point_failed.update(failed)
                assert actual["machine_rank"] == actual["dimension"]
                assert (status == "FEASIBLE_NUMERICAL_SUPPORT_RETURNED") == (not failed)
                support = {key: actual[key] for key in ("mask", "machine_rank", "dimension", "default_rcond_threshold", "KKT_backward", "checks", "raw_lambda_sum", "status")}
                support.update(point=point, score=actual.get("score"), failed_checks=failed)
                all_supports.append(support)
                support_records.append(actual)
        final = scalars["final_record"]
        eligible = [support for support in support_records if support["status"] == "FEASIBLE_NUMERICAL_SUPPORT_RETURNED"]
        winner = min(eligible, key=lambda support: (support["score"], support["mask"]))
        assert winner == scalars["selected_support_record"] and winner["mask"] == final["selected_mask"]
        assert len(row["supports"]) == 63 and len(eligible) == point_statuses["FEASIBLE_NUMERICAL_SUPPORT_RETURNED"]

        def values(stage, name):
            item = scalars["original_small_arrays"][stage][name]
            original = bytes.fromhex(item["fp64_le_hex"])
            assert hashlib.sha256(original).hexdigest() == item["descriptor"]["raw_sha256"]
            assert b"".join(struct.pack("<d", value) for value in item["original_values"]) == original
            return item["original_values"]

        raw = values("final_direction", "six_original_unit_directional_dots")
        relative = values("final_direction", "six_relative_unit_directional_dots")
        raw_guard = values("final_direction", "raw_machine_dot_guards")
        relative_guard = values("final_direction", "relative_machine_dot_guards")
        lambdas = values("final_direction", "selected_lambda")
        margins = values("final_direction", "global_KKT_margins")
        assert all(slope < bound < 0 for slope, bound in zip(raw, raw_guard, strict=True))
        assert all(slope < bound < 0 for slope, bound in zip(relative, relative_guard, strict=True))
        assert all(weight >= 0 for weight in lambdas)
        assert all(margin >= -final["global_KKT_machine_bound"] for margin in margins)
        assert row["status"] == final["status"] == "APPROXIMATE_COMMON_DESCENT_PROPOSAL"
        assert not final["interval_certificate"] and not final["finite_trial_or_fit_performed"]
        summary = {"point": point, "order": ORDER, "baseline": values("gradients", "baseline_six"),
            "selected_mask": winner["mask"], "selected_lambda": lambdas, "selected_score": winner["score"],
            "selected_machine_rank": winner["machine_rank"], "selected_dimension": winner["dimension"],
            "selected_default_rcond_threshold": winner["default_rcond_threshold"], "selected_KKT_backward": winner["KKT_backward"],
            "raw_slopes": raw, "relative_slopes": relative, "raw_machine_guards": raw_guard, "relative_machine_guards": relative_guard,
            "global_KKT_margins": margins, "global_KKT_machine_bound": final["global_KKT_machine_bound"],
            "old_GN_raw_slopes": values("gradients", "old_direction_six_raw_dots"),
            "old_slope_identity_errors": values("gradients", "old_direction_slope_errors"),
            "uncapped_norm": values("final_direction", "uncapped_direction_norm")[0],
            "actual_radius": final["actual_radius"], "radius_scale": final["radius_scale"],
            "direction_triangle_backward": final["direction_triangle_backward"],
            "support_statuses": dict(point_statuses), "support_failed_checks": dict(point_failed),
            "point_wall_seconds_including_POST": row["wall_seconds_including_point_POST"],
            "point_CPU_seconds_including_POST": row["CPU_seconds_including_point_POST"]}
        rows.append(summary)
        backend = point.split("__")[-1]
        groups[backend]["point_wall_seconds_including_POST"] += summary["point_wall_seconds_including_POST"]
        groups[backend]["point_CPU_seconds_including_POST"] += summary["point_CPU_seconds_including_POST"]
        groups[backend]["supports_solved"] += 63
        groups[backend]["eligible_supports"] += len(eligible)
    assert chain == result["completed_stage_chain"] and len(chain) == 528 and len(all_supports) == 504
    assert result["all_8_full_support_sequences_completed"] and result["original_UNKNOWN_output_absent_after"]
    assert not result["unexpected_stage_failure"]
    assert all(result[name] == 0 for name in ("new_predictive_fits", "new_finite_trials", "new_future", "new_teacher", "new_encoder_kernel_science_N"))
    assert result["old_named_fits"] == 832 and all(result["cap_checks"].values())
    output = {"schema": "hepta.common-protection-original-metadata-audit.v1", "status": "PASS",
        "source_commit": result["source_commit"], "source_manifest_sha256": result["source_manifest_sha256"],
        "rows": rows, "support_status_counts": dict(statuses), "support_failed_check_counts": dict(failed_checks),
        "all_504_support_returns": all_supports, "backend_costs_exclude_shared_preparation_and_summary": dict(groups),
        "fixed_528_chain_verified": True, "original_byte_pins_verified": True,
        "new_fits_directions_gradients_finite_steps_future": 0,
        "old_named_fits": 832, "original_UNKNOWN_cost": result["original_UNKNOWN_cost"],
        "raw_machine_diagnostic_not_exact_certificate": True,
        "metadata_files_read": len(raw_cache), "metadata_bytes_read_and_hashed": sum(map(len, raw_cache.values())) + len(index_raw),
        "wall_seconds_before_output": time.perf_counter() - started, "CPU_seconds_before_output": time.process_time() - cpu}
    with (HERE / "COMMON_PROTECTION_METADATA_AUDIT.json").open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in output.items() if key not in ("rows", "all_504_support_returns")}))


if __name__ == "__main__":
    main()
