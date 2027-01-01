"""Read-only full declared graph; no new owner, numerical inverse or dispatch."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.owner_observation import capture, require_current
from h36_p256_fixed_family_v1.graph_input import read_inputs
from h36_p256_fixed_family_v1.selection import read_snapshot, need, encode, sha
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from .contract import FullGraphEvidence
from .meter import Meter
from . import admission, numeric, policy, records, sources


def _current(nodes, values, ids, view, m):
    node = nodes[ids[tuple(view["progress"])]]
    if view["tail_mode"]:
        action = numeric.tail(node, view["slot"], m.p["tables"], m)
        raw, version = policy.version(node, (action,), 0, m.p["scope_digest"],
                                      m, slot=view["slot"])
        value, actions = action.value, (action,)
    else:
        result = values[node.index]
        raw, version = result.policy_raw, result.policy_version
        value, actions = result.value, result.actions
    need([a.label for a in actions] == [a["action"] for a in view["legal_actions"]],
         "CURRENT_COMPLETE_LEGAL_ACTIONS")
    m.p["current_policy_version_raw"] = raw
    m.p["current_value"], m.p["current_actions"], m.p["current_policy_version"] = (
        value, actions, version)
    return value, actions


def evaluate_graph(controller, *, expected_source_generation, work, trace):
    m = Meter(work, trace, (controller, expected_source_generation))
    p = trace
    p.update(originals=[], original_bytes=0, pending_original=None,
             input_trace={}, capture_before={}, capture_after={})
    try:
        admission.profile(m)
        p["library_before"] = _counters()
        _counter_gate(p["library_before"])
        before, basis_before = sources.verify(expected_source_generation, m)
        records.retain(p, "source_before.json", before, 65536)
        records.retain(p, "basis_before.json", basis_before, 65536)
        snapshot = m.step("owner_capture", 2*1024*1024, lambda: capture(
            controller, work=work, trace=p["capture_before"]))
        view = m.step("snapshot", 64, lambda: read_snapshot(snapshot))
        p["snapshot"], p["view"] = snapshot, view
        records.retain(p, "snapshot.json", snapshot.raw, 65536)
        owner_before = encode(p["capture_before"]["owner_before"], 524288)
        records.retain(p, "owner_before.json", owner_before, 524288)
        from h36_p256_fixed_family_v1.common import begin
        begin(work, p["input_trace"], (controller, view))
        graph, ids, unused_plan, quality, originals = read_inputs(
            controller, view, work, p["input_trace"])
        for name, maximum in (("graph", 524288), ("plan", 2097152),
            ("quality", 131072), ("objective", 65536), ("setup", 32768),
            ("history", 655360)):
            records.retain(p, name + (".tsv" if name in ("graph", "plan") else ".json"),
                           originals[name], maximum)
        raw_nodes, ids = admission.freeze(graph, ids, originals, m)
        scope_raw = admission.scope(view, snapshot, quality, expected_source_generation, m)
        records.retain(p, "scope.json", scope_raw, 65536)
        nodes = admission.convert(raw_nodes, m)
        p["nodes"], p["ids"] = nodes, ids
        values = numeric.sweep(nodes, p["scope_digest"], m)
        value, actions = m.step("current", 64, lambda: _current(nodes, values, ids, view, m))
        records.retain(p, "current_policy_version.json",
                       p["current_policy_version_raw"], policy.MAX_POLICY_ROW)
        policy_raw = policy.whole_policy(values, p["scope_digest"], m)
        records.retain(p, "full_policy.json", policy_raw, policy.MAX_POLICY_BYTES)
        path, path_raw = policy.current_path(
            nodes, values, ids, view, quality.digest, snapshot.digest, m)
        records.retain(p, "current_path.json", path_raw, policy.MAX_PATH_BYTES)
        records.numeric_originals(nodes, values, m)
        after, basis_after = sources.verify(expected_source_generation, m)
        records.retain(p, "source_after.json", after, 65536)
        records.retain(p, "basis_after.json", basis_after, 65536)
        m.step("source_check", 8, lambda: need(
            before == after and basis_before == basis_after, "SOURCE_CHANGED"))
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
            p["library_after"] = _counters()
            _counter_gate(p["library_after"])
            need(p["library_after"] == p["library_before"],
                 "NO_UNDECLARED_TREE_INVERSE_OR_TRANSCENDENTAL_CALLS")
        m.step("owner_check", 64, owner_check)
        listing = records.manifest(m)
        def summary():
            raw = encode(dict(schema="hepta.h36-is-full-graph-result.v1",
                scope_digest=p["scope_digest"], source_generation=expected_source_generation,
                current_node=ids[tuple(view["progress"])], actual_slot=view["slot"],
                tail_mode=view["tail_mode"], bound=records.pair(value),
                declared_graph_policy_gap=value.hi-value.lo, denominator_bits=f.BITS,
                lower_policy_version=p["current_policy_version"],
                full_policy_sha256=p["whole_policy_digest"],
                current_path_sha256=sha(path_raw), originals=listing,
                nodes_completed=p["nodes_completed"], service_actions=p["service_actions"],
                tail_entries=p["tail_actions"], tables_per_side=37,
                old_plan_endpoints_used=False, original_inverse_calls=0,
                numerical_refinements=0, dispatch_calls=0, native_calls=0, model_calls=0,
                actual_owner_policy_feasibility_proved=False, true_policy_regret=None,
                execution_permission="DENY_ALL", storage_admission_proven=False,
                work_snapshot_stage="inside record_bytes before its final check",
                work_before=p["work_before"], work_after=work.snapshot(),
                operation_attempts=p["operation_attempts"],
                operation_returns=p["operation_returns"]), 262144)
            records.retain(p, "result.json", raw, 262144)
            return raw
        m.step("record_bytes", 262144, summary)
        def finish():
            out = FullGraphEvidence(snapshot, expected_source_generation, value, actions,
                path, p["whole_policy_digest"], tuple(p["originals"]), work.snapshot())
            p["provisional"] = out
            return out
        out = m.step("finish", 128, finish)
        p["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
