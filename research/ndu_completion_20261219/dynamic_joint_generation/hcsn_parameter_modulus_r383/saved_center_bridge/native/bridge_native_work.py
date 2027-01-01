"""SOURCE_ONLY fixed3 residual cases plus nine root-free local-input declarations."""
from fractions import Fraction as Q
from bridge_native_io import need, issue, unique_json, direct, write_new
from bridge_native_stream import retain_stream, small_exact
from bridge_native_loader import accept_original_inputs, saved_norms, saved_global_rows

COUNT_KEYS = (
    "integer_sqrt_attempts", "integer_sqrt_calls", "affine_rows_started",
    "affine_rows_completed", "affine_weight_coordinates_completed",
    "affine_endpoint_products_attempted", "affine_endpoint_products_completed")
SPECS = (("T0", 25), ("T1", 128), ("T2", 2))


def recorded_error(report, stage, error):
    item = dict(stage=stage, error=issue(error))
    if report["first_error"] is None:
        report["first_error"] = item
    else:
        report["secondary_errors"].append(item)


def save(root, label, value, budget, report, phase):
    row = {}
    report["streams"].append(row)
    phase["value"] = "RETAINING"
    try:
        return retain_stream(root, label, value, budget, row)
    finally:
        phase["value"] = "WORKING"


def checkpoint(root, label, value, report):
    row = {}
    report["small_writes"].append(row)
    return write_new(direct(root, label), small_exact(value), row)


def cooperative_boundary(phase):
    need(phase.get("stop_requested") is None,
         "pending resource stop before a new mathematical invocation")


