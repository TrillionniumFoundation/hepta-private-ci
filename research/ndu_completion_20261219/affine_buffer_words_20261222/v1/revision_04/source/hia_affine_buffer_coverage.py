"""Exact frontier-conservation coverage reduction for the fixed complete models."""
from hashlib import sha256
import time
from .hia_safe_core import require
from .hia_affine_buffer_bounds import METHOD as BOUNDS_METHOD, REDUCTION_LIMITS

COVERAGE_METHOD = "fixed-buffer-frontier-conservation-with-returned-fault-AST.v1"
COVERAGE_LIMITS = {
    "assumptions": 20, "terminal_rows_each": 128, "cutoff_rows_each": 128,
    "fault_slots": 4096, "structural_equalities": 24, "boolean_constructors": 11,
    "serialized_roots": 29, "serialized_root_bytes": 65536,
    "serialized_total_bytes": 262144, "new_simplify_calls": 0, "new_solver_checks": 0,
}
CONSERVATION_SOURCES = {
    "existing/hepta/hia_safe_core.py": "9d7f95fe06ec70ab984b24c750339b288e421ceb6849c4d2547501b213f8c79b",
    "existing/hepta/hia_safe_core_x64.py": "8a6e2248ecf57df25718b59e918cd6c0db1090ec1898a8d902e42efb75e762a7",
    "extension/hia_affine_leaf_machine.py": "c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "extension/hia_affine_buffer_binding.py": "44cedc3e12f08040e6574b73182598bcad09e0d273eea13d9e834298871884bf",
    "extension/hia_affine_buffer_decode.py": "7b59eba3c8375e26b9a5b0f50141761103546c630e01900ea78b1cb6dd45f72a",
    "extension/hia_affine_buffer_reference.py": "b68971fc00c0d7b4d94a099a064e25e3b5a217438de06fb95f073c967f1a3002",
    "extension/hia_affine_buffer_memory.py": "9354543082f34366cccfa140f99b1ffad6d8320ae0bc1d9b0d25148b4df69664",
    "extension/hia_affine_buffer_machine.py": "8974d0b975871c95eafec7558f2ec81bdc023f51b00b281cef69a3f47931673a",
    "extension/hia_affine_buffer_bounds.py": "01d9dca3f17b90723fb13fe075aac6763a627358863d54348561f65589894083"
}
ROOT_NAMES = ("original_goal", "original_fault_goal", "reduced_fault_goal",
              "reference_coverage", "machine_coverage", "core_cutoff",
              "machine_cutoff", "partition_goal", "checked_goal")


