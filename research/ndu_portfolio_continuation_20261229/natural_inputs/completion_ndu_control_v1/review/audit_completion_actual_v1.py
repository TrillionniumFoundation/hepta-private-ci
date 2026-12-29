"""Read-only independent audit of frozen public completion-control evidence.

This imports no scientific package, Torch, NumPy, or native executable. It never
opens private archives, tensors, checkpoints, input media, or owner databases.
"""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import time

AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
KINDS = ("text", "image", "speech")
MAXIMUM = (32, 2, 2)
BUDGETS = (1000000, 1300000, 1610000)
POLICIES = ("native_ndu", *("priority_" + "_".join(p) for p in itertools.permutations(KINDS)),
            "greedy_completion_per_remaining_mac", "all_wait")
COST = {"text.initialize": (1048576, 1, 64, 0), "text.advance": (16384, 1, 1, 0),
        "text.readout": (0, 0, 0, 1), "image.initialize": (254464, 1, 28, 0),
        "image.readout": (58368, 1, 0, 3136), "speech.initialize": (655360, 1, 64, 0),
        "speech.readout": (270336, 1, 0, 16384), "wait": (0, 0, 0, 0)}
PRICE = (100, 1000000, 100000, 100)
LOSS = (6000000000, 3000000000, 4000000000)
TICKS = 10000000000
IDENTITIES = {"qualification": (69211, "d37137f3388bdbebc7ff97df9b2b13c525bee7f1d2580d4839a60716cb1d4fb1"),
 "run": (12951, "d27928edd6c9648ac03fd84175400e7f3bd338f1ab2b8a5d60a34bfb9f902bbd"),
 "rog": (4977, "3a35b2abdf6ebe1bd3c93e53c90f0f921fc8f448497aa483ba254e3be501f5e6"),
 "artifact": (2483, "08edddcabe77ac005ed049b61e81693413e3d14d4a21454d2a96555121487ed9")}
CHECKS = Counter()


def ensure(ok, label):
    if not ok:
        raise AssertionError(label)
    CHECKS[label] += 1


def raw(path, maximum=16777216):
    ensure(path.is_file() and not path.is_symlink(), "public_regular_file")
    ensure(path.stat().st_size <= maximum, "bounded_public_read")
    return path.read_bytes()


