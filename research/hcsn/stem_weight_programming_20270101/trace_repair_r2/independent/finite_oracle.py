"""Independent finite storage oracle; no production model or solver imports."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import time

BASE = "ff7a0dc462821bdfc168728f29168cc189846fab"
DIMS = ("state_width", "event_width", "output_width", "rule_count")
ARRAYS = ("initial_state", "guard_weights", "guard_bias", "update_weights", "output_weights")


class AuditRejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise AuditRejected(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate_json_key")
        value[key] = item
    return value


def parse(raw):
    require(type(raw) is bytes and 0 < len(raw) <= 131072, "bounded_bytes_required")
    def reject_constant(value):
        raise AuditRejected("nonfinite_json_constant:" + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def integer(value, lower, upper):
    require(type(value) is int and lower <= value <= upper, "integer_range")
    return value


def bits(value, count):
    require(type(value) is list and len(value) == count, "bit_vector_shape")
    return tuple(integer(x, 0, 1) for x in value)


def model(raw):
    obj = parse(raw)
    require(type(obj) is dict and set(obj) == {"schema", "program", "point_f32_le", "identity"}, "model_fields")
    require(obj["schema"] == "hepta.object-task.model.v1", "model_schema")
    p = obj["program"]
    require(type(p) is dict and set(p) == {"schema", *DIMS, *ARRAYS}, "program_fields")
    require(p["schema"] == "hepta.program-cell.numeric.v1", "program_schema")
    for name, expected in zip(DIMS[:3], (4, 9, 6)):
        require(integer(p[name], 1, 32) == expected, "fixed_dimensions")
    r = integer(p["rule_count"], 1, 26)
    lengths = (4, r * 13, r, 4 * r, 6 * r)
    limits = ((0, 1), (-1, 1), (-4, 0), (-1, 1), (0, 1))
    for name, length, (low, high) in zip(ARRAYS, lengths, limits):
        require(type(p[name]) is list and len(p[name]) == length, "array_shape:" + name)
        for item in p[name]:
            integer(item, low, high)
    for row in range(r):
        guard = p["guard_weights"][13 * row:13 * (row + 1)]
        require(set(guard[4:]) <= {0, 1} and sum(guard[4:]) == 1, "canonical_event_guard")
        require(p["guard_bias"][row] == -guard[:4].count(1), "canonical_guard_bias")
    require(type(obj["point_f32_le"]) is str, "point_hex_type")
    try:
        point = bytes.fromhex(obj["point_f32_le"])
    except ValueError as exc:
        raise AuditRejected("point_hex") from exc
    require(len(point) == 40 and point.hex() == obj["point_f32_le"], "canonical_point_hex")
    f = struct.unpack("<10f", point)
    require(all(math.isfinite(v) and 0 <= v <= 1 for v in f), "point_finite_convex")
    require(all(0 < f[i] < 1 for i in (0, 1, 7, 8)), "point_interior")
    require(all(f[i] == 0 for i in (2, 3, 4, 5, 6, 9)), "point_sparse")
    require(f[0] + f[1] == 1 and f[7] + f[8] == 1, "point_complement")
    require(digest(canonical(p) + point) == obj["identity"], "model_identity")
    require(canonical(obj) == raw, "canonical_model_bytes")
    return obj, point


def step(program, state, event):
    """Boolean conjunction interpretation independent of the dense affine code."""
    r = program["rule_count"]
    guards = []
    for row in range(r):
        g = program["guard_weights"][13 * row:13 * (row + 1)]
        guards.append(int(g[4 + event] == 1 and all(
            coefficient == 0 or bit == (coefficient == 1)
            for bit, coefficient in zip(state, g[:4]))))
    selected = next((i for i, yes in enumerate(guards) if yes), None)
    active = tuple(int(i == selected) for i in range(r))
    update = [0] * 4 if selected is None else [program["update_weights"][j * r + selected] for j in range(4)]
    output = (0,) * 6 if selected is None else tuple(program["output_weights"][j * r + selected] for j in range(6))
    new = tuple(int(bit + change >= 1) for bit, change in zip(state, update))
    return new, output, tuple(guards), active


def problem(parent_raw, contract):
    parent, point = model(parent_raw)
    require(type(contract) is dict and contract.get("base_commit") == BASE, "contract_base")
    require(contract.get("schema") == "hepta.object-task.trace-repair.contract.v1", "contract_schema")
    for key in ("parent_model_id", "parent_program_id", "parent_model_sha256", "point_sha256", "evidence_sha256", "trace_sha256"):
        value = contract.get(key)
        require(type(value) is str and len(value) == 64 and set(value) <= set("0123456789abcdef"), "contract_hash:" + key)
    require(contract["parent_model_id"] == parent["identity"] and contract["parent_model_sha256"] == digest(parent_raw), "parent_binding")
    require(contract["parent_program_id"] == digest(canonical(parent["program"])) and contract["point_sha256"] == digest(point), "program_point_binding")
    for key, value in (("protection", "all_other_binary_state_event_pairs"),
                       ("editable_domain", "active_rule_update_and_output"),
                       ("adoption", "fresh_session_only")):
        require(contract.get(key) == value, "contract_scope:" + key)
    integer(contract.get("max_changed_coordinates"), 0, 10)
    integer(contract.get("max_l1"), 0, 14)
    target = contract.get("target")
    require(type(target) is dict and set(target) == {"state", "event", "next_state", "output"}, "target_fields")
    state, event = bits(target["state"], 4), integer(target["event"], 0, 8)
    boundary = bits(target["next_state"], 4), bits(target["output"], 6)
    p = parent["program"]
    selected = next((i for i, value in enumerate(step(p, state, event)[3]) if value), None)
    require(selected is not None, "unmatched_target")
    rows = []
    for s in itertools.product((0, 1), repeat=4):
        for e in range(9):
            old = step(p, s, e)
            expected = boundary if (s, e) == (state, event) else old[:2]
            rows.append((s, e, old, expected))
    affected = [row for row in rows if row[2][3][selected]]
    r = p["rule_count"]
    old_column = tuple(p["update_weights"][j * r + selected] for j in range(4)) + tuple(p["output_weights"][j * r + selected] for j in range(6))
    examined = feasible = optimal_count = 0
    minimum = None
    for update in itertools.product((-1, 0, 1), repeat=4):
        for output in itertools.product((0, 1), repeat=6):
            examined += 1
            if not all((tuple(int(b + d >= 1) for b, d in zip(s, update)), output) == wanted for s, _, _, wanted in affected):
                continue
            feasible += 1
            distance = sum(abs(a - b) for a, b in zip(update + output, old_column))
            if minimum is None or distance < minimum:
                minimum, optimal_count = distance, 1
            elif distance == minimum:
                optimal_count += 1
    return parent, point, rows, selected, dict(assignments_examined=examined,
        feasible_assignments=feasible, minimum_l1=minimum, minimum_assignment_count=optimal_count)


def audit(parent_raw, candidate_raw, contract):
    parent, point, rows, selected, optimum = problem(parent_raw, contract)
    require(optimum["minimum_l1"] is not None, "infeasible_target_protection")
    child, child_point = model(candidate_raw)
    p, c = parent["program"], child["program"]
    require(child_point == point, "protected_point_changed")
    for name in (*DIMS, "initial_state", "guard_weights", "guard_bias"):
        require(p[name] == c[name], "protected_field_changed:" + name)
    changes = []
    r = p["rule_count"]
    for field in ("update_weights", "output_weights"):
        for index, (before, after) in enumerate(zip(p[field], c[field])):
            if before != after:
                require(index % r == selected, "unowned_column_changed")
                changes.append(dict(field=field, index=index, before=before, after=after))
    require(len(changes) <= contract["max_changed_coordinates"], "changed_coordinate_budget")
    l1 = sum(abs(item["after"] - item["before"]) for item in changes)
    require(l1 <= contract["max_l1"], "l1_budget")
    changed_inputs = []
    target = contract["target"]
    target_key = tuple(target["state"]), target["event"]
    for state, event, old, wanted in rows:
        new = step(c, state, event)
        if (state, event) == target_key:
            require(new[:2] == wanted, "target_boundary_failed")
        else:
            require(new == old, "protected_transition_changed")
        if new != old:
            changed_inputs.append(dict(state=list(state), event=event))
    require(l1 == optimum["minimum_l1"], "candidate_not_minimum_l1")
    return dict(schema="hepta.rsi.finite-edit.independent-result.v2", status="verified",
        parent_model_id=parent["identity"], candidate_model_id=child["identity"],
        candidate_program_id=digest(canonical(c)), candidate_sha256=digest(candidate_raw),
        preserved_point_sha256=digest(point), selected_rule=selected, checked_inputs=len(rows),
        protected_inputs=len(rows)-1, changed_inputs=changed_inputs, changed_coordinates=changes,
        actual_l1=l1, optimality=optimum, native_execution=False,
        evidence_provenance_checked=False, new_task_quality_claimed=False,
        live_state_migration_claimed=False, solver_imported=False)


def main():
    parser = argparse.ArgumentParser()
    for name in ("parent", "candidate", "contract", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    paths = {name: Path(getattr(args, name)) for name in ("parent", "candidate", "contract")}
    paths.update(oracle=Path(__file__), protocol=Path(__file__).with_name("PROTOCOL.json"))
    raw = {name: path.read_bytes() for name, path in paths.items()}
    before = {name: digest(value) for name, value in raw.items()}
    start = time.perf_counter()
    try:
        result = audit(raw["parent"], raw["candidate"], parse(raw["contract"]))
    except (AuditRejected, ValueError, TypeError, KeyError, OverflowError) as exc:
        result = dict(status="rejected", error_type=type(exc).__name__, reason=str(exc))
    result.update(input_sha256=before, elapsed_seconds=time.perf_counter()-start,
        after_sha256={name: digest(path.read_bytes()) for name, path in paths.items()})
    if result["after_sha256"] != before:
        result.update(status="rejected", reason="input_changed_during_audit")
    (output / "RESULT.json").write_bytes(canonical(result))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