def reduce_coverage(theory, machine, reference, observed, reference_merge,
                    machine_merge, assumptions, original_goal, fault_context,
                    source_identity, record):
    z, ctx = theory.z, theory.ctx
    work = {"structural_equalities_started": 0, "structural_equalities_returned": 0,
        "constructors_started": 0, "constructors_returned": 0, "construction_seconds": 0.0,
        "sexpr_calls_started": 0, "sexpr_calls_returned": 0,
        "serialized_bytes": 0, "serialization_seconds": 0.0}
    record.update(method=COVERAGE_METHOD, function=theory.function_name, complete=False, first_error=None,
        limits=dict(COVERAGE_LIMITS), conservation_sources=dict(CONSERVATION_SOURCES),
        work=work, roots={}, assumptions=[], new_solver_checks=0, new_simplify_calls=0,
        no_new_assumptions=True, solver_results_used_as_premises=False)
    started = time.monotonic()

    def same(left, right, label):
        theory.check_time()
        work["structural_equalities_started"] += 1
        require(work["structural_equalities_started"] <= COVERAGE_LIMITS["structural_equalities"],
                "buffer coverage structural-equality cap")
        require(left.eq(right), "buffer coverage same invocation AST:"+label)
        work["structural_equalities_returned"] += 1

    def make(function, *args, **kwargs):
        theory.check_time()
        work["constructors_started"] += 1
        require(work["constructors_started"] <= COVERAGE_LIMITS["boolean_constructors"],
                "buffer coverage finite Boolean constructor cap")
        before = time.monotonic()
        try:
            value = function(*args, **kwargs)
            work["constructors_returned"] += 1
        finally:
            work["construction_seconds"] += time.monotonic()-before
        theory.check_time()
        return value

    def pin(value):
        theory.check_time()
        work["sexpr_calls_started"] += 1
        require(work["sexpr_calls_started"] <= COVERAGE_LIMITS["serialized_roots"],
                "buffer coverage retained-root count")
        before = time.monotonic()
        try:
            raw = value.sexpr().encode("utf-8")
            work["sexpr_calls_returned"] += 1
            work["serialized_bytes"] += len(raw)
        finally:
            work["serialization_seconds"] += time.monotonic()-before
        require(len(raw) <= COVERAGE_LIMITS["serialized_root_bytes"]
                and work["serialized_bytes"] <= COVERAGE_LIMITS["serialized_total_bytes"],
                "buffer coverage retained-root bytes")
        value = {"bytes":len(raw), "sha256":sha256(raw).hexdigest(),
                 "sexpr":raw.decode("utf-8")}
        theory.check_time()
        return value

    try:
        theory.check_time()
        require(theory.function_name == machine.name and machine.name in ("f1","f3")
                and machine.t is theory and observed is machine.outcomes
                and theory.core_counts["complete"] is True
                and getattr(machine,"run_complete",False) is True,
                "buffer coverage original complete model returns")
        require(type(source_identity) is dict and
                all(source_identity.get(k) == v for k,v in CONSERVATION_SOURCES.items()),
                "buffer coverage fixed conservation implementation")
        require(type(reference) is list and type(observed) is list
                and 1 <= len(reference) <= COVERAGE_LIMITS["terminal_rows_each"]
                and 1 <= len(observed) <= COVERAGE_LIMITS["terminal_rows_each"]
                and len(reference) == theory.core_counts["terminal_outcomes"],
                "buffer coverage entire terminal collections")
        for row in reference+observed:
            theory.check_time()
            require(type(row) is dict and row["kind"] in ("abort","return")
                    and z.is_bool(row["path"]), "buffer coverage terminal guard/kind")
        core_cutoffs, machine_cutoffs = list(theory.cutoff_paths), list(machine.cutoff_paths)
        faults = list(machine.faults)
        require(len(core_cutoffs) <= COVERAGE_LIMITS["cutoff_rows_each"]
                and len(machine_cutoffs) <= COVERAGE_LIMITS["cutoff_rows_each"]
                and len(faults) <= COVERAGE_LIMITS["fault_slots"]
                and len(core_cutoffs) == theory.core_counts["cutoff_paths"],
                "buffer coverage complete cutoff/fault collections")
        for value in core_cutoffs+machine_cutoffs+faults:
            theory.check_time()
            require(z.is_bool(value), "buffer coverage Boolean discarded-path guard")
        require(type(fault_context) is tuple and len(fault_context) == 4
                and len(assumptions) == COVERAGE_LIMITS["assumptions"],
                "buffer coverage live returned-fault context")
        prior_h, original_fault, reduced_fault, prior = fault_context
        require(type(prior_h) is tuple and len(prior_h) == 20
                and prior.get("method") == BOUNDS_METHOD and prior.get("complete") is True
                and prior.get("first_error") is None and prior["limits"] == REDUCTION_LIMITS
                and prior["fault_slots"] == len(faults),
                "buffer coverage same complete R2 transformation")
        for current, previous in zip(assumptions,prior_h):
            same(current,previous,"unchanged H")
        false = make(z.BoolVal,False,ctx=ctx)
        same(original_fault,make(z.Or,*faults,false),"all current original faults")
        same(reference_merge[0],make(z.Or,*[r["path"] for r in reference]),
             "original reference merge coverage")
        same(machine_merge[0],make(z.Or,*[r["path"] for r in observed]),
             "original machine merge coverage")
        same(original_goal,make(z.Or,make(z.Not,reference_merge[0]),
                                make(z.Not,machine_merge[0])),"original coverage goal")
        core_cutoff = make(z.Or,*core_cutoffs,false)
        machine_cutoff = make(z.Or,*machine_cutoffs,false)
        partition_goal = make(z.Or,original_fault,core_cutoff,machine_cutoff)
        goal = make(z.Or,reduced_fault,core_cutoff,machine_cutoff)
        values = (original_goal,original_fault,reduced_fault,reference_merge[0],
                  machine_merge[0],core_cutoff,machine_cutoff,partition_goal,goal)
        for name,value in zip(ROOT_NAMES,values):
            record["roots"][name] = pin(value)
        for value in assumptions:
            record["assumptions"].append(pin(value))
        require(record["roots"]["original_fault_goal"] == prior["original_goal"]
                and record["roots"]["reduced_fault_goal"] == prior["checked_goal"]
                and record["assumptions"] == prior["assumptions"],
                "buffer coverage current returned AST and original H match R2 bytes")
        record["list_counts"] = {"reference":len(reference), "machine":len(observed),
            "faults":len(faults), "core_cutoffs":len(core_cutoffs),
            "machine_cutoffs":len(machine_cutoffs)}
        record["models_returned_completely"] = {"core":True, "machine":True}
        record["fault_reduction_join"] = dict(prior["query_join"])
        record["query_join"] = {
            "method":COVERAGE_METHOD,
            "original_goal_sha256":record["roots"]["original_goal"]["sha256"],
            "partition_goal_sha256":record["roots"]["partition_goal"]["sha256"],
            "checked_goal_sha256":record["roots"]["checked_goal"]["sha256"],
            "fault_reduction":dict(prior["query_join"]),
            "assumption_sha256s":[v["sha256"] for v in record["assumptions"]],
        }
        theory.check_time()
        record["complete"] = True
        return goal
    except BaseException as exc:
        record["first_error"] = {"type":type(exc).__name__, "message":str(exc),
                                 "notes":list(getattr(exc,"__notes__",[]))}
        raise
    finally:
        record["elapsed_seconds"] = time.monotonic()-started


