"""SOURCE_ONLY: fixed 64-context schedule; no optimizer or parameter adoption."""
from fractions import Fraction
import torch
from composite_refinement import CompositePrefixTable, KINDS
from composite_training import differentiate_context, fixed_policy_value
from composite_live import LiveCompositeEpisode
from composite_reference import fixed_policy, deterministic_baseline_policy
from training_implicit_ndu import Trace
from joint_records import (plain, tensor_bytes, prefix_payload, live_snapshot,
                           trace_work, model_work, detached)

BASELINES = ("STOP", "BOTH_NOW", "IMAGE_THEN_SPEECH", "SPEECH_THEN_IMAGE",
             "IMAGE_TWICE", "SPEECH_TWICE")
ALLOCATION = (Fraction(1, 2), Fraction(1, 2))


def run_one(ordinal, loaded, predictors, fence, mean_image, binding, gate,
            costs, words, evidence, aggregate, current, comparator):
    if current or len(words) != 2:
        raise ValueError("fresh retained attempt and two predeclared live words")
    current.update(ordinal=ordinal, phase="CREATED", table=None, live=None,
                   traces={}, baselines={}, comparator=None, gradient_registry=None,
                   graph=None, live_snapshots=[], parameter_updates=0)
    evidence.event("context_started", {"ordinal": ordinal, "weight": "1/64"})
    table = CompositePrefixTable(loaded, predictors, "train", ordinal,
                                 fence, mean_image, binding)
    current["table"] = table
    current["phase"] = "TABLE_PREPARE"
    evidence.clock()
    table.prepare()
    evidence.event("table_complete", {"ordinal": ordinal, "work": table.completed_work()})
    baseline_trace = Trace(maximum_calls=64)
    oracle_trace = Trace(maximum_calls=128)
    current["traces"].update(baselines=baseline_trace.records, oracle=oracle_trace.records)
    baseline_graphs, baseline_rows = {}, {}
    current["phase"] = "BASELINES_BEFORE_BACKWARD"
    with torch.no_grad():
        for name in BASELINES:
            evidence.clock()
            start = len(baseline_trace.records)
            value, graph = fixed_policy_value(
                table, gate, deterministic_baseline_policy(name), baseline_trace, costs
            )
            row = {"value": float(value), "graph": plain(graph),
                   "trace": plain(baseline_trace.records[start:]),
                   "own_setup_contract": True}
            baseline_graphs[name] = {"value": value, "graph": graph}
            baseline_rows[name] = row
            current["baselines"][name] = row
        # Same setup tariff as the fixed full-support learned-half policy.
        # This is a comparator convention, not a claim its planner used 5 backups.
        common_setup, setup_ledger = costs.setup_cost(
            table.completed_work()["declared_dense_macs"], 4, 5
        )
        evidence.clock()
        oracle_journal = {}
        current["oracle_journal"] = oracle_journal
        oracle = comparator(table, costs, common_setup, oracle_trace, oracle_journal)
        current["comparator"] = oracle
    prefix = evidence.frame(ordinal, "prefix_before_backward", tensor_bytes(
        prefix_payload(table, baseline_graphs, oracle)
    ))
    baseline_ref = evidence.json_row("BASELINES", {
        "ordinal": ordinal, "table_status": table.journal["status"],
        "fixed_baselines": baseline_rows, "deterministic_oracle": plain(oracle),
        "oracle_trace": plain(oracle_trace.records),
        "oracle_common_setup": plain(common_setup), "setup_ledger": plain(setup_ledger),
        "prefix_frame": prefix, "before_backward": True,
    })
    current["baseline_retained"] = baseline_ref
    current["prefix_retained"] = prefix
    evidence.event("baselines_retained", {"ordinal": ordinal, "row": baseline_ref})
    # This is the only backward over this table. It consumes the attached graph.
    learned_trace = Trace(maximum_calls=16)
    current["traces"]["learned"] = learned_trace.records
    current["phase"] = "FULL_JOINT_GRADIENT"
    evidence.clock()
    value, gradient, graph = differentiate_context(
        table, gate, fixed_policy(ALLOCATION), learned_trace, costs
    )
    current["gradient_registry"] = aggregate.add(ordinal, value, gradient)
    current["graph"] = graph
    current["value"] = float(value)
    if graph["setup_cost"] != common_setup or table.journal["status"] != "BACKWARD_CONSUMED":
        raise ArithmeticError("same learned setup and exactly consumed graph")
    evidence.event("gradient_complete", {
        "ordinal": ordinal, "value": float(value),
        "full_gradient_registry": current["gradient_registry"],
        "trace_work": trace_work(learned_trace.records),
    })
    del gradient
    # Fresh live model execution uses only selected masks. Table APIs guarded
    # by _ready are never called here; comparisons read saved nodes directly.
    current["phase"] = "FRESH_SELECTED_ONLY_LIVE"
    live = LiveCompositeEpisode(loaded, predictors, "train", ordinal, fence,
                                mean_image, binding, costs)
    current["live"] = live
    with torch.no_grad():
        evidence.clock()
        live.start()
        current["live_snapshots"].append(live_snapshot(live, table))
        while not live.state.forced_stop:
            evidence.clock()
            tick = len(live.journal["ticks"])
            if tick >= 2:
                raise RuntimeError("two-tick finite horizon")
            live.tick(gate, ALLOCATION, words[tick])
            current["live_snapshots"].append(live_snapshot(live, table))
        outputs, terminal = live.stop()
        expected_terminal = sum(
            table.nodes[k][step]["terminal"]
            for k, step in (("image", live.state.image_steps),
                            ("speech", live.state.speech_steps))
        ) / 2
        if not torch.equal(terminal, expected_terminal):
            raise ArithmeticError("live terminal equals the identical saved prefix terminal")
    evidence.event("live_complete", {"ordinal": ordinal,
        "state": plain(live.state), "ticks": len(live.journal["ticks"]),
        "model_work": model_work(table, live)})
    post = evidence.frame(ordinal, "live_after_backward", tensor_bytes({
        "schema": "hepta.constructed-joint.private-live.v1", "ordinal": ordinal,
        "snapshots": current["live_snapshots"], "final_outputs": outputs,
        "terminal": terminal, "learned_graph": graph,
    }))
    current["phase"] = "NUMERICAL_WORK_COMPLETE"
    work = context_work(current)
    row = {
        "ordinal": ordinal, "weight": "1/64", "context": table.metadata,
        "learned_value": float(value), "learned_graph": plain(graph),
        "gradient_registry": current["gradient_registry"],
        "gradient_vector_retained": False,
        "table_journal": plain(table.journal),
        "learned_trace": plain(learned_trace.records),
        "live_journal": plain(live.journal), "live_words": list(words),
        "live_words_used": len(live.journal["ticks"]),
        "live_is_not_estimator_of_expected_NDU": True,
        "live_snapshots_metadata": [
            {"state": s["state"], "comparisons": s["comparisons"]}
            for s in current["live_snapshots"]],
        "baseline_row": baseline_ref, "prefix_frame": prefix, "post_frame": post,
        "actual_work": work, "parameter_updates": 0,
        "H_inverse_interval_proof": False,
    }
    row_ref = evidence.json_row("CONTEXTS", row)
    evidence.event("context_complete", {"ordinal": ordinal, "row": row_ref})
    current["phase"] = "COMPLETE"
    return {"ordinal": ordinal, "value": float(value), "work": work,
            "baseline_values": {n: baseline_rows[n]["value"] for n in BASELINES},
            "context_row": row_ref, "baseline_row": baseline_ref}


