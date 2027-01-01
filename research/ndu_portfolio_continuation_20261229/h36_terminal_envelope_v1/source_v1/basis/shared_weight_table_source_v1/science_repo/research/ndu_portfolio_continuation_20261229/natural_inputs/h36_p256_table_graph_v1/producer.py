"""One read-only complete graph with the real owner, original h1 and same Work."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.owner_observation import capture, require_current
from h36_p256_fixed_family_v1.graph_input import read_inputs
from h36_p256_fixed_family_v1.selection import read_snapshot, need, encode, sha
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from h36_p256_fixed_family_v1.common import begin
from h36_p256_full_graph_v1 import admission, policy
from h36_p256_full_graph_v1.records import pair
from .contract import TableGraphEvidence, PUBLIC_N
from .meter import Meter
from . import grid, numeric, policy_records, records, sources


def _current(nodes, values, ids, view, table, m):
    node = nodes[ids[tuple(view["progress"])]]
    if view["tail_mode"]:
        row = numeric.query_row(node, view["slot"], m, purpose="current_tail")
        action = numeric.tail(node, view["slot"], m.p["tables"], table, m)
        row["waits"] = 36-view["slot"]
        numeric.close_row(row, m)
        raw, version = policy.version(node, (action,), 0, m.p["scope_digest"],
                                      m, slot=view["slot"])
        value, actions = action.value, (action,)
    else:
        result = values[node.index]
        raw, version = result.policy_raw, result.policy_version
        value, actions = result.value, result.actions
    need([a.label for a in actions] == [a["action"] for a in view["legal_actions"]],
         "CURRENT_COMPLETE_LEGAL_ACTIONS")
    width_limit = 1+36*(table.eta+table.error+3)
    need(table.n == PUBLIC_N and value.hi-value.lo <= width_limit
         and 1000*(value.hi-value.lo) < f.SCALE, "ACTUAL_N32_GRAPH_GAP_BOUND")
    m.p["current_policy_version_raw"] = raw
    m.p["current_value"], m.p["current_actions"], m.p["current_policy_version"] = (
        value, actions, version)
    m.p["whole_graph_raw_width_limit"] = width_limit
    return value, actions


def evaluate_graph(controller, *, expected_source_generation, work, trace):
    m = Meter(work, trace, (controller, expected_source_generation))
    p = trace
    p.update(originals=[], original_bytes=0, pending_original=None,
             input_trace={}, capture_before={}, capture_after={})
    try:
        m.step("retention_metadata", 4096, lambda: None)
        admission.profile(m)
        p["library_before"] = _counters()
        _counter_gate(p["library_before"])
        before, initial_before, basis_before = sources.verify(expected_source_generation, m)
        records.retain(p, "source_before.json", before, 65536)
        records.retain(p, "initial_before.json", initial_before, 65536)
        records.retain(p, "basis_before.json", basis_before, 65536)
        snapshot = m.step("owner_capture", 2*1024*1024, lambda: capture(
            controller, work=work, trace=p["capture_before"]))
        view = m.step("snapshot", 64, lambda: read_snapshot(snapshot))
        p["snapshot"], p["view"] = snapshot, view
        records.retain(p, "snapshot.json", snapshot.raw, 65536)
        owner_before = encode(p["capture_before"]["owner_before"], 524288)
        records.retain(p, "owner_before.json", owner_before, 524288)
        begin(work, p["input_trace"], (controller, view))
        graph, ids, unused_plan, quality, originals = read_inputs(
            controller, view, work, p["input_trace"])
        for name, maximum in (("graph", 524288), ("plan", 2097152),
            ("quality", 131072), ("objective", 65536), ("setup", 32768),
            ("history", 655360)):
            records.retain(p, name+(".tsv" if name in ("graph", "plan") else ".json"),
                           originals[name], maximum)
        raw_nodes, ids = admission.freeze(graph, ids, originals, m)
        nodes = admission.convert(raw_nodes, m)
        p["nodes"], p["ids"] = nodes, ids
        table = grid.build_grid(PUBLIC_N, expected_source_generation, m)
        records.retain(p, "original_h1_calls.json", p["grid_build"]["calls_raw"], 262144)
        records.retain(p, "inverse_table.json", table.raw, 65536)
        scope_raw = sources.scope(view, snapshot, quality, expected_source_generation, table, m)
        records.retain(p, "scope.json", scope_raw, 131072)
        values = numeric.sweep(nodes, p["scope_digest"], table, m)
        value, actions = m.step("current", 64, lambda: _current(
            nodes, values, ids, view, table, m))
        records.retain(p, "current_policy_version.json",
                       p["current_policy_version_raw"], policy.MAX_POLICY_ROW)
        policy_raw = policy_records.whole_policy(values, p["scope_digest"], m)
        records.retain(p, "full_policy.json", policy_raw, policy.MAX_POLICY_BYTES)
        path, path_raw = policy.current_path(
            nodes, values, ids, view, quality.digest, snapshot.digest, m)
        records.retain(p, "current_path.json", path_raw, policy.MAX_PATH_BYTES)
        records.numeric_originals(nodes, values, m)
        records.query_originals(m)
        after, initial_after, basis_after = sources.verify(expected_source_generation, m)
        records.retain(p, "source_after.json", after, 65536)
        records.retain(p, "initial_after.json", initial_after, 65536)
        records.retain(p, "basis_after.json", basis_after, 65536)
        m.step("source_check", 8, lambda: need(
            before == after and initial_before == initial_after and basis_before == basis_after,
            "SOURCE_CHANGED"))
        m.step("owner_capture", 2*1024*1024, lambda: require_current(
            controller, snapshot, work=work, trace=p["capture_after"]))
        observed = p["capture_after"]["capture"]
        owner_after = encode(observed["owner_after"], 524288)
        records.retain(p, "owner_after.json", owner_after, 524288)
        def owner_check():
            need(owner_before == owner_after
                 and controller.quality.raw == originals["quality"]
                 and controller.objective_raw == originals["objective"]
                 and controller.input_raw == originals["graph"]
                 and controller.joint.control["plan_tsv"].encode("ascii") == originals["plan"],
                 "OWNER_OR_INPUT_CHANGED")
        m.step("owner_check", 64, owner_check)
        def counters():
            p["library_after"] = _counters()
            _counter_gate(p["library_after"])
            calls = p["grid_build"]["calls"]
            need(len(calls) == PUBLIC_N+1
                 and all(r["local_returned"] and r["outer_completed"]
                         and r["primary"] is None and r["delta"] is not None for r in calls),
                 "COMPLETE_H1_COUNTER_HISTORY")
            expected = {key:value+sum(r["delta"][key] for r in calls)
                        for key, value in p["library_before"].items()}
            p["expected_library_after"] = expected
            need(p["library_after"] == expected, "NO_UNDECLARED_NUMERICAL_CALLS")
        m.step("counter_check", 4096, counters)
        listing = records.manifest(m)
        def summary():
            raw = encode(dict(schema="hepta.h36-is-table-graph-result.v1",
                scope_digest=p["scope_digest"], source_generation=expected_source_generation,
                table_digest=table.digest, grid_n=table.n,
                original_h1_calls_digest=table.calls_digest,
                current_node=ids[tuple(view["progress"])], actual_slot=view["slot"],
                tail_mode=view["tail_mode"], bound=pair(value),
                declared_graph_policy_gap=value.hi-value.lo, denominator_bits=f.BITS,
                whole_graph_raw_width_limit=p["whole_graph_raw_width_limit"],
                conditional_declared_graph_gap_upper="1/1000",
                lower_policy_version=p["current_policy_version"],
                full_policy_sha256=p["whole_policy_digest"], current_path_sha256=sha(path_raw),
                originals=listing, nodes_completed=p["nodes_completed"],
                service_actions=p["service_actions"], tail_entries=p["tail_actions"],
                original_tree_attempts=p["grid_build"]["solve_attempts"],
                original_tree_returns=p["grid_build"]["solve_returns"],
                interval_query_attempts=p["query_attempts"],
                interval_query_local_returns=p["query_returns"],
                library_before=p["library_before"], library_after=p["library_after"],
                old_plan_endpoints_used=False, dispatch_calls=0, external_native_calls=0,
                model_calls=0, actual_owner_policy_feasibility_proved=False,
                true_policy_regret=None, execution_permission="DENY_ALL",
                storage_admission_proven=False,
                work_snapshot_stage="inside record_bytes before its final check",
                work_before=p["work_before"], work_after=work.snapshot(),
                operation_attempts=p["operation_attempts"],
                operation_returns=p["operation_returns"]), 262144)
            records.retain(p, "result.json", raw, 262144)
            return raw
        m.step("record_bytes", 262144, summary)
        def finish():
            need(len(p["originals"]) == records.MAX_ORIGINAL_FILES,
                 "COMPLETE_ORIGINAL_COLLECTION")
            out = TableGraphEvidence(snapshot, expected_source_generation,
                table.digest, table.n, value, actions, path, p["whole_policy_digest"],
                tuple(p["originals"]), work.snapshot())
            p["provisional"] = out
            return out
        out = m.step("finish", 128, finish)
        p["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
