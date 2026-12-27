"""One bounded actual shared-task rebuild. No fit, model acquisition or risk oracle.
Caller owns source/runtime admission, fixed I/O paths, durable writes and deadlines.
"""
from english_pair_math import canonical, pin, need
from common_clock_inputs import load_saved_inputs, decode
from common_clock_graph import PhaseGraph
import common_clock_reference as phase
from task_rebuild_inputs import (export_shared_task, admit_task_supervision,
                                actual_task_returns, SCALED_RESULT_SHA256)
from task_rebuild_structure import (verify_same_graph_structure,
                                    verify_zero_risk_continuations)
from task_rebuild_values import (evaluate_task_graph, greedy_shared_policy,
                                fixed_and_constrained_comparison)

ORIGINAL_GRAPH = {"bytes": 6376979,
    "sha256": "2f5501706b13eeb33b79fd33de6ee1b649a4e1fec7cec74093505a87f426df09"}
ORIGINAL_TEACHER = {"bytes": 1062660,
    "sha256": "95460f6789da62476374f84abf796756ca4e3ec90e63bf37e8c173d1d51d53ad"}


def run_task_rebuild(original_pins, read_original, persist, tick, final_tick, state,
                     current_admission, candidate_raw, supervision_raw,
                     original_graph_raw, original_teacher_raw):
    need(type(state) is dict and not state, "fresh task rebuild execution prefix")
    state.update(schema="hepta.FIT64.shared-task-common-clock-execution.v1",
        complete=False, first_error=None, source_reads_before={}, source_reads_after={},
        trained_artifacts={}, phases={}, records={}, outputs={},
        actual_work={"Gram_solves": 0, "parameter_updates": 0, "encoder_forwards": 0,
                     "learned_P_steps": 0, "critic_fits": 0, "critic_reader_calls": 0,
                     "finite_risk_oracle_calls": 0, "old_head_reexecutions": 0,
                     "old_graph_or_NDU_reexecutions": 0},
        numeric_claim="original Python reference; no Rust whole-model deployment claim")
    records = state["records"]
    def save(name, value):
        raw = value if type(value) is bytes else canonical(value)
        persist(name, raw)
        state["outputs"][name] = pin(raw)
    def fresh(name):
        need(name not in records, "one invocation per declared new stage")
        records[name] = {}
        state["phases"][name] = "started"
        return records[name]
    try:
        need(pin(original_graph_raw) == ORIGINAL_GRAPH
             and pin(original_teacher_raw) == ORIGINAL_TEACHER,
             "accepted original graph and original values, read without old reexecution")
        original_graph, old_teacher = decode(original_graph_raw), decode(original_teacher_raw)
        saved = load_saved_inputs(original_pins, read_original, tick, state, current_admission)
        provenance = dict(saved["bindings"]["provenance"])
        provenance["training_result_sha256"] = SCALED_RESULT_SHA256

        exported = fresh("task_exports")
        heads = export_shared_task(candidate_raw, saved["bindings"]["head_identity"],
                                   provenance, tick, save, exported)
        state["phases"]["task_exports"] = "completed"
        save("TASK_EXPORT_RESULT.json", exported)
        admitted = fresh("supervision")
        indexed = admit_task_supervision(supervision_raw, saved, original_graph, tick, admitted)
        state["phases"]["supervision"] = "completed"
        save("TASK_SUPERVISION_ADMISSION.json", admitted)
        returned = fresh("task_returns")
        scores, errors, old_errors = actual_task_returns(heads, indexed, saved, tick, returned)
        state["phases"]["task_returns"] = "completed"
        save("TASK_PACKET_RETURNS.json", returned)
        save("FIT_TASK_SCORES_NEW.json", scores)

        graph_record = fresh("new_graph")
        graph = PhaseGraph(saved["rows"], saved["labels"], scores, saved["features"],
                           saved["P_states"], tick, graph_record).build()
        state["phases"]["new_graph"] = "completed"
        save("COMMON_CLOCK_GRAPH.json", graph_record)
        iso = fresh("graph_structure")
        verify_same_graph_structure(original_graph, graph, tick, iso)
        state["phases"]["graph_structure"] = "completed"
        save("GRAPH_ISOMORPHISM.json", iso)
        zero = fresh("zero_continuations")
        verify_zero_risk_continuations(graph, tick, zero)
        state["phases"]["zero_continuations"] = "completed"
        save("ZERO_RISK_CONTINUATIONS.json", zero)

        # This is the only meter for all NEW value work, including both prefixes.
        clock_work = phase.meter()
        state["clock_work"] = clock_work
        teacher = fresh("scalar_values")
        evaluate_task_graph(graph, teacher, clock_work)
        state["phases"]["scalar_values"] = "completed"
        save("COMMON_CLOCK_TEACHER.json", teacher)
        service_nodes = sum(row["kind"] == "service" for row in graph.nodes.values())
        need(service_nodes == 2144 and clock_work["flow_calls"] == service_nodes + 11*64,
             "complete new scalar graph and all22 prefix stages, one shared meter")

        policy_report = fresh("public_table")
        policy = greedy_shared_policy(graph, teacher, tick, policy_report)
        state["phases"]["public_table"] = "completed"
        save("SHARED_PUBLIC_POLICY.json", policy_report)
        witness = fresh("selected_values")
        evaluate_task_graph(graph, witness, clock_work, policy)
        state["phases"]["selected_values"] = "completed"
        save("COMMON_CLOCK_SELECTED_POLICY.json", witness)
        comparison = fresh("comparison")
        fixed_and_constrained_comparison(graph, teacher, witness, old_teacher,
                                         errors, old_errors, clock_work, tick, comparison)
        need(comparison["queried"]["zero_risk_witness"] is True,
             "actual complete selected table verifies the zero-risk theorem")
        state["phases"]["comparison"] = "completed"
        save("VALUE_COMPARISON.json", comparison)
        need(clock_work["flow_calls"] <= 3494 <= phase.CAPS["flow_calls"]
             and clock_work["first_error"] is None,
             "all scalar, selected-policy and independent full-LR flows share the original cap")
        clock_work["complete"] = True
        state["actual_work"].update(
            task_export_attempts=exported["attempts"],
            task_reader_attempts=returned["work"]["head_attempts"],
            task_typed_exports=exported["returns"],
            task_reader_calls=returned["work"]["head_returns"],
            task_projection_multiplies=returned["work"]["projection_multiplies"],
            independent_task_dot_multiplies=returned["independent_dot_multiplies"],
            independent_task_rne_checks=returned["independent_rne_checks"],
            saved_packet_score_joins=returned["expanded_packet_observations"],
            new_graph_constructions=1, scalar_DP_invocations=1,
            selected_table_DP_invocations=1, independent_fixed_LR_flow_calls=6,
            total_new_flow_calls=clock_work["flow_calls"])
        save("TASK_REBUILD_WORK.json", {"actual_work": state["actual_work"],
                                      "clock": clock_work, "graph": graph.work})
    except BaseException as exc:
        if state["first_error"] is None:
            state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
    finally:
        # Finalization uses the caller's reserved final deadline, not the work deadline.
        task_return_work = records.get("task_returns", {}).get("work", {})
        state["actual_work"].update(
            task_export_attempts=records.get("task_exports", {}).get("attempts", 0),
            task_typed_exports=records.get("task_exports", {}).get("returns", 0),
            task_reader_attempts=task_return_work.get("head_attempts", 0),
            task_reader_calls=task_return_work.get("head_returns", 0),
            task_projection_multiplies=task_return_work.get("projection_multiplies", 0),
            independent_task_dot_multiplies=records.get("task_returns", {}).get(
                "independent_dot_multiplies", 0),
            independent_task_rne_checks=records.get("task_returns", {}).get(
                "independent_rne_checks", 0),
            total_new_flow_calls=state.get("clock_work", {}).get("flow_calls", 0))
        failures = []
        for name in list(state["source_reads_before"]):
            try:
                final_tick()
                raw = read_original(name, after=True)
                need(type(raw) is bytes and pin(raw) == original_pins[name],
                     "full pinned original input after-read:" + name)
                state["source_reads_after"][name] = pin(raw)
            except BaseException as exc:
                failures.append({"name": name, "type": type(exc).__name__,
                                 "message": str(exc)[:2000]})
        state["input_after_read_failures"] = failures
        if failures:
            if state["first_error"] is None:
                state["first_error"] = {"type": "InputAfterReadFailure",
                                        "message": str(failures)[:2000]}
            raise ValueError("one or more original input after-reads failed")
    need(len(state["source_reads_before"]) == len(state["source_reads_after"]) == 270,
         "all270 original inputs read in full before and after")
    state["complete"] = True
    return state