def context_work(current):
    table, live = current.get("table"), current.get("live")
    if table is None:
        return {"model_api_started": 0, "model_api_completed": 0,
                "dense_macs_completed": 0, "failed_model_work_unknown": False,
                "scalar": {}, "parameter_updates": 0}
    scalar = {name: trace_work(records) for name, records in current["traces"].items()}
    attempts = table.journal.get("recursive_attempts", [])
    live_ticks = [] if live is None else live.journal.get("ticks", [])
    gate_started = len(attempts) + sum(r.get("gate_started", False) for r in live_ticks)
    gate_completed = sum(r.get("status") == "SUCCEEDED" for r in attempts)
    gate_completed += sum(r.get("gate_completed", False) for r in live_ticks)
    return {
        **model_work(table, live), "scalar": scalar,
        "gate_started": gate_started, "gate_completed": gate_completed,
        "gate_dense_macs_completed": 1944 * gate_completed,
        "model_autograd_started": int(table.journal.get("backward_started", False)),
        "model_autograd_completed": int(table.journal.get("backward_completed", False)),
        "failed_backward_work_unknown": table.journal.get("failed_backward_work_unknown", False),
        "diagnostic_sqrt_completed_lower_bound": sum(
            len(row["graph"]["law_rows"]) for row in current.get("baselines", {}).values()
        ) + (0 if current.get("graph") is None else len(current["graph"]["law_rows"])),
        "failed_extra_numerical_work_not_inferred_zero": current.get("phase") not in (
            "COMPLETE", "NUMERICAL_WORK_COMPLETE"),
        "parameter_updates": 0,
    }


def failure_payload(current):
    table, live = current.get("table"), current.get("live")
    return {
        "phase": current.get("phase"), "ordinal": current.get("ordinal"),
        "nodes": {} if table is None else table.nodes,
        "contexts": {} if table is None else {
            k: getattr(s, "context", None) for k, s in table.streams.items()},
        "live_snapshots": current.get("live_snapshots", []),
        "live_outputs": {} if live is None else live.current_outputs,
        "learned_graph": current.get("graph"),
    }


def failure_projection(current):
    table, live = current.get("table"), current.get("live")
    return plain({
        "phase": current.get("phase"), "ordinal": current.get("ordinal"),
        "table_journal": None if table is None else table.journal,
        "live_journal": None if live is None else live.journal,
        "trace_records": current.get("traces", {}),
        "baselines": current.get("baselines", {}),
        "comparator": current.get("comparator"),
        "oracle_journal": current.get("oracle_journal"),
        "gradient_registry": current.get("gradient_registry"),
        "baseline_retained": current.get("baseline_retained"),
        "prefix_retained": current.get("prefix_retained"),
        "actual_work": context_work(current),
    })
