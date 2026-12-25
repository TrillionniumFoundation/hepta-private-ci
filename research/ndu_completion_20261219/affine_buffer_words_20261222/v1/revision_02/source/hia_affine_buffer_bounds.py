"""Exact nonwrapping offset reduction for recorded byte-access faults; no solver."""
from hashlib import sha256
import time
from .hia_safe_core import require

METHOD = "u64-nonwrapping-byte-offset-under-original-H.v1"
REDUCTION_LIMITS = {
    "word_bits": 64, "assumptions": 20, "byte_records": 8, "fault_slots": 4096,
    "structural_equalities": 32, "simplify_calls": 17, "serialized_roots": 80,
    "serialized_root_bytes": 65536, "serialized_total_bytes": 131072,
    "new_solver_checks": 0,
}


def reduce_memory_bounds(theory, machine, assumptions, original_goal, record):
    z, ctx = theory.z, theory.ctx
    work = {"structural_equalities": 0, "simplify_calls_started": 0,
        "simplify_calls_returned": 0, "simplify_seconds": 0.0,
        "sexpr_calls_started": 0, "sexpr_calls_returned": 0,
        "serialized_bytes": 0, "serialization_seconds": 0.0}
    record.update(method=METHOD, complete=False, limits=dict(REDUCTION_LIMITS),
        work=work, assumptions=[], byte_rows=[], first_error=None,
        new_solver_checks=0, no_new_assumptions=True)
    started = time.monotonic()

    def same(left, right, label):
        theory.check_time()
        work["structural_equalities"] += 1
        require(work["structural_equalities"] <= REDUCTION_LIMITS["structural_equalities"],
                "buffer bounds structural-equality cap")
        require(left.eq(right), "buffer bounds original AST:"+label)

    def simplify(value):
        theory.check_time()
        work["simplify_calls_started"] += 1
        require(work["simplify_calls_started"] <= REDUCTION_LIMITS["simplify_calls"],
                "buffer bounds pure simplify cap")
        before = time.monotonic()
        try:
            result = z.simplify(value)
            work["simplify_calls_returned"] += 1
        finally:
            work["simplify_seconds"] += time.monotonic()-before
        theory.check_time()
        return result

    def pin(value):
        theory.check_time()
        work["sexpr_calls_started"] += 1
        require(work["sexpr_calls_started"] <= REDUCTION_LIMITS["serialized_roots"],
                "buffer bounds sexpr call cap")
        before = time.monotonic()
        try:
            raw = value.sexpr().encode("utf-8")
            work["sexpr_calls_returned"] += 1
            work["serialized_bytes"] += len(raw)
        finally:
            work["serialization_seconds"] += time.monotonic()-before
        require(len(raw) <= REDUCTION_LIMITS["serialized_root_bytes"]
                and work["serialized_bytes"] <= REDUCTION_LIMITS["serialized_total_bytes"],
                "buffer bounds retained formula bytes")
        result = {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                  "sexpr": raw.decode("utf-8")}
        theory.check_time()
        return result

    try:
        theory.check_time()
        faults = list(machine.faults)
        events = list(machine.byte_bounds)
        pointer, length, _permission = machine.loan
        require(z.is_bv(pointer) and pointer.size() == 64
                and z.is_bv(length) and length.size() == 64,
                "buffer bounds exact u64 pointer/length")
        require(len(assumptions) == REDUCTION_LIMITS["assumptions"]
                and len(faults) <= REDUCTION_LIMITS["fault_slots"]
                and len(events) == machine.byte_loads+machine.byte_stores
                and 1 <= len(events) <= REDUCTION_LIMITS["byte_records"],
                "buffer bounds complete recorded byte inventory")
        same(original_goal, z.Or(*faults, z.BoolVal(False, ctx=ctx)), "all original faults")
        nonwrap = z.Or(z.Not(length != 0),
                      z.And(pointer != 0, z.UGE(pointer+length, pointer)))
        same(assumptions[9], nonwrap, "original caller nonwrap H[9]")
        record["nonwrap_assumption_index"] = 9
        record["fault_slots"] = len(faults)
        record["pointer"], record["length"] = pin(pointer), pin(length)
        record["original_goal"] = pin(original_goal)
        for assumption in assumptions:
            record["assumptions"].append(pin(assumption))
        rewritten, seen = list(faults), set()
        for event in events:
            theory.check_time()
            require(type(event) is tuple and len(event) == 5,
                    "buffer bounds recorded event shape")
            slot, path, address, allowed, original_fault = event
            require(type(slot) is int and 0 <= slot < len(faults) and slot not in seen,
                    "buffer bounds unique actual fault slot")
            require(z.is_bool(path) and z.is_bv(address) and address.size() == 64,
                    "buffer bounds original path/address sorts")
            seen.add(slot)
            expected = z.And(length != 0, z.UGE(address, pointer),
                             z.ULT(address, pointer+length))
            same(allowed, expected, "same pointer/length/address allowed")
            same(faults[slot], original_fault, "actual fault-list object")
            same(original_fault, z.And(path, z.Not(allowed)), "original fault construction")
            offset = simplify(address-pointer)
            replacement = z.ULT(offset, length)
            changed = simplify(z.And(path, z.Not(replacement)))
            rewritten[slot] = changed
            row = {"fault_slot": slot}
            record["byte_rows"].append(row)
            for key, value in (("path",path),("address",address),("offset",offset),
                    ("old_allowed",allowed),("old_fault",original_fault),
                    ("new_allowed",replacement),("new_fault",changed)):
                row[key] = pin(value)
        record["unchanged_fault_slots"] = [i for i in range(len(faults)) if i not in seen]
        goal = simplify(z.Or(*rewritten, z.BoolVal(False, ctx=ctx)))
        record["checked_goal"] = pin(goal)
        record["query_join"] = {
            "method": METHOD, "original_goal_sha256": record["original_goal"]["sha256"],
            "checked_goal_sha256": record["checked_goal"]["sha256"],
            "assumption_sha256s": [v["sha256"] for v in record["assumptions"]],
            "byte_records": len(events),
        }
        theory.check_time()
        record["complete"] = True
        return goal
    except BaseException as exc:
        record["first_error"] = {"type": type(exc).__name__, "message": str(exc),
                                 "notes": list(getattr(exc, "__notes__", []))}
        raise
    finally:
        record["elapsed_seconds"] = time.monotonic()-started


