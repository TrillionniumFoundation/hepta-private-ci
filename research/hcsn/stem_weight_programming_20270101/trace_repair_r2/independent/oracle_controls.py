"""Synthetic controls for the independent oracle, before candidate inspection."""
import copy
import json
from pathlib import Path
import struct
import sys
import time
import traceback
from finite_oracle import AuditRejected, BASE, audit, canonical, digest


def artifact(program, point=None):
    point = point or struct.pack("<10f", .5, .5, 0, 0, 0, 0, 0, .5, .5, 0)
    return canonical(dict(schema="hepta.object-task.model.v1", program=program,
        point_f32_le=point.hex(), identity=digest(canonical(program) + point)))


def contract(parent):
    obj = json.loads(parent)
    return dict(schema="hepta.object-task.trace-repair.contract.v1", base_commit=BASE,
        parent_model_id=obj["identity"], parent_model_sha256=digest(parent),
        parent_program_id=digest(canonical(obj["program"])), point_sha256=digest(bytes.fromhex(obj["point_f32_le"])),
        evidence_sha256="1"*64, trace_sha256="2"*64, protection="all_other_binary_state_event_pairs",
        editable_domain="active_rule_update_and_output", max_changed_coordinates=10, max_l1=14,
        adoption="fresh_session_only", target=dict(state=[0]*4, event=2, next_state=[1,0,0,0], output=[0,1,0,0,0,0]))


def controls():
    p = dict(schema="hepta.program-cell.numeric.v1", state_width=4, event_width=9,
        output_width=6, rule_count=1, initial_state=[0]*4,
        guard_weights=[-1]*4 + [0,0,1,0,0,0,0,0,0], guard_bias=[0],
        update_weights=[0]*4, output_weights=[0]*6)
    c = copy.deepcopy(p); c["update_weights"][0] = 1; c["output_weights"][1] = 1
    parent, child = artifact(p), artifact(c)
    a = contract(parent)
    yield "feasible_exact", parent, child, a, None
    bad = copy.deepcopy(c); bad["update_weights"][1] = -1
    yield "nonminimal_same_behavior", parent, artifact(bad), a, "candidate_not_minimum_l1"
    zero = copy.deepcopy(a); zero["target"]["next_state"] = [0]*4; zero["target"]["output"] = [0]*6
    yield "already_met", parent, parent, zero, None
    broad = copy.deepcopy(p); broad["guard_weights"][:4] = [0]*4
    broad_raw = artifact(broad)
    yield "protected_output_conflict", broad_raw, broad_raw, contract(broad_raw), "infeasible_target_protection"
    unmatched = copy.deepcopy(a); unmatched["target"]["event"] = 3
    yield "unmatched_target", parent, child, unmatched, "unmatched_target"
    bad = copy.deepcopy(c); bad["initial_state"][0] = 1
    yield "initial_mutation", parent, artifact(bad), a, "protected_field_changed:initial_state"
    bad = copy.deepcopy(c); bad["guard_weights"][0] = 0
    yield "guard_mutation", parent, artifact(bad), a, "protected_field_changed:guard_weights"
    point = struct.pack("<10f", .75, .25, 0, 0, 0, 0, 0, .5, .5, 0)
    yield "point_mutation", parent, artifact(c, point), a, "protected_point_changed"
    two = copy.deepcopy(p); two["rule_count"] = 2; two["guard_weights"] *= 2
    two["guard_weights"][19] = 0; two["guard_weights"][20] = 1
    two["guard_bias"] *= 2; two["update_weights"] *= 2; two["output_weights"] *= 2
    bad = copy.deepcopy(two); bad["update_weights"][0] = 1; bad["output_weights"][2] = 1; bad["update_weights"][1] = 1
    two_raw = artifact(two)
    yield "unowned_column", two_raw, artifact(bad), contract(two_raw), "unowned_column_changed"
    bad = json.loads(child); bad["identity"] = "0"*64
    yield "bad_identity", parent, canonical(bad), a, "model_identity"
    yield "duplicate_json", parent, b'{"identity":"x",'+child[1:], a, "duplicate_json_key"
    bad = copy.deepcopy(c); bad["update_weights"][0] = True
    yield "boolean_coefficient", parent, artifact(bad), a, "integer_range"
    wrong = copy.deepcopy(a); wrong["parent_model_id"] = "0"*64
    yield "parent_mismatch", parent, child, wrong, "parent_binding"
    low = copy.deepcopy(a); low["max_l1"] = 1
    yield "insufficient_budget", parent, child, low, "l1_budget"


def main():
    output = Path(sys.argv[1]); output.mkdir(parents=True, exist_ok=False)
    source_names = ("finite_oracle.py", "evidence_oracle.py", "oracle_controls.py", "PROTOCOL.json")
    before = {name: digest(Path(__file__).with_name(name).read_bytes()) for name in source_names}
    started, results = time.perf_counter(), []
    for name, parent, candidate, spec, expected in controls():
        try:
            report = audit(parent, candidate, spec)
            results.append(dict(name=name, passed=expected is None, status=report["status"],
                l1=report["actual_l1"], optimality=report["optimality"], expected_rejection=expected))
        except Exception as exc:
            results.append(dict(name=name, passed=isinstance(exc, AuditRejected) and str(exc) == expected,
                rejection=str(exc), expected_rejection=expected, error_type=type(exc).__name__,
                traceback=traceback.format_exc() if not isinstance(exc, AuditRejected) else None))
    after = {name: digest(Path(__file__).with_name(name).read_bytes()) for name in source_names}
    report = dict(schema="hepta.rsi.finite-oracle.controls.v2", status="passed" if all(r["passed"] for r in results) and before == after else "failed",
        cases=results, source_sha256_before=before, source_sha256_after=after,
        elapsed_seconds=time.perf_counter()-started, production_solver_imported=False, candidate_inspected=False,
        application_runs=0, scientific_task_samples=0)
    (output/"RESULT.json").write_bytes(canonical(report)); print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
