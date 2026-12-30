"""Recompute JSON arithmetic and hook totals without candidate imports."""
import math
from audit_common import COUNTS, FREEZE_SHA, GROUPS, KINDS, QUAL_SHA, RUN_SHA, STEPS


def inspect_json(a):
    q = a.read("results/QUALIFICATION.json", QUAL_SHA)
    run = a.read("RUN_RECEIPT.json", RUN_SHA)
    a.check("qualification_contract", q["schema"] == "hepta.real-content-implicit-ndu-gradient-qualification.v1"
            and q["passed"] and q["completed_modalities"] == ["image", "speech"])
    a.check("source_contract", q["source_freeze_sha256"] == FREEZE_SHA)
    for flag in ("learned_input_to_initial_state_claim", "quality_advantage_claim",
                 "full_training_error_bound_claim", "shared_multimodal_context_claim"):
        a.check("limited_scope:" + flag, q[flag] is False)
    a.check("fixed_initial_state", q["initial_state_is_fixed_point_five"] is True)
    a.check("no_new_training_or_native", q["training_updates"] == q["native_calls"] == 0)
    a.check("single_actual_attempt", run["scientific_execution_attempts"] == 1 and run["no_automatic_scientific_retry"])
    a.check("actual_success", run["scientific_passed"] and run["passed"] and
            run["supervisor_returncode"] == 0 and run["transport_error"] is None)
    for key in ("preservation_errors", "artifact_errors"):
        a.check("no_transport_errors:" + key, run[key] == [])
    sup = run["supervision"]
    a.check("tree_quiescent", sup["passed"] and sup["subreaper_readback"] and
            sup["cleanup"]["complete"] and sup["complete_tree_quiescent"] and
            run["whole_tree_quiescent_before_artifact_io"] and
            sup["scientific_exit_code"] == 0 and not sup["scientific_timeout"])
    a.check("actual_resource_profile", len(sup["affinity"]) == 1 and
            sup["per_process_rlimit_as"] == [16*1024**3]*2 and
            sup["scientific_deadline_seconds"] == 240 and
            q["elapsed_seconds"] < 180 and sup["scientific_seconds"] < 240)
    env = a.read("results/ENVIRONMENT.json")
    a.check("actual_environment", env == q["environment"] and env["torch"] == "2.9.1+cpu"
            and env["device"] == "cpu" and env["dtype"] == "float64"
            and env["torch_threads"] == env["interop_threads"] == 1
            and env["per_process_rlimit_as"] == [16*1024**3]*2 and len(env["affinity"]) == 1)
    a.check("no_inferred_aggregate_cap", env["whole_tree_memory_cap_claim"] is False)
    a.check("all_final_guards", set(q["guards"]) == {"global_rng_unchanged", "inputs_unchanged",
            "prerequisites_unchanged", "sources_unchanged"} and all(q["guards"].values()))
    for before, after in (("SOURCE_BEFORE.json","SOURCE_AFTER.json"),
                         ("INPUT_BEFORE.json","INPUT_AFTER.json"),
                         ("ACTUAL_DEPENDENCIES_BEFORE.json","ACTUAL_DEPENDENCIES_AFTER.json")):
        left, right = a.read("results/"+before), a.read("results/"+after)
        a.check("before_after:" + before, left == right)
        if before == "INPUT_BEFORE.json":
            a.check("transport_input_binding", left == run["input_before"] == run["input_after"])
            for name, expected in left.items():
                a.pin("private_inputs/"+name, expected)
    a.check("transport_source_binding", run["source_before"] == run["source_after"])
    for name, expected in run["source_before"].items():
        a.pin(name, expected)
    freeze = a.read("metadata/SOURCE_FREEZE_V2.json", FREEZE_SHA)
    source_before = a.read("results/SOURCE_BEFORE.json")
    declared = {r["relative_path"]: dict(bytes=r["bytes"], sha256=r["sha256"]) for r in freeze["files"]}
    a.check("fourteen_exact_scientific_sources", len(declared) == 14 and declared == source_before)
    for name, expected in declared.items():
        a.pin("science_repo/"+name, expected)
    for name, digest in (("private_inputs/INPUT_MANIFEST.json",q["input_manifest_sha256"]),
                        ("ACTUAL_DEPENDENCIES_EXECUTION.json",q["dependency_manifest_sha256"])):
        a.read(name, digest)
    trace = a.read("results/IMPLICIT_TRACE.json")["records"]
    forward = [r for r in trace if r["phase"] == "forward"]
    back = [r for r in trace if r["phase"] == "backward"]
    a.check("trace_counts", len(trace) == 30 and len(forward) == 28 and len(back) == 2)
    for i, row in enumerate(trace):
        a.check("trace:" + str(i), row["status"] == "SUCCEEDED" and row["atoms"] == 4)
        a.check("trace_iterations:" + str(i), row["scalar_iterations"] == (80 if row["phase"] == "forward" else 0))
        if row["phase"] == "forward":
            a.check("frozen_root_diagnostic:" + str(i), math.isfinite(row["residual"]) and 0 <= row["residual"] <= 2e-12)
        else:
            a.near("logit_tangent_zero:" + str(i), row["logit_gradient_sum"], 0, atol=2e-12)
    a.check("2240_actual_scalar_iterations", sum(r["scalar_iterations"] for r in trace) == q["scalar_iterations"] == 2240)
    a.check("backward_attempts_and_completions", q["backward_calls"] ==
            dict(implicit_attempts=2, implicit_completed=2, chain_attempts=2, chain_completed=2))
    meter = a.read("results/FORWARD_METER.json")
    totals = {key: 0 for key in COUNTS}
    stages = {}
    names = {"model_enter":"full_forward_entries", "model_complete":"full_forward_completed",
             "stem_enter":"stem_entries", "decoder_enter":"decoder_entries"}
    for i, row in enumerate(meter["rows"]):
        a.check("hook_index:" + str(i), row["index"] == i and row["kind"] in KINDS)
        a.check("hook_event:" + str(i), row["event"] in set(names) | {"block_complete","linear_complete"})
        if row["event"] in names:
            totals[names[row["event"]]] += 1
        stages.setdefault(row["stage"], []).append(row)
        if row["event"] == "model_complete":
            totals["completed_output_tensor_bytes"] += row["output_bytes"]
        elif row["event"] == "block_complete":
            totals["completed_block_events"] += row["events"]
        elif row["event"] == "linear_complete":
            totals["completed_dense_macs"] += row["macs"]
    a.check("recounted_actual_hooks", totals == COUNTS == meter["counts"] ==
            q["actual_forward_counts"] == run["actual_forward_counts"])
    labels = ["base"]+["fd_%d_%d_%s" % (g,h,s) for g in range(3) for h in range(2)
                     for s in ("plus","minus")]+["restored"]
    a.check("twenty_eight_actual_stages", set(stages) ==
            {kind+"."+label+".enter" for kind in KINDS for label in labels})
    for stage, rows in stages.items():
        kind = rows[0]["kind"]
        a.check("stage_kinds:" + stage, all(r["kind"] == kind for r in rows))
        for event in names:
            a.check("stage_entry:" + stage+"."+event, sum(r["event"] == event for r in rows) == 1)
        a.check("stage_block_events:" + stage, sum(r.get("events",0) for r in rows) == 8*KINDS[kind]["tokens"])
        a.check("stage_linear_macs:" + stage, sum(r.get("macs",0) for r in rows) ==
                4*({"image":312832,"speech":925696}[kind]))
    a.check("modal_report_order", [r["kind"] for r in q["reports"]] == ["image","speech"])
    for r in q["reports"]:
        kind = r["kind"]
        a.check("modality_completed:" + kind, r["status"] == "COMPLETED" and r["passed"] and
                r["optimizer_steps"] == 0 and r["fixed_direction_checks"] == 6 and
                r["exact_parameters_restored"] and r["active_flags_unchanged"] and r["restored_forward_bitwise"])
        a.check("modal_report_original:" + kind, a.read("results/"+kind+".QUALIFICATION.json") == r)
        a.check("three_fixed_groups:" + kind, [d["group"] for d in r["directions"]] == list(GROUPS))
        sides = {d["label"]: d for d in r["fd_sides"]}
        a.check("twelve_distinct_sides:" + kind, len(sides) == len(r["fd_sides"]) == 12)
        for gi, d in enumerate(r["directions"]):
            a.check("seed:" + kind+str(gi), d["seed"] == KINDS[kind]["seeds"][gi] and len(d["steps"]) == 2)
            for hi, row in enumerate(d["steps"]):
                h = STEPS[hi]
                a.check("fixed_step", row["step"] == h and row["step_hex"] == h.hex())
                for sign, label in ((1,"plus"),(-1,"minus")):
                    original = sides["fd_%d_%d_%s" % (gi,hi,label)]
                    a.check("side_binding", original["sign"] == sign and original["step"] == h and
                            original["utility"] == row["sides"][label])
                fd = (row["sides"]["plus"]-row["sides"]["minus"])/(2*h)
                error = abs(d["autodiff"]-fd)
                tolerance = 2e-8+2e-4*max(abs(d["autodiff"]),abs(fd))
                a.check("exact_fd_arithmetic", fd == row["finite_difference"] and error == row["absolute_error"]
                        and tolerance == row["tolerance"] and row["passed"] == (error <= tolerance))
                a.check("weak_direction_flag", row["weak_direction"] ==
                        (max(abs(fd),abs(d["autodiff"])) < 1e-7))
    a.check("private_thirty_eight", len(q["private_tensor_files"]) == 38 and
            set(q["private_tensor_files"]) == set(run["private_tensor_names_present"]))
    a.report["source_json_review"] = dict(actual_counts=totals, scalar_iterations=2240,
        actual_hook_rows=len(meter["rows"]), scope="Original JSON, bytes and observed hooks; no model replay.",
        resource_claim="One CPU and per-process AS16GiB; no aggregate cap inferred.",
        scientific_seconds=sup["scientific_seconds"], entry_seconds=q["elapsed_seconds"])
    return q
