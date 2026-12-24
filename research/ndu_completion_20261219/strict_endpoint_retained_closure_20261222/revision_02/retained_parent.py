"""Bind completed parent checks without repeating model, law, interval or LP evaluation."""
from retained_io import need, same
from retained_identity import RUN
from retained_science import deterministic

PROOF = dict(array_node_bindings=144384, table_consistency_checks=144384,
             endpoint_laws=1024, leaf_numerators=327680, reward_score_attempts=327680,
             new_reward_evaluations=327680, new_qplus_CE_interval_calls=1024,
             mac_integer_identity_rows=512, mac_integer_prefix_terms=5120)


def check(io, manifest, outer, science, driver, freeze):
    def read(name):
        return io.json(RUN/name, manifest[name], "saved_parent/"+name)
    count = len(science["trials"])
    saved = read("PARENT_ARRAY_RESULT.json")
    later = outer["science"]["saved_array_work"]
    need(saved["close_error"] is None
         and same(saved["evidence_file"], manifest["PARENT_ARRAY_CHECKS.jsonl.gz"])
         and saved["complete"] is later["complete"] is True and saved["active"] is later["active"] is None,
         "parent_array_closed_and_bound")
    omitted = {"cpu_ns", "wall_ns", "close_error", "evidence_file"}
    need(same({k: v for k, v in saved.items() if k not in omitted},
              {k: v for k, v in later.items() if k not in {"cpu_ns", "wall_ns"}})
         and set(saved) == set(later) | {"close_error", "evidence_file"}
         and all(type(saved[k]) is int and 0 <= saved[k] <= later[k] for k in ("cpu_ns", "wall_ns")),
         "explicit_separate_parent_array_report_windows")
    need(saved["schema"] == "hepta.hard-mac.saved-array-refold.v1"
         and saved["pair_rows"] == 512*count == 8192 and len(saved["volumes"]) == 16*count == 256
         and all(type(saved[k]) is int and saved[k] == 0 for k in
                 ("new_model_calls", "new_exp_calls", "new_log_calls", "new_reward_evaluations")),
         "complete_saved_array_check_scope")
    order = [dict(seed=t["seed"], k=t["k"], start=i) for t in science["trials"] for i in range(0, 512, 32)]
    plan = read("PARENT_ARRAY_PLAN.json")
    need(same(plan["volume_order"], order) and plan["before_any_array_decode"] is True
         and same(plan["registered_caps"], saved["registered_caps"])
         and same(plan["selected_members"], saved["selected_members_per_volume"])
         and len(plan["selected_members"]) == 18 and plan["maximum_volumes"] == 384,
         "original_full_array_reservation")
    for expected, volume in zip(order, saved["volumes"]):
        name = str(expected["seed"])+"/k"+str(expected["k"])+"/ARRAYS_"+str(expected["start"]).zfill(3)+".npz"
        need(volume["relative"] == name and same(volume["archive_identity"], manifest["science/"+name])
             and type(volume["keys"]) is int and 32 <= volume["keys"] <= 32*640,
             "every_completed_array_volume_bound")
    need(saved["total_keys"] == sum(v["keys"] for v in saved["volumes"]) == 229376,
         "all_original_reward_key_counts")
    work = saved["registered_work"]
    need(set(work) == set(saved["registered_caps"])
         and all(type(v) is int and 0 <= v <= saved["registered_caps"][k] for k, v in work.items())
         and all(work[k] == 256 for k in ("input_file_read_attempts", "input_file_read_returned",
                                        "NPZ_open_attempts", "NPZ_open_returned"))
         and work["NPY_member_read_attempts"] == work["NPY_member_read_returned"] == 4608,
         "original_array_work_and_caps")
    comparison = read("WORK_COMPARISON.json")
    need(comparison["schema"] == "hepta.hard-mac.saved-work-comparison.v1"
         and comparison["all_checks_pass"] is True and comparison["differences"] == []
         and comparison["unknown_phases_totals_and_proof_fields_rejected"] is True
         and len(comparison["checks"]) == 92
         and len({r["field"] for r in comparison["checks"]}) == 92
         and all(r["equal"] is True and same(r["observed"], r["expected"]) for r in comparison["checks"]),
         "all_92_saved_work_comparisons")
    actual = science["actual_work"]
    need(same(outer["science"]["folded_work"], actual["totals"])
         and actual["active_reservation"] is None and len(actual["reservations"]) == count
         and all(r["index"] == i and r["complete"] is True
                 and r["seed"] == science["trials"][i]["seed"] and r["k"] == science["trials"][i]["k"]
                 for i, r in enumerate(actual["reservations"])), "same_full_physical_work_and_closed_reservations")
    need(set(actual["proof"]) == set(PROOF) | {"new_reward_exp_keys"}
         and all(actual["proof"][k] == count*v for k, v in PROOF.items())
         and actual["proof"]["new_reward_exp_keys"] == saved["total_keys"]
         and actual["pair_rows"] == 8192 and actual["volumes"] == 256
         and actual["upstream_reverse_API_calls"] == 4608 and actual["new_reverse_API_calls"] == 0
         and actual["reverse_macs"] is None and actual["sampler_draws"] == actual["optimizer_steps"] == 0,
         "fixed_dynamic_proof_registry_and_gradient_cost")
    comparison_by_name = {r["field"]: r for r in comparison["checks"]}
    for key, value in actual["totals"].items():
        need(same(comparison_by_name["totals."+key]["observed"], value), "saved_totals_comparison_binding")
    for phase, values in actual["phases"].items():
        for key, value in values.items():
            need(same(comparison_by_name["phases."+phase+"."+key]["observed"], value),
                 "saved_phase_comparison_binding")
    need(actual["totals"]["attempts"] == 16544 and actual["totals"]["dense_returned"] == 6292768
         and actual["totals"]["macs_returned"] == 10592931840
         and actual["totals"]["reverse_returned"] == 0, "original_actual_full_evaluator_cost")
    admission_plan = freeze["plan"]["science"]["direction_admission"]
    parent = read("PARENT_DIRECTION_ADMISSION_RESULT.json")
    child = read("science/DIRECTION_ADMISSION_RESULT.json")
    need(same(read("PARENT_DIRECTION_ADMISSION_PLAN.json"), admission_plan)
         and same(read("science/DIRECTION_ADMISSION_PLAN.json"), admission_plan)
         and same(parent, outer["science"]["direction_admission"]["parent"])
         and same(child, science["direction_admission"])
         and same(child, outer["science"]["direction_admission"]["child"])
         and same(deterministic(child), deterministic(parent))
         and outer["science"]["direction_admission"]["equal_nontiming_fields"] is True
         and outer["science"]["direction_admission"]["costs_are_separate_observations"] is True,
         "complete_original_independent_direction_admission")
    for observation in (child, parent):
        need(observation["complete"] is True and observation["status"] == "verified"
             and same(observation["plan"], admission_plan)
             and all(type(observation[k]) is int and observation[k] == 0 for k in
                     ("new_LP_solves", "new_models", "new_gradients", "new_slot_formations")),
             "original_direction_no_new_science")
        reads = observation["IO"]
        need(reads["complete"] is True and reads["read_attempts"] == reads["read_returns"] == 66
             and len(reads["records"]) == 66 and len({r["path"] for r in reads["records"]}) == 33
             and reads["reserved_upper_bytes"] <= admission_plan["maximum_read_reserved_bytes"]
             and sum(r["read_bytes"] for r in reads["records"]) == reads["actual_read_bytes"]
             and all(r["complete"] is r["opened"] is True for r in reads["records"]),
             "all_original_admission_reads_closed")
    oldio, finalio = science["io_before_final_result"], driver["io_after_result"]
    traces = outer["science"]["traces"]
    need(set(traces) == set(oldio["records_written"]) == set(oldio["raw_reserved_bytes"])
         and sorted(traces) == oldio["streams_closed"] and len(traces) == 273
         and sum(r["records"] for r in traces.values()) == 8385
         and all(r["records"] == oldio["records_written"][name]
                 and r["uncompressed_bytes"] == oldio["raw_reserved_bytes"][name]
                 for name, r in traces.items()), "all_original_saved_evidence_streams")
    for key in ("records_written", "raw_reserved_bytes", "streams_closed", "caps"):
        need(same(oldio[key], finalio[key]), "unchanged_child_IO_fields")
    files = outer["science"]["files"]
    tracked = {n: p for n, p in files.items() if n not in {"START.json", "DRIVER_RESULT.json", "MANIFEST.json"}}
    need(sum(p["bytes"] for p in tracked.values()) == finalio["compressed_written_bytes"]
         and sum(p["bytes"] for n, p in tracked.items() if n != "RESULT.json") == oldio["compressed_written_bytes"]
         and finalio["compressed_written_bytes"] <= finalio["caps"]["total_bytes"],
         "all_original_science_output_bytes_accounted")
    return dict(original_saved_work_comparisons=92, array_pair_rows=8192, array_volumes=256,
                total_reward_keys=229376, original_traces=273, original_trace_records=8385,
                original_actual_registered_work=actual["totals"], upstream_reverse_API_calls=4608,
                new_reverse_API_calls=0, current_models_or_LP_or_exp_log=0,
                original_parent_array_cpu_ns=saved["cpu_ns"], original_parent_array_wall_ns=saved["wall_ns"],
                original_parent_array_later_cpu_ns=later["cpu_ns"],
                original_parent_array_later_wall_ns=later["wall_ns"],
                independent_original_array_or_proof_check_reexecuted=False,
                scope="All original bytes are reread; original completed parent numerical checks are bound, not rerun.")
