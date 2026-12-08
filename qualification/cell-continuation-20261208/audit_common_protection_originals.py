"""Independent original-byte and metadata audit; no NumPy, fit, or solver."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys
import time


def main(evidence, destination):
    began, cpu = time.perf_counter(), time.process_time()
    evidence, destination = Path(evidence), Path(destination)
    restore = json.loads((evidence / "LOCAL_RESTORE.json").read_bytes())
    originals, byte_count = {}, 0
    for pin in restore["files"]:
        path = evidence / pin["name"]
        assert path.is_relative_to(evidence) and ".." not in path.parts
        raw = path.read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (pin["bytes"], pin["sha256"])
        originals[pin["name"]] = raw
        byte_count += len(raw)
    assert len(originals) == restore["members"] == 2166
    assert byte_count == restore["member_bytes"] == 34224205
    run = "functional_K20_common_protection_v1/results/"
    archive = "functional_K20_common_protection_complete_v1/"
    index_raw = originals[archive + "INDEX.json"]
    assert hashlib.sha256(index_raw).hexdigest() == "dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930"
    index = json.loads(index_raw)
    indexed = {row["name"]: row for row in index["members"]}
    assert len(indexed) == len(index["members"]) == 2692
    for name, raw in originals.items():
        if name in indexed:
            assert (len(raw), hashlib.sha256(raw).hexdigest()) == (indexed[name]["size"], indexed[name]["sha256"])
    read = lambda name: json.loads(originals[name])
    result = read(run + "RESULTS.json")
    small = read(archive + "SELECTED_ORIGINAL_SCALARS.json")["points"]
    assert result["source_commit"] == "bc019867839a0b7a8bba386a7160369a8f197312"
    assert result["source_manifest_sha256"] == "0ada5fd836fbcebda4899eefc5f220db6b3cdd6f2e24f8261ee9ac2565a2ff4d"
    assert result["old_named_fits"] == 832 and result["old_block_fits"] == 424
    assert all(result[key] == 0 for key in ("new_predictive_fits", "new_finite_trials", "new_future", "new_teacher", "new_encoder_kernel_science_N"))
    assert result["original_UNKNOWN_output_absent_after"] and not result["unexpected_stage_failure"]
    assert result["all_8_full_support_sequences_completed"] and all(result["cap_checks"].values())
    for key, cap in result["caps"].items():
        assert result["cost_before_summary"].get(key, 0) <= cap
    previous, chain, rows = None, [], []
    statuses, operations = Counter(), Counter()
    positions, scalar_arrays, support_count, raw_arrays, raw_bytes = 0, 0, 0, 0, 0
    stages = ["gradients", "whitening"] + [f"support{i:02d}" for i in range(1, 64)] + ["final_direction"]
    for row, selected in zip(result["rows"], small, strict=True):
        assert row["point"] == selected["point"] and row["completed_support_masks"] == list(range(1, 64))
        assert [x["stage"] for x in row["checkpoints"]] == stages
        records, arrays = {}, {}
        for entry in row["checkpoints"]:
            stage = entry["stage"]
            prefix = run + row["point"] + "/" + stage + "/"
            intent, record, manifest, post = [read(prefix + name + ".json") for name in ("INTENT", "RECORD", "MANIFEST", "POST")]
            actual = record["record"]
            assert intent["previous"] == actual["original_previous"] == post["previous"] == previous
            assert entry["status"] == actual["status"] == post["status"]
            assert entry["checkpoint"] == post["checkpoint"]
            for name in ("INTENT.json", "RECORD.json"):
                raw = originals[prefix + name]
                assert manifest["members"][name] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, expected in (("MANIFEST.json", entry["checkpoint"]["manifest_sha256"]), ("POST.json", entry["post_receipt"]["sha256"])):
                assert hashlib.sha256(originals[prefix + name]).hexdigest() == expected
            npz = indexed[prefix + "ARRAYS.npz"]
            assert manifest["members"]["ARRAYS.npz"] == {"bytes": npz["size"], "sha256": npz["sha256"]}
            assert manifest["intent_sha256"] == entry["checkpoint"]["intent_sha256"]
            assert sum(x["bytes"] for x in record["array_index"]) == entry["checkpoint"]["numeric_array_bytes"]
            assert not intent["new_model_fit_or_finite_trial_authorized"]
            records[stage] = actual
            arrays[stage] = {x["key"]: x for x in record["array_index"]}
            assert len(arrays[stage]) == len(record["array_index"])
            raw_arrays += len(arrays[stage])
            raw_bytes += sum(x["bytes"] for x in arrays[stage].values())
            for operation in actual["operations"]:
                assert operation["status"] == "RETURNED"
                operations[operation["kind"]] += 1
            if stage.startswith("support"):
                support_count += 1
                mask = int(stage[7:])
                assert actual["mask"] == mask and actual["indices"] == [i for i in range(6) if mask & (1 << i)]
                assert actual["machine_rank"] == actual["dimension"] == mask.bit_count() + 1
                assert actual["KKT_backward"] <= 2e-12
                failures = {key for key, passed in actual["checks"].items() if not passed}
                assert failures <= {"nonnegative_lambda_zero_tolerance"}
                assert (actual["status"] == "FEASIBLE_NUMERICAL_SUPPORT_RETURNED") == (not failures)
                assert not actual["interval_certificate"] and not actual["mathematical_infeasibility_claim"]
                statuses[actual["status"]] += 1
            previous = {"manifest_sha256": entry["checkpoint"]["manifest_sha256"], "post_sha256": entry["post_receipt"]["sha256"]}
            chain.append(entry)
        for stage, values in selected["original_small_arrays"].items():
            for name, item in values.items():
                assert item["descriptor"] == arrays[stage][name]
                raw = bytes.fromhex(item["fp64_le_hex"])
                assert len(raw) == item["descriptor"]["bytes"] and hashlib.sha256(raw).hexdigest() == item["descriptor"]["raw_sha256"]
                assert b"".join(struct.pack("<d", value) for value in item["original_values"]) == raw
                positions += len(item["original_values"])
                scalar_arrays += 1
        values = lambda stage, key: selected["original_small_arrays"][stage][key]["original_values"]
        eligible = [x for stage, x in records.items() if stage.startswith("support") and x["status"] == "FEASIBLE_NUMERICAL_SUPPORT_RETURNED"]
        winner = min(eligible, key=lambda x: (x["score"], x["mask"]))
        final = records["final_direction"]
        assert winner == selected["selected_support_record"] and final == selected["final_record"]
        assert winner["mask"] == final["selected_mask"] and row["status"] == final["status"] == "APPROXIMATE_COMMON_DESCENT_PROPOSAL"
        for slopes, guards in (("six_original_unit_directional_dots", "raw_machine_dot_guards"), ("six_relative_unit_directional_dots", "relative_machine_dot_guards")):
            assert all(x < y < 0 for x, y in zip(values("final_direction", slopes), values("final_direction", guards), strict=True))
        assert all(x >= 0 for x in values("final_direction", "selected_lambda"))
        assert all(x >= -final["global_KKT_machine_bound"] for x in values("final_direction", "global_KKT_margins"))
        assert not final["interval_certificate"] and not final["finite_trial_or_fit_performed"]
        rows.append({"point": row["point"], "selected_mask": winner["mask"], "eligible_supports": len(eligible), "baseline_six": values("gradients", "baseline_six"), "relative_slopes": values("final_direction", "six_relative_unit_directional_dots")})
    assert chain == result["completed_stage_chain"] and len(chain) == 528
    assert support_count == operations["kkt_lstsq"] == 504
    assert (scalar_arrays, positions, raw_arrays, raw_bytes) == (112, 552, 13761, 25572808)
    assert statuses == {"FEASIBLE_NUMERICAL_SUPPORT_RETURNED": 149, "INELIGIBLE_NUMERICAL_SUPPORT": 355}
    output = {"schema": "hepta.root-independent-common-original-audit.v1", "status": "PASS", "metadata_members": len(originals), "metadata_bytes": byte_count, "original_index_sha256": hashlib.sha256(index_raw).hexdigest(), "checkpoints": len(chain), "support_statuses": dict(statuses), "scalar_arrays_bit_roundtripped": scalar_arrays, "original_scalar_positions": positions, "rows": rows, "listed_primary_array_count": raw_arrays, "listed_primary_array_bytes": raw_bytes, "scientific_NPZ_locally_read": 0, "new_fits_gradients_or_directions": 0, "not_an_interval_certificate": True, "old_named_fits": 832, "original_UNKNOWN_cost": "UNKNOWN", "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with destination.open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in output.items() if key != "rows"}))


if __name__ == "__main__":
    main(*sys.argv[1:])