def ident(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read_json(path, expected=None):
    data = raw(path)
    if expected is not None:
        ensure((len(data), hashlib.sha256(data).hexdigest()) == expected, "original_identity")
    return json.loads(data)


def costs(values):
    return dict(zip(AXES, values))


def advance_action(index, progress):
    if progress == MAXIMUM[index]:
        return None
    if progress == 0:
        return KINDS[index] + ".initialize"
    return KINDS[index] + (".advance" if index == 0 and progress % 2 == 0 else ".readout")


def spent(progress):
    rows = [COST[advance_action(i, n)] for i in range(3) for n in range(progress[i])]
    return tuple(sum(r[j] for r in rows) for j in range(4))


def remaining(budget, progress):
    return tuple(a - b for a, b in zip((budget, 20, 171, 19536), spent(progress)))


def cleanup(progress):
    return 1 + sum(n < cap for n, cap in zip(progress, MAXIMUM))


def terminal(progress):
    return -sum(v for n, cap, v in zip(progress, MAXIMUM, LOSS) if n < cap) - cleanup(progress)*1000000


def fee(action):
    return 1000000 + sum(a*b for a, b in zip(COST[action], PRICE))


def legal(t, progress, budget):
    if t == 36:
        return []
    balance = remaining(budget, progress)
    quota = 79 - t - sum(progress)
    result = []
    for i in range(3):
        action = advance_action(i, progress[i])
        if action is None or any(c > b for c, b in zip(COST[action], balance)):
            continue
        after = list(progress); after[i] += 1
        if quota - 2 >= 35 - t + cleanup(after):
            result.append((action, tuple(after)))
    result.append(("wait", tuple(progress)))
    return result


def check_graph(graph):
    nodes, edges = graph["nodes"], graph["actions"]
    ensure(graph["semantic_graph_digest"] == digest({k:v for k,v in graph.items() if k != "semantic_graph_digest"}), "semantic_graph_digest")
    ensure(graph["bindings"]["state_map_digest"] == digest(nodes), "node_map_digest")
    ensure(graph["layer_count"] <= 40 and len(nodes) <= 4096 and len(edges) <= 16384, "native_static_caps")
    ensure(max(Counter(n["layer"] for n in nodes).values()) <= 128, "native_layer_width")
    ensure(graph["ticks_per_cu"] == TICKS and graph["initial_state_id"] == 0, "currency_initial_state")
    expected_profile = [struct.pack(">d", v).hex() for v in (1., .02, .005, .1, 4., .02)]
    ensure(graph["profile_words"] == expected_profile, "exact_f64_profile")
    rows = [[] for _ in nodes]
    for edge in edges:
        rows[edge["state_id"]].append(edge)
    levels = []
    for i, node in enumerate(nodes):
        ensure(node["id"] == i, "canonical_state_ids")
        levels.append(node["layer"])
        ensure([e["local_index"] for e in rows[i]] == list(range(len(rows[i]))), "canonical_local_actions")
        for edge in rows[i]:
            ensure(edge["count"] == 1 and nodes[edge["next_state_id"]]["layer"] == node["layer"] + 1, "singleton_next_layer")
    ensure(levels == sorted(levels), "topological_layer_order")
    if graph["schema"] == "hepta.completion-phase-dag.v1":
        budget = graph["mac_budget"]
        ensure(graph["bindings"]["objective_digest"] == digest(graph["objective"]), "objective_digest")
        ensure(not graph["future_tensor_or_rng_execution"] and not graph["stochastic_continuation_claim"], "metadata_only_success_quotient")
        for node, row in zip(nodes, rows):
            t, p = node["layer"], tuple(node["progress"])
            ensure(node["resources_remaining"] == costs(remaining(budget, p)), "graph_four_axis_balance")
            ensure(node["owner_operations_remaining"] == 79-t-sum(p), "graph_owner_quota")
            ensure(node["cleanup_operations"] == cleanup(p), "graph_cleanup_quota")
            ensure(node["terminal_value_ticks"] == (terminal(p) if t == 36 else None), "graph_terminal_ticks")
            expect = legal(t, p, budget)
            ensure([e["action"] for e in row] == [a for a,_ in expect], "complete_ordered_legal_actions")
            for edge, (action, following) in zip(row, expect):
                dest = nodes[edge["next_state_id"]]
                ensure(tuple(dest["progress"]) == following and edge["fee_ticks"] == fee(action), "graph_phase_and_fee")
                ensure(edge["resource_cost"] == costs(COST[action]) and edge["next_resources_remaining"] == dest["resources_remaining"], "edge_resource_debit")
                ensure(edge["owner_operation_cost"] == 1 + (action != "wait") and edge["next_owner_operations_remaining"] == dest["owner_operations_remaining"], "edge_operation_debit")
    return rows


def expected_input(graph, rows):
    bindings = ("objective_digest", "model_generation", "cost_schema_digest", "state_map_digest")
    lines = [["HEPTA_FINITE_NDU_DAG_V1"], ["BIND", *(graph["bindings"][k] for k in bindings)],
             ["PROFILE", *graph["profile_words"]],
             ["GRAPH", graph["layer_count"], len(graph["nodes"]), len(graph["actions"]), 0, TICKS]]
    for node, edges in zip(graph["nodes"], rows):
        lines.append(["NODE", node["id"], node["layer"], len(edges)])
        if edges:
            lines.extend(["ACTION", node["id"], e["local_index"], e["fee_ticks"], e["next_state_id"]] for e in edges)
        else:
            lines.append(["TERMINAL", node["id"], node["terminal_value_ticks"]])
    return ("\n".join("\t".join(map(str, line)) for line in lines)+"\n").encode()


def check_native(directory, graph):
    rows = check_graph(graph)
    input_bytes, output = raw(directory/"input.tsv"), raw(directory/"stdout.tsv")
    ensure(input_bytes == expected_input(graph, rows), "exact_tsv_from_graph")
    receipt = read_json(directory/"NATIVE_RECEIPT.json")
    ensure(receipt["stdin_sha256"] == ident(input_bytes)["sha256"] and receipt["stdout_sha256"] == ident(output)["sha256"], "native_stream_hashes")
    ensure(receipt["returncode"] == 0 and not receipt["external_timeout"] and receipt["numerical_gate_passed"], "native_actual_success")
    ensure(receipt["executable_sha256"] == "ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321", "actual_native_binary")
    lines = [line.split("\t") for line in output.decode("ascii").splitlines()]
    ensure(lines[0] == ["HEPTA_FINITE_NDU_DAG_RESULT_V1"] and lines[6] == ["AUTHORITY", "DENY_ALL"], "native_no_authority")
    ensure(lines[1][1:] == [graph["bindings"][k] for k in ("objective_digest","model_generation","cost_schema_digest","state_map_digest")], "native_bindings")
    ensure(lines[2] == ["INPUT", ident(input_bytes)["sha256"]] and lines[3][1:] == graph["profile_words"], "native_input_profile")
    ensure(list(map(int, lines[4][1:])) == [graph["layer_count"], len(graph["nodes"]), len(graph["actions"])], "native_counts")
    root = lines[5]; work = int(root[-1]); gap = float(root[-2])
    ensure(root[0] == "ROOT" and int(root[1]) == 0 and work == receipt["completed_operations"] <= 10000000, "native_work_bound")
    ensure(0 <= gap <= 1e-8, "fixed_native_gap_gate")
    offset, states, action_values = 7, [], []
    for node, edges in zip(graph["nodes"], rows):
        row = lines[offset]; offset += 1
        ensure(row[0] == "STATE" and int(row[1]) == node["id"] and int(row[2]) == node["layer"], "native_state_identity")
        choice = None if row[3] == "-" else int(row[3])
        optimum, policy = tuple(map(float,row[4:6])), tuple(map(float,row[6:8]))
        ensure(-4 <= optimum[0] <= optimum[1] <= 0 and -4 <= policy[0] <= policy[1] <= 0 and optimum[1] >= policy[0], "native_interval_consistency")
        values = []
        for edge in edges:
            a = lines[offset]; offset += 1
            ensure(a[:3] == ["ACTION", str(node["id"]), str(edge["local_index"])], "native_action_identity")
            value = tuple(map(float,a[3:5])); ensure(-4 <= value[0] <= value[1] <= 0, "action_interval_range")
            values.append(value)
        if edges:
            best = max(range(len(values)), key=lambda j:values[j][0])
            ensure(choice == best and optimum == (values[best][0], max(v[1] for v in values)), "selected_max_lower_and_tie")
        else:
            exact = Decimal(node["terminal_value_ticks"])/Decimal(TICKS)
            ensure(choice is None and optimum == policy and Decimal.from_float(policy[0]) <= exact <= Decimal.from_float(policy[1]), "terminal_exact_ticks_enclosed")
        states.append(dict(choice=choice, optimal=optimum, policy=policy)); action_values.append(values)
    ensure(offset == len(lines) and tuple(map(float,root[2:4])) == states[0]["optimal"] and tuple(map(float,root[4:6])) == states[0]["policy"], "native_root_and_complete_output")
    return dict(work=work, gap=gap, gap_f64_bits=struct.pack(">d",gap).hex(), states=states,
                actions=action_values, rows=rows, receipt=receipt)


def decimal_step(following, charge_ticks):
    """Independent 60-digit check of a fixed singleton-law backup, not a planner."""
    rho, lam = Decimal.from_float(.02), Decimal.from_float(.005)
    target = following - Decimal(charge_ticks)/Decimal(TICKS)
    u = target/(1+rho)
    for _ in range(12):
        exponential = (2*u).exp()
        logcosh = ((u.exp()+(-u).exp())/2).ln()
        residual = (1+rho)*u + lam*logcosh - target
        derivative = 1+rho+lam*(exponential-1)/(exponential+1)
        v = u-residual/derivative
        if abs(v-u) < Decimal("1e-52"):
            u=v; break
        u=v
    ensure(abs((1+rho)*u+lam*((u.exp()+(-u).exp())/2).ln()-target) < Decimal("1e-50"), "decimal_fixed_path_residual")
    return u


def audit_execution(report, summary, graph, native):
    budget = report["mac_budget"]
    ensure(report["passed"] and report["error"] is None and report["conditional_success_model"], "successful_actual_execution")
    ensure(report["run_id"] == summary["run_id"] and report["policy"] == summary["policy"], "run_summary_identity")
    ensure(report["graph_bindings"] == graph["bindings"] and report["graph_digest"] == graph["semantic_graph_digest"], "actual_immutable_graph")
    ensure(report["setup_fee_ticks"] == 10000000+report["deployment_completed_operations"] == summary["setup_fee_ticks"], "setup_work_price_once")
    ensure(not report["setup_fee_is_reserved_upper_bound"], "known_actual_setup_work")
    nodes = {(node["layer"], tuple(node["progress"])):node for node in graph["nodes"]}
    progress, total = (0,0,0), [0,0,0,0]
    expected_operations = {"controller:setup": ("controller", "setup", costs((0,0,0,0)), "succeeded", None)}
    expected_events = [("create_run",None,None)] + [("register",k,None) for k in (*KINDS,"controller")]
    expected_events += [("admit","controller","controller:setup"),("complete","controller","controller:setup")]
    history = {k:[] for k in KINDS}
    states_last = None
    ensure(len(report["slots"]) == len(summary["action_sequence"]) == 36, "actual_common_36_slots")
    for t, slot in enumerate(report["slots"]):
        ensure(slot["slot"] == t and tuple(slot["progress_before"]) == progress, "actual_phase_continuity")
        options = legal(t,progress,budget)
        ensure(slot["legal_actions"] == [a for a,_ in options] == slot["shared_before"]["legal_actions"], "actual_legal_action_filter")
        action = slot["action"]; following = dict(options)[action]
        ensure(summary["action_sequence"][t] == action and tuple(slot["progress_after"]) == following, "actual_selected_phase")
        node = nodes[(t,progress)]
        ensure(slot["state_id"] == node["id"], "actual_state_map_lookup")
        if report["policy"] == "native_ndu":
            state = native["states"][node["id"]]
            ensure(native["rows"][node["id"]][state["choice"]]["action"] == action, "native_policy_actually_executed")
        ensure(slot["fee_ticks"] == fee(action), "actual_slot_fee")
        ensure(slot["shared_before"]["remaining"] == costs(remaining(budget,progress)), "actual_prebalance")
        ensure(slot["shared_before"]["owner_operations_remaining"] == 79-t-sum(progress), "actual_prequota")
        ensure(slot["shared_after"]["remaining"] == costs(remaining(budget,following)), "actual_postbalance")
        ensure(slot["shared_after"]["owner_operations_remaining"] == 78-t-sum(following), "actual_postquota")
        ensure(slot["shared_after"]["legal_actions"] == [a for a,_ in legal(t+1,following,budget)], "next_actual_legal_actions")
        ensure(len(slot["decision_purity"]) == 64, "actual_planning_purity_gate_recorded")
        if states_last is not None:
            ensure(slot["shared_before"]["state_digest_by_process"] == states_last, "actual_model_digest_continuity")
        before_states=slot["shared_before"]["state_digest_by_process"].copy()
        dispatch=f"controller:slot:{t:02d}"
        expected_operations[dispatch] = ("controller","dispatch",costs((0,0,0,0)),"succeeded",None)
        expected_events.append(("admit","controller",dispatch))
        if action == "wait":
            ensure(slot["physical_record"] is None and before_states == slot["shared_after"]["state_digest_by_process"], "wait_has_no_model_execution")
        else:
            kind, local = action.split("."); rec=slot["physical_record"]
            outcome="stopped" if following[KINDS.index(kind)] == MAXIMUM[KINDS.index(kind)] else "succeeded"
            operation=f"model:{kind}:{t:02d}"
            ensure(rec["process_id"] == kind and rec["action"] == local and rec["operation_id"] == operation and rec["outcome"] == outcome, "actual_model_operation")
            ensure(rec["quoted_cost"] == rec["observed_cost"] == costs(COST[action]), "actual_quote_hook_exact")
            before_states[kind]=rec["state_digest"]
            ensure(before_states == slot["shared_after"]["state_digest_by_process"], "actual_transition_state_digest")
            expected_operations[operation]=(kind,local,rec["quoted_cost"],outcome,rec["state_digest"])
            expected_events += [("admit",kind,operation),("complete",kind,operation)]
            history[kind].append(rec)
        expected_events.append(("complete","controller",dispatch))
        total=[a+b for a,b in zip(total,COST[action])]
        progress=following; states_last=slot["shared_after"]["state_digest_by_process"]
    ensure(list(progress) == report["final_progress"] == summary["final_progress"], "actual_final_progress")
    ensure(report["completed"] == summary["completed"] == dict(zip(KINDS,[n==cap for n,cap in zip(progress,MAXIMUM)])), "completion_not_cleanup_stop")
    incomplete=[k for k,n,cap in zip(KINDS,progress,MAXIMUM) if n<cap]
    ensure([r["process_id"] for r in report["cleanup_records"]] == incomplete, "all_unfinished_cleanup")
    for rec in report["cleanup_records"]:
        kind=rec["process_id"];operation="cleanup:"+kind
        ensure(rec["operation_id"]==operation and rec["action"]=="stop" and rec["outcome"]=="stopped", "cleanup_terminal_operation")
        ensure(rec["quoted_cost"]==rec["observed_cost"]==costs((0,0,0,0)), "cleanup_no_neural_cost")
        expected_operations[operation]=(kind,"stop",costs((0,0,0,0)),"stopped",rec["state_digest"])
        expected_events += [("admit",kind,operation),("complete",kind,operation)]
        history[kind].append(rec)
    expected_operations["controller:close"]=("controller","close",costs((0,0,0,0)),"stopped",None)
    expected_events += [("admit","controller","controller:close"),("complete","controller","controller:close")]
    ensure(history == report["physical_history"], "entire_physical_history")
    ensure(report["terminal_value_ticks"] == terminal(progress), "terminal_loss_and_cleanup_price_once")
    owner=report["owner"]; initial=(budget,20,171,19536)
    ensure(owner["run"]["initial"]==costs(initial) and owner["run"]["remaining"]==costs(tuple(a-b for a,b in zip(initial,total))), "final_owner_four_axis_balance")
    ensure(owner["run"]["used_operations"] == len(expected_operations) == 37+sum(progress)+cleanup(progress) <= 80, "actual_total_operation_quota")
    ensure(len(owner["operations"])==len(expected_operations), "no_hidden_or_duplicate_reservation")
    for row in owner["operations"]:
        pid,action,charge,outcome,result = expected_operations[row["operation_id"]]
        ensure(row["process_id"]==pid and row["ticket"]["action"]==action and row["ticket"]["cost"]==charge and row["outcome"]==outcome, "owner_operation_matches_actual_action")
        if result is not None:
            ensure(row["result_digest"]==result, "owner_commit_matches_model_state")
    actual_events=[(r["kind"],r["process_id"],r["payload"].get("operation_id")) for r in owner["events"]]
    ensure(actual_events==expected_events, "causal_admit_model_complete_order")
    ensure([r["sequence"] for r in owner["events"]]==list(range(1,len(expected_events)+1)), "owner_causal_sequence_contiguous")
    for row in owner["processes"]:
        ensure(row["epoch"]==0 and row["status"]=="stopped" and row["pending_operation"] is None, "all_owner_frontiers_closed")
        ensure(row["binding"]["objective_digest"]==graph["bindings"]["objective_digest"] and row["binding"]["model_generation"]==graph["bindings"]["model_generation"], "all_owner_bindings_immutable")
        ensure(row["revision"]==sum(v[0]==row["process_id"] for v in expected_operations.values()), "owner_revision_equals_admissions")
    ensure(costs(total)==summary["validation"]["observed_cost"]==summary["validation"]["reserved_cost"], "summary_actual_cost")
    for kind in KINDS:
        expected={a:sum(r["observed_cost"][a] for r in history[kind]) for a in AXES[:3]}
        ensure(report["observed_model_counters"][kind]==expected, "global_hooks_equal_per_action_cost")
    ensure(not report["raw_inputs_or_tensor_values_published"] and not report["post_commit_tensor_snapshot_crash_recovery_proved"], "publication_and_crash_scope")
    with localcontext() as ctx:
        ctx.prec=60
        generation=Decimal(terminal(progress))/Decimal(TICKS)
        for row in reversed(report["slots"]):
            generation=decimal_step(generation,row["fee_ticks"])
        full=decimal_step(generation,report["setup_fee_ticks"])
    return dict(run_id=report["run_id"],policy=report["policy"],mac_budget=budget,
        action_sequence=summary["action_sequence"],completed=report["completed"],final_progress=list(progress),
        physical_cost=costs(total),owner_operations=len(expected_operations),causal_owner_events=len(expected_events),
        deployment_completed_operations=report["deployment_completed_operations"],setup_fee_ticks=report["setup_fee_ticks"],
        actual_native_gap_upper=report["native_gap_upper"],
        actual_native_gap_f64_bits=None if report["native_gap_upper"] is None else struct.pack(">d",report["native_gap_upper"]).hex(),
        generation_value_decimal60=str(generation),full_value_decimal60=str(full),
        wall_seconds=report["wall_seconds"],setup_seconds=report["setup_seconds"],graph_compile_seconds=report["graph_compile_seconds"],
        model_kernel_seconds=sum(r["numerical_kernel_seconds"] for values in history.values() for r in values),
        output_tensor_digests=report["output_tensor_digests"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actual-root",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args(); started=time.perf_counter()
    actual=Path(args.actual_root).resolve(); public=actual/"public_review"; result=public/"results"
    q=read_json(result/"QUALIFICATION.json",IDENTITIES["qualification"])
    run=read_json(public/"RUN_RECEIPT.json",IDENTITIES["run"])
    rog=read_json(actual/"ROG_RUN_RECEIPT.json",IDENTITIES["rog"])
    artifact=read_json(actual/"ARTIFACT_REVIEW.json",IDENTITIES["artifact"])
    ensure(q["passed"] and not q["failures"] and q["training_steps"]==0, "actual_qualification_passed_no_training")
    ensure(q["variance_on_each_modeled_edge"]==0 and q["three_independent_requests"], "limited_service_objective_scope")
    ensure(q["native_invocations"]==6 and q["global_torch_rng_preserved"] and q["source_and_input_unchanged"], "actual_purity_and_six_calls")
    ensure(run["scientific_exit_code"]==0 and not run["scientific_timeout"] and run["scientific_passed"], "actual_scientific_process_success")
    ensure(run["sources_unchanged"] and run["inputs_unchanged"] and not run["unexpected_public_files"], "actual_source_input_invariance")
    ensure(run["supervision"]["subreaper_readback"] and run["supervision"]["complete_tree_quiescent"] and run["process_tree_quiescent_before_artifact_io"], "actual_tree_stopped_before_artifact_read")
    ensure(rog["passed"] and rog["transport_exit_code"]==0 and not rog["transport_timed_out"] and not rog["cloud_execution_claimed"], "actual_rog_not_cloud_execution")
    ensure(rog["preflight"]["cgroup_before"]["memory.max"]=="2147483648" and rog["preflight"]["cgroup_before"]["cpu.max"]=="200000 100000", "actual_cgroup_caps")
    ensure(rog["cgroup_memory_peak_bytes"]<2147483648 and len(rog["preflight"]["affinity"])==2, "actual_memory_and_affinity")
    ensure(artifact["all_passed"] and artifact["source_count_verified"]==32 and artifact["public_members"]==102 and not artifact["private_payload_in_public_review"], "artifact_review_scope")
    ensure(len(run["source_before"])==32 and len(run["input_before"])==11, "source_and_private_identity_counts")
    for relative, identity in run["source_before"].items():
        ensure(ident(raw(public/"sources"/relative))==identity, "all32_public_source_exact_bytes")
    graphs={}; natives={}; report_rows=[]; actual_reports={}; counter_total={k:dict.fromkeys(AXES[:3],0) for k in KINDS}
    ensure([(r["mac_budget"],r["policy"]) for r in q["all_policy_runs"]]==list(itertools.product(BUDGETS,POLICIES)), "complete_fixed_27_policy_grid")
    for budget in BUDGETS:
        directory=result/f"b{budget}-native_ndu"
        graph=read_json(directory/"GRAPH.json")
        graphs[budget]=graph; natives[budget]=check_native(directory/"native_plan",graph)
    for summary in q["all_policy_runs"]:
        report=read_json(result/summary["run_id"]/"EXECUTION.json")
        row=audit_execution(report,summary,graphs[summary["mac_budget"]],natives[summary["mac_budget"]])
        actual_reports[summary["run_id"]]=report; report_rows.append(row)
        for kind in KINDS:
            for axis in AXES[:3]:counter_total[kind][axis]+=report["observed_model_counters"][kind][axis]
        references=q["reference_checks"][summary["run_id"]]
        for kind in KINDS:
            emitted=len(row["output_tensor_digests"][kind])
            ensure(references[kind]["emissions_checked"]==emitted, "all_emissions_reference_checked")
            if kind=="text":ensure(references[kind]["byte_prefix_exact"], "actual_text_reference_exact")
            else:ensure(references[kind]["maximum_absolute_error"]==0, "actual_reconstruction_reference_exact")
    comparisons=[]
    ensure([c["mac_budget"] for c in q["comparisons"]]==list(BUDGETS), "all_three_value_comparisons")
    for budget, summary in zip(BUDGETS,q["comparisons"]):
        directory=result/f"audit_{budget}"; graph=read_json(directory/"GRAPH.json")
        solution=check_native(directory,graph)
        ensure(read_json(directory/"COMPARISON.json")==summary, "comparison_original_equals_qualification")
        ensure(graph["layer_count"]==38 and len(graph["nodes"])==334 and len(graph["actions"])==333, "fixed_nine_actual_path_audit_shape")
        ensure(graph["deployment_actions_already_committed"] and graph["setup_uses_only_final_deployment_work"] and not graph["audit_work_included_in_deployment_fee"] and not graph["used_for_selection_or_training"], "no_audit_feedback_or_self_pricing")
        own=[r for r in report_rows if r["mac_budget"]==budget]
        ensure([r["policy"] for r in own]==list(POLICIES), "audit_all_fixed_policies")
        for i,row in enumerate(own):
            report=actual_reports[row["run_id"]]
            setup=solution["rows"][0][i]
            ensure(setup["fee_ticks"]==row["setup_fee_ticks"] and setup["next_state_id"]==1+i, "audit_setup_actual_work")
            for t,slot in enumerate(report["slots"]):
                state=1+t*9+i;edge=solution["rows"][state][0]
                ensure(edge["action"]==slot["action"] and edge["fee_ticks"]==slot["fee_ticks"] and edge["next_state_id"]==state+9, "audit_edges_are_actual_actions")
                ensure(graph["nodes"][state]["progress"]==slot["progress_before"] and graph["nodes"][state]["source_run_id"]==row["run_id"], "audit_path_source_binding")
            final=graph["nodes"][1+36*9+i]
            ensure(final["progress"]==row["final_progress"] and final["terminal_value_ticks"]==report["terminal_value_ticks"], "audit_terminal_actual_execution")
            interval=summary["full_values_in_declared_cu"][row["policy"]]
            ensure(tuple(interval)==solution["actions"][0][i], "reported_full_value_original_native")
            value=Decimal(row["full_value_decimal60"])
            ensure(Decimal.from_float(interval[0])<=value<=Decimal.from_float(interval[1]), "independent_decimal_full_value_enclosed")
            generation=Decimal(row["generation_value_decimal60"])
            gen_bounds=solution["states"][1+i]["policy"]
            ensure(Decimal.from_float(gen_bounds[0])<=generation<=Decimal.from_float(gen_bounds[1]), "independent_decimal_generation_enclosed")
            if i==0:
                ensure(report["deployment_completed_operations"]==natives[budget]["work"], "deployment_work_matches_native")
                original=natives[budget]["states"][0]["policy"]
                ensure(Decimal.from_float(original[0])<=generation<=Decimal.from_float(original[1]), "actual_policy_value_inside_deployment_enclosure")
            else:ensure(row["deployment_completed_operations"]==0, "baseline_no_unexecuted_native_fee")
            row["full_value_native_interval"]=interval
        ensure(len(summary["comparisons"])==8, "all_eight_baselines_retained")
        nd=summary["full_values_in_declared_cu"]["native_ndu"]
        for c in summary["comparisons"]:
            other=summary["full_values_in_declared_cu"][c["baseline"]]
            bounds=[math.nextafter(nd[0]-other[1],-math.inf), math.nextafter(nd[1]-other[0],math.inf)]
            ensure(c["native_minus_baseline_interval"]==bounds, "outward_comparison_difference")
            ensure(c["native_strictly_better"]==(bounds[0]>0) and c["baseline_strictly_better"]==(bounds[1]<0), "comparison_sign_not_cherry_picked")
        best=max(own[1:],key=lambda row:Decimal(row["full_value_decimal60"]))
        native_row=own[0]
        ensure([a for a in native_row["action_sequence"] if a!="wait"]==[a for a in best["action_sequence"] if a!="wait"], "observed_advantage_is_same_service_timing")
        comparisons.append(dict(mac_budget=budget,native_completed=native_row["completed"],native_work=natives[budget]["work"],
            native_gap_f64_bits=natives[budget]["gap_f64_bits"],best_listed_baseline=best["policy"],
            best_listed_difference=next(c["native_minus_baseline_interval"] for c in summary["comparisons"] if c["baseline"]==best["policy"]),
            identical_nonwait_action_sequence_to_best_baseline=True,native_initial_waits=next((i for i,a in enumerate(native_row["action_sequence"]) if a!="wait"),36),
            full_native_interval=nd,all_comparisons=summary["comparisons"],offline_audit_work=solution["work"]))
    fault=read_json(result/"admitted_fault/EXECUTION.json")
    ensure(not fault["passed"] and not fault["slots"] and fault["terminal_value_ticks"] is None, "expected_fault_not_success_quotient")
    ensure(fault["owner"]["run"]["used_operations"]==3 and q["fault"]["operations_spent"]==3, "fault_three_admissions")
    ensure(q["fault"]["actual_debit"]==q["fault"]["quoted_reservation"]==costs(COST["image.initialize"]), "fault_reserved_quote_not_refunded")
    ensure(q["fault"]["retry_rejected"] and q["fault"]["retry_neural_counters_before"]==q["fault"]["retry_neural_counters_after"], "fault_retry_no_physical_work")
    ensure(fault["observed_model_counters"]["image"]==dict(dense_macs=0,neural_calls=1,events=28), "fault_partial_observation_not_full_mac_consumption")
    for kind in KINDS:
        for axis in AXES[:3]:
            counter_total[kind][axis]+=q["offline_reference_neural_cost"][kind][axis]+fault["observed_model_counters"][kind][axis]
    ensure(counter_total==q["entire_experiment_neural_counters"], "entire_actual_model_work_reconciled")
    ensure(len(q["actual_run_preservation"])==28 and all(r["snapshot_error"] is None and r["private_snapshot"]["complete_write_returned"] and not r["private_snapshot"]["transactional_crash_recovery"] for r in q["actual_run_preservation"]), "all_28_private_forensics_retained_scope")
    ensure(len(q["malformed_native_outputs_rejected"])==q["declared_malformed_result_probes"]==16 and all(r["rejected"] for r in q["malformed_native_outputs_rejected"]), "sixteen_malformed_results_rejected")
    for kind in KINDS:
        emitted=[r["output_tensor_digests"][kind] for r in report_rows if r["completed"][kind]]
        ensure(emitted and all(x==emitted[0] for x in emitted), "completed_content_schedule_invariant_"+kind)
    files=[]
    for path in sorted(public.rglob("*")):
        if path.is_file():
            ensure(path.suffix.lower() not in (".pt",".npz",".sqlite",".wav",".jpg",".png",".zip"), "no_private_file_in_public_tree")
            files.append(dict(relative_path=str(path.relative_to(public)),**ident(raw(path))))
    report=dict(schema="hepta.completion-control-independent-public-audit.v1",passed=True,
        reviewer_script=ident(Path(__file__).read_bytes()),evidence_root=str(actual),
        original_identities={k:dict(bytes=v[0],sha256=v[1]) for k,v in IDENTITIES.items()},
        checks=dict(sorted(CHECKS.items())),actual_policy_runs=27,actual_slots=27*36,expected_charged_failures=1,
        independent_fixed_path_decimal_precision=60,decimal_values_are_independent_checks_not_formal_interval_proofs=True,
        entire_experiment_neural_counters=counter_total,fault_reserved_cost=q["fault"]["quoted_reservation"],fault_observed_counters=fault["observed_model_counters"],
        comparisons=comparisons,all_policy_results=report_rows,
        actual_scientific_seconds=run["scientific_seconds"],actual_full_transport_seconds=rog["complete_transport_wall_seconds"],
        actual_peak_cgroup_bytes=rog["cgroup_memory_peak_bytes"],native_calls_executed_by_reviewer=0,model_calls_executed_by_reviewer=0,
        private_payloads_opened_by_reviewer=0,training_steps=0,variance_on_modeled_edges=0,three_independent_requests=True,
        result_interpretation="All three best-baseline comparisons retain exactly the same non-wait service sequence; native delays its physical fees. This is declared completion-CU timing, not content, latency, stochastic diversification, or a shared semantic context.",
        unclosed_capabilities=["quality-calibrated utility","identified stochastic continuation law","shared cross-modal context","four-modal completion DAG within current caps","arbitrary post-commit snapshot crash recovery for this historical owner profile"],
        public_files=files,review_seconds=time.perf_counter()-started)
    destination=Path(args.output);destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open("xb") as f:f.write(json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n")
    print(json.dumps(dict(passed=True,output=str(destination),identity=ident(destination.read_bytes()),check_assertions=sum(CHECKS.values()),check_kinds=len(CHECKS),runs=27,slots=972,review_seconds=report["review_seconds"],model_calls=0,native_calls=0)))


if __name__ == "__main__":
    main()