def run_fixed(data, root, budget, report, phase):
    """No old norms/core invocation; one original case call per fixed trace."""
    from raw32_residual_point_model import OriginalPointModel
    from raw32_saved_center_bridge import center_bridge_case
    from raw32_local_tube_inputs import local_tubes_from_saved
    report.update(cases=[], adapters=[], cases_started=0, cases_returned=0,
                  adapters_started=0, adapters_returned=0, adapter_rows_returned=0,
                  source_model={}, saved_input_join={}, saved_norm_loads=[], saved_GLOBAL_load={},
                  candidate_entry_mode="ONE_ORIGINAL_POINT_MODEL_THREE_ORIGINAL_CASE_CALLS",
                  no_old_core_or_norm_call=True, root_free_A_choice_rows=0)
    retained = accept_original_inputs(data, report["saved_input_join"])
    binding_raw = data["SOURCE_ORIGINAL_CONTEXT_BINDING.json"]
    binding = unique_json(binding_raw)
    norms = []
    for ordinal in range(4):
        row = {}
        report["saved_norm_loads"].append(row)
        norms.append(saved_norms(data["PARAMETER_BOUNDS_%02d.private.json" % ordinal],
                                 ordinal, binding, row))
    global_rows = saved_global_rows(data["GLOBAL_TRACE.private.json"], report["saved_GLOBAL_load"])
    global_receipt = dict(bytes=1475412,
        sha256="5430e47a9799b5a971befcc1735a6d46b9e9d16a2d2e80e28cb8409aca0c7b83")
    save(root, "INPUT_JOIN", dict(join=report["saved_input_join"],
         norms=report["saved_norm_loads"], GLOBAL=report["saved_GLOBAL_load"]),
         budget, report, phase)
    model = None
    outer_error = None
    try:
        cooperative_boundary(phase)
        model = OriginalPointModel(binding_raw, retained["restored_parameter_words"],
             report["source_model"], residual_scale_band=(Q(0), Q(1)))
        need(model.journal["words_decoded"] == 346384, "fixed active center words")
        for case_id, reads in SPECS:
            cooperative_boundary(phase)
            row = dict(case_id=case_id, status="STARTED", invocation_attempted=False,
                       candidate_returned=False, case_receipt=None)
            report["cases"].append(row)
            candidate = {}
            failure = None
            checkpoint(root, "START_"+case_id+".private.json", dict(
                case_id=case_id, cases_started_before=report["cases_started"],
                candidate_call_scheduled_not_entered=True,
                mathematical_points_started=model.journal["mathematical_source_evaluations_started"],
                started_not_returned_is_not_a_completed_call=True), report)
            cooperative_boundary(phase)
            row["invocation_attempted"] = True
            report["cases_started"] += 1
            try:
                result = center_bridge_case(binding_raw, norms[0], retained,
                          case_id, model, candidate, interval_bits=160)
                row.update(candidate_returned=True, result=result)
                report["cases_returned"] += 1
            except BaseException as error:
                failure = error
                recorded_error(report, "case:"+case_id, error)
            finally:
                try:
                    row["case_receipt"] = save(root, "CASE_"+case_id, candidate,
                                               budget, report, phase)
                except BaseException as error:
                    recorded_error(report, "retain-case:"+case_id, error)
                    if failure is None:
                        failure = error
            row["work"] = candidate.get("interval_work", {}).get("work")
            row["status"] = "COMPLETE" if failure is None else "FAILED"
            if failure is not None:
                raise failure
            need(candidate["status"] == "COMPLETE" and len(candidate["steps"]) == reads,
                 "complete unchanged center case")
            anchors = tuple(h["input_words"] for h in retained["cases"][case_id]["hooks"]
                            if h["kind"] == "block" and h["layer"] == 1)
            for radius_index in (1, 2, 3):
                cooperative_boundary(phase)
                adapter = dict(case_id=case_id, radius_index=radius_index, status="PREPARING",
                               invocation_attempted=False, choices=[], candidate_journal={})
                report["adapters"].append(adapter)
                old = global_rows[(radius_index, case_id)]
                A = []
                failure = None
                try:
                    need(len(old["candidate_journal"]["steps"]) == reads,
                         "complete original positive-radius step menu")
                    for baseline, prior in zip(candidate["steps"], old["candidate_journal"]["steps"]):
                        b = max(Q(0), baseline["saved_input_rms_lower"] -
                            baseline["baseline_real_to_saved_input_error"] - prior["layer1_input_error"])
                        inverse = Q(1)/b if b > Q(1, 1024) else Q(1024)
                        adapter["choices"].append(dict(ordinal=len(A), minimum_rms=b,
                            inverse_sigma_upper=inverse, mode="RECIPROCAL_POSITIVE_FLOOR_OR_1024"))
                        report["root_free_A_choice_rows"] += 1
                        A.append(inverse)
                    cooperative_boundary(phase)
                    adapter.update(status="STARTED", invocation_attempted=True)
                    report["adapters_started"] += 1
                    local_tubes_from_saved(candidate, old, anchors, tuple(A),
                        row["case_receipt"], global_receipt, adapter["candidate_journal"])
                    report["adapters_returned"] += 1
                    report["adapter_rows_returned"] += len(adapter["candidate_journal"]["rows"])
                    adapter["status"] = "COMPLETE"
                except BaseException as error:
                    failure = error
                    adapter["status"] = "FAILED"
                    recorded_error(report, "local-input:"+case_id+":"+str(radius_index), error)
                finally:
                    try:
                        receipt = save(root, "LOCAL_INPUT_"+case_id+"_"+str(radius_index),
                                       adapter, budget, report, phase)
                    except BaseException as error:
                        recorded_error(report, "retain-local-input:"+case_id, error)
                        if failure is None:
                            failure = error
                if failure is not None:
                    raise failure
                adapter.clear()
                adapter.update(case_id=case_id, radius_index=radius_index, status="COMPLETE",
                               receipt=receipt, rows=reads, core_bound_calls=0, isqrt_calls=0)
            candidate.clear()
        sums = {key: sum(row["work"][key] for row in report["cases"]) for key in COUNT_KEYS}
        expected = dict(integer_sqrt_attempts=620, integer_sqrt_calls=620,
            affine_rows_started=38928, affine_rows_completed=38928,
            affine_weight_coordinates_completed=1551360,
            affine_endpoint_products_attempted=3102720,
            affine_endpoint_products_completed=3102720)
        need(sums == expected and report["cases_started"] == report["cases_returned"] == 3
             and model.journal["mathematical_source_evaluations_started"] ==
             model.journal["mathematical_source_evaluations_returned"] == 468,
             "unchanged complete mathematical center workload")
        need(report["adapters_started"] == report["adapters_returned"] == 9
             and report["adapter_rows_returned"] == report["root_free_A_choice_rows"] == 465,
             "independent fixed nine-adapter workload")
        model.journal["status"] = "COMPLETE"
        report["counts"] = sums
        report["scope"] = dict(center_cases=3, new_mathematical_source_points=468,
            separate_local_input_declarations=9, separate_adapter_rows=465,
            further_LOCAL_final_output_cases_solved=0, old_GLOBAL_or_norm_recomputations=0,
            original_radius_menu_unchanged=True, Torch_model_calls=0, H_calls=0, risk_calls=0,
            source_residual_scale_word_observed=False, normal_Q2_collection_complete=False,
            smaller_non_saturated_output_not_required=True,
            floating_point_new_theta_uniform_error_proved=False)
    except BaseException as error:
        outer_error = error
        if report["first_error"] is None:
            recorded_error(report, "fixed-driver", error)
        raise
    finally:
        try:
            report["source_model_receipt"] = save(root, "SOURCE_MODEL",
                report["source_model"], budget, report, phase)
        except BaseException as error:
            recorded_error(report, "retain-point-model", error)
            if outer_error is None:
                raise
