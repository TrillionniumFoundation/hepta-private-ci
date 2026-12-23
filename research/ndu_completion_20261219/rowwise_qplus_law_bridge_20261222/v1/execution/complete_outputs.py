"""Post-wait saved-structure checks only; no NumPy, model or law/reference re-execution."""
from collections import Counter
import gzip
import json


def check(boot, output, plan):
    inner = output / "science"
    files = boot.inventory(inner)
    manifest = json.loads((inner / "MANIFEST.json").read_bytes())
    boot.need(manifest == {n: p for n, p in files.items() if n != "MANIFEST.json"}, "complete_science_manifest")
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json", "PUBLIC_INPUT_ORDER.json",
                "WITNESSES.jsonl.gz", "WITNESS_IMAGES.npz", "LAST_ROW.json", "DECODE_EVENTS.json",
                "MODEL_IDENTITIES.json", "VOLUMES.json"}
    streams = [("WITNESSES.jsonl.gz", 30, None, None)]
    for seed in plan["seeds"]:
        expected.update({str(seed) + "/ANCHOR.json", str(seed) + "/SUMMARY.json"})
        for start in range(0, 512, 32):
            name = str(seed) + "/AUDIT_" + str(start).zfill(3) + ".jsonl.gz"
            streams.append((name, 32, seed, start))
            expected.update({name, str(seed) + "/ARRAYS_" + str(start).zfill(3) + ".npz"})
    boot.need(set(files) == expected and len(files) == 113 and sum(v["bytes"] for v in files.values()) <= 1 << 30,
              "exact_complete_output_set_and_size")
    driver, result = [json.loads((inner / n).read_bytes()) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["science_called"] is True and driver["first_error"] is None
              and driver["errors"] == [] and driver["identity_before"] == driver["identity_after"], "actual_driver_pass")
    boot.need(result["passed"] is True and result["failures"] == [] and result["first_error"] is None
              and result["io"]["errors"] == [] and result["plan"] == plan and result["work_plan_validated"] is True
              and result["target_read_gate_passed"] is True and result["targets_decoded_after_all_witnesses"] is True
              and result["public_identity_before"] == result["public_identity_after"], "complete_science_pass")
    boot.need(len(result["models"]) == 3 and all(m["restored"] is True and m["observer_binding_original"] is True
              and m["before"] == m["after"] for m in result["models"]), "final_model_identity")
    ids = json.loads((inner / "PUBLIC_INPUT_ORDER.json").read_bytes())
    boot.need(len(ids["ids"]) == len(set(ids["ids"])) == 512 and ids["identity"] == result["public_identity_before"],
              "saved_public_order")
    witness_specs = [dict(seed=s, arm=a, input_index=0, input_id=ids["ids"][0], route=r)
                     for s in plan["seeds"] for a in ("baseline", "edited") for r in plan["directed_witness"]["routes"]]
    folded, traces, comparisons = Counter(), {}, 0
    for name, expected_count, seed, start in streams:
        count, size = 0, 0
        with gzip.open(inner / name, "rb") as stream:
            while True:
                raw = stream.readline((1 << 24) + 1)
                if not raw:
                    break
                size += len(raw)
                boot.need(raw.endswith(b"\n") and len(raw) <= 1 << 24 and size <= 1 << 27
                          and count < expected_count, "bounded_complete_trace")
                row = json.loads(raw)
                spec = witness_specs[count] if seed is None else dict(seed=seed, input_index=start + count,
                                                                     input_id=ids["ids"][start + count])
                boot.need(row["spec"] == spec and row["complete"] is True and row["outer_failures"] == []
                          and row["outer_restore_observed"] is True and row["entry_observer_binding_equal"] is True
                          and row["observer_recovery_required"] is False and row["operation_phase_complete"] is True
                          and row["dense"]["binding_restore_observed"] is True, "complete_saved_attempt")
                if seed is not None:
                    boot.need(row["physical_audit_complete"] is True and row["arm_restore_observed"] is True,
                              "complete_audit_physics")
                    n = 10 if start + count == 0 else 0
                    boot.need(len(row["witness_comparisons"]) == n
                              and all(c["all_bytes_equal"] is True for c in row["witness_comparisons"]), "saved_witness_agreement")
                    comparisons += n
                folded["attempts"] += 1
                folded["qplus_compile"] += len(row["nodes"])
                boot.need(all(n["returned"] is True and "compiled" in n for n in row["nodes"]), "saved_node_returns")
                folded["fraction_node_checks"] += len(row["nodes"]) + row.get("proof_work", {}).get("old_fraction_node_checks", 0)
                for c in row["dense"]["calls"]:
                    boot.need(c["operation_returned"] is True and c["returned"] is True, "saved_dense_return")
                    folded["dense_calls"] += 1
                    folded["total_macs"] += c["macs"]
                    generator = c["kind"] == "generator"
                    folded["generator_linear_calls" if generator else "actor_calls"] += 1
                    folded["generator_macs" if generator else "actor_macs"] += c["macs"]
                count += 1
        boot.need(count == expected_count == result["io"]["records_written"][name]
                  and size == result["io"]["raw_reserved_bytes"][name], "trace_count_and_complete_bytes")
        traces[name] = dict(records=count, uncompressed_bytes=size)
    boot.need(set(result["io"]["records_written"]) == set(traces)
              and result["io"]["streams_closed"] == sorted(traces) and comparisons == 30,
              "all_trace_streams_closed")
    total = result["observed"]["total"]
    boot.need(folded["attempts"] == 1566, "observed_attempt_count")
    for key, value in folded.items():
        boot.need(total[key] == value, "folded_record_work:" + key)
    for key in ("dense_calls", "total_macs", "qplus_compile", "fraction_node_checks", "npz_opens",
                "unique_npz_inputs", "selected_old_batch_members"):
        boot.need(total[key] == plan["total"][key], "fixed_total:" + key)
    decodes = json.loads((inner / "DECODE_EVENTS.json").read_bytes())
    boot.need(len(decodes) == 59 and all(d["opened"] is True and d["returned"] is True for d in decodes)
              and len({d["path"] for d in decodes}) == 58, "saved_input_decodes")
    boot.need(len(result["volumes"]) == 48 and all(v["complete"] is True and v["rows"] == 32 for v in result["volumes"]),
              "all_volumes_complete")
    boot.need([s["seed"] for s in result["seeds"]] == plan["seeds"], "all_independent_seed_results")
    for summary in result["seeds"]:
        saved = json.loads((inner / str(summary["seed"]) / "SUMMARY.json").read_bytes())
        boot.need(saved == summary and summary["inputs"] == 512, "seed_summary_equal")
    boot.need(result["all_seed_bridge_positive"] == all(s["strict_bridge_positive"] for s in result["seeds"]),
              "negative_seed_not_hidden")
    return dict(files=files, traces=traces, folded_work=dict(folded), seeds=result["seeds"],
                all_seed_bridge_positive=result["all_seed_bridge_positive"], witness_comparisons=comparisons,
                scope="Saved structure/byte closure, actual dense-return counts and complete record order; no independent law/model recomputation.")