def check_coverage_record(record, bounds_record, query_record, body, source_identity):
    started = time.monotonic()
    require(type(record) is dict and record.get("method") == COVERAGE_METHOD
            and record.get("function") == body["function"] and body["function"] in ("f1","f3")
            and record.get("complete") is True
            and record.get("first_error") is None and record["limits"] == COVERAGE_LIMITS
            and record["conservation_sources"] == CONSERVATION_SOURCES
            and all(source_identity.get(k) == v for k,v in CONSERVATION_SOURCES.items())
            and record.get("new_solver_checks") == record.get("new_simplify_calls") == 0
            and record.get("no_new_assumptions") is True
            and record.get("solver_results_used_as_premises") is False,
            "buffer coverage complete fixed pure reduction")
    roots, assumptions = record["roots"], record["assumptions"]
    require(type(roots) is dict and set(roots) == set(ROOT_NAMES)
            and type(assumptions) is list and len(assumptions) == 20,
            "buffer coverage exact retained-root inventory")
    amount = 0
    all_roots = [roots[name] for name in ROOT_NAMES]+assumptions
    for root in all_roots:
        require(type(root) is dict and set(root) == {"bytes","sha256","sexpr"}
                and type(root["sexpr"]) is str and type(root["bytes"]) is int,
                "buffer coverage retained-root shape")
        raw = root["sexpr"].encode("utf-8")
        require(len(raw) == root["bytes"] <= COVERAGE_LIMITS["serialized_root_bytes"]
                and sha256(raw).hexdigest() == root["sha256"],
                "buffer coverage retained-root identity")
        amount += len(raw)
    work = record["work"]
    require(work["structural_equalities_started"] == work["structural_equalities_returned"] == 24
            and work["constructors_started"] == work["constructors_returned"] == 11
            and work["sexpr_calls_started"] == work["sexpr_calls_returned"] == len(all_roots) == 29
            and work["serialized_bytes"] == amount <= COVERAGE_LIMITS["serialized_total_bytes"],
            "buffer coverage exact successful pure-work counts")
    require(roots["original_fault_goal"] == bounds_record["original_goal"]
            and roots["reduced_fault_goal"] == bounds_record["checked_goal"]
            and assumptions == bounds_record["assumptions"]
            and record["fault_reduction_join"] == bounds_record["query_join"],
            "buffer coverage same current R2 fault transformation")
    c, m = body["core"], body["machine"]
    wanted_counts = {"reference":c["terminal_outcomes"], "machine":m["terminal_outcomes"],
        "faults":m["memory_access_checks"], "core_cutoffs":c["cutoff_paths"],
        "machine_cutoffs":m["cutoff_paths"]}
    require(record["list_counts"] == wanted_counts
            and all(type(v) is int and v >= 0 for v in wanted_counts.values())
            and 1 <= wanted_counts["reference"] <= COVERAGE_LIMITS["terminal_rows_each"]
            and 1 <= wanted_counts["machine"] <= COVERAGE_LIMITS["terminal_rows_each"]
            and wanted_counts["faults"] <= COVERAGE_LIMITS["fault_slots"]
            and wanted_counts["core_cutoffs"] <= COVERAGE_LIMITS["cutoff_rows_each"]
            and wanted_counts["machine_cutoffs"] <= COVERAGE_LIMITS["cutoff_rows_each"]
            and record["models_returned_completely"] == {"core":True,"machine":True}
            and c["complete"] is m["complete"] is True,
            "buffer coverage complete live-model inventories")
    expected = {"method":COVERAGE_METHOD,
        "original_goal_sha256":roots["original_goal"]["sha256"],
        "partition_goal_sha256":roots["partition_goal"]["sha256"],
        "checked_goal_sha256":roots["checked_goal"]["sha256"],
        "fault_reduction":bounds_record["query_join"],
        "assumption_sha256s":[v["sha256"] for v in assumptions]}
    require(record["query_join"] == expected
            and query_record.get("coverage_reduction") == expected,
            "buffer coverage exact original-H and checked-query join")
    return {"complete":True, "root_hashes_verified":len(all_roots),
            "serialized_root_bytes":amount, "new_solver_checks":0,
            "new_simplify_calls":0, "solver_results_used_as_premises":False,
            "elapsed_seconds":time.monotonic()-started}