def check_reduction_record(record, query_record):
    started = time.monotonic()
    require(type(record) is dict and record.get("method") == METHOD
            and record.get("complete") is True and record.get("first_error") is None
            and record.get("limits") == REDUCTION_LIMITS
            and record.get("new_solver_checks") == 0 and record.get("no_new_assumptions") is True,
            "buffer bounds complete pure reduction")
    rows, assumptions = record["byte_rows"], record["assumptions"]
    require(type(rows) is list and 1 <= len(rows) <= REDUCTION_LIMITS["byte_records"]
            and type(assumptions) is list and len(assumptions) == 20
            and record["nonwrap_assumption_index"] == 9, "buffer bounds same H inventory")
    total = record["fault_slots"]
    require(type(total) is int and 0 <= total <= REDUCTION_LIMITS["fault_slots"],
            "buffer bounds total actual fault slots")
    slots = [r["fault_slot"] for r in rows]
    untouched = record["unchanged_fault_slots"]
    require(type(untouched) is list and len(untouched) <= REDUCTION_LIMITS["fault_slots"]
            and all(type(i) is int for i in slots+untouched) and len(set(slots)) == len(slots)
            and untouched == [i for i in range(total) if i not in set(slots)]
            and all(0 <= i < total for i in slots), "buffer bounds no dropped fault slots")
    roots = [record[k] for k in ("pointer","length","original_goal","checked_goal")]+assumptions
    for row in rows:
        roots.extend(row[k] for k in ("path","address","offset","old_allowed",
                                     "old_fault","new_allowed","new_fault"))
    amount = 0
    for root in roots:
        require(type(root) is dict and set(root) == {"bytes","sha256","sexpr"}
                and type(root["sexpr"]) is str, "buffer bounds retained root shape")
        raw = root["sexpr"].encode("utf-8")
        require(len(raw) == root["bytes"] <= REDUCTION_LIMITS["serialized_root_bytes"]
                and sha256(raw).hexdigest() == root["sha256"], "buffer bounds retained root identity")
        amount += len(raw)
    work = record["work"]
    n = len(rows)
    require(work["structural_equalities"] == 2+3*n
            and work["simplify_calls_started"] == work["simplify_calls_returned"] == 2*n+1
            and work["sexpr_calls_started"] == work["sexpr_calls_returned"] == len(roots) == 24+7*n
            and work["serialized_bytes"] == amount <= REDUCTION_LIMITS["serialized_total_bytes"],
            "buffer bounds exact successful pure-work accounting")
    expected = {"method":METHOD, "original_goal_sha256":record["original_goal"]["sha256"],
        "checked_goal_sha256":record["checked_goal"]["sha256"],
        "assumption_sha256s":[v["sha256"] for v in assumptions], "byte_records":n}
    require(record["query_join"] == expected
            and query_record.get("memory_bounds_reduction") == expected,
            "buffer bounds exact query/assumption/formula join")
    return {"complete":True, "byte_records":n, "unmodified_fault_slots":len(untouched),
            "new_solver_checks":0, "serialized_root_bytes":amount,
            "root_hashes_verified":len(roots), "elapsed_seconds":time.monotonic()-started}
