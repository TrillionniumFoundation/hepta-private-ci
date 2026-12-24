"""Under this invocation's proved coverage, remove only the redundant Array goal."""
import time
from .hia_safe_core import require,_Theory
from .hia_affine_f7_reference import LoopCallerTheory
from .hia_affine_f7_machine import LoopCallerExecutor
from .hia_affine_f7_identity import identity_only,IDENTITY_PROFILE,IDENTITY_LIMITS
from .hia_affine_f7_dag import SERIALIZATION_PROFILE,DAG_LIMITS

REDUCTION_PROFILE = "ndu.f7.coverage-store8.scalar-goal.v1"
REDUCTION_LIMITS = {
    "outcomes_each":512,"identity_passes":2,"assumptions":15,
    "simplify":4096,"Store":8192,"Extract":8192,
    "structural_eq":1026,"neq":3,"Not":3,"And":1,"Or":2,
}
MERGE_SOURCES = {
    "existing/hepta/hia_safe_core.py": "9d7f95fe06ec70ab984b24c750339b288e421ceb6849c4d2547501b213f8c79b",
    "extension/hia_affine_f7_reference.py": "0455512b108984cbf3d49833fc6f62303a405f8eea06936fb46d842ad66e2a70",
    "extension/hia_affine_f7_machine.py": "93978e2d686be9de29b24ac17814806c9908584aab58308ad4cf810e3e137651"
}
ORIGINAL_ASSUMPTIONS_SHA256 = [
    "f849f5ebb43daf2e3427327c1ad8af3c4750ae680ac7933832b20b6862bd976e",
    "e2b4309b26b8d9ec0cc910b6a39a1ea02655f2e71b997e6f583eb25322b4dacd",
    "ba85af5e19599d48cea82a7fc5483bdc76123f325fd07da9ad02160de2cc8f59",
    "837ea6f6772cff6ded76fa4c3bc547dbecc538a4ae5169d5acb2529d181df198",
    "5a4ce02424046cfc2f01a9aa37b5c7ab3d8ce260d911ec80934196a410df68cf",
    "08616731e0ae9dd00803e1dca7ca357b2a6fb79bf9ab4c20ac6259d3ba24ba3b",
    "5d03be051cbcc464aa90cf2f756d431a6cbad55cb2ecf15a1ed2b6fcf3c41afd",
    "486b8e2a1a9a364406bd89f8ff7a584a95ae0c7e19b3cccedc83231de5d4eb15",
    "db7a5a1501d3d70d58baf692939a4b63087a8d5c6728d34c20cd385d3433ebff",
    "64a0b182ba85445bec827e3d1bece7ca562a1ae40b47c1894f4352f8d48cd1a0",
    "db6e2b84d9b66dbe92abfb083e8d297af44a6fed01169ef4e68902034afbda2f",
    "757b3ae886ec3077eb5a73abfbcb33159d47ef7ee799ff28f5952532fe45d3a9",
    "0b85dac1a9ffea8afae98cb5a22306a79a45d1a1672d11b4fe3dc1f401e7d026",
    "317e144b422eeb6acb0e06421010c76584af07f508ebd3b3ccb5d44d89d770ca",
    "c6bb2bf8ad197fdc023e412d65af01a41eef020050a5ba3080a0539116221f3b"
]
ORIGINAL_VIOLATION_SHA256 = "394a7e6e17840dcc09eb09ebbf701108d9a311d1f2c95a8c6b5a12d92385488e"
PREFIX_NAMES = (
    "f6_complete_core_total_jam_word_spec","caller_contract_nonvacuous",
    "machine_memory_access_bounds","sysv_stack_alignment_and_preservation",
    "all_inputs_reach_a_terminal_model_outcome",
)


def scalar_observable_goal(theory,machine,reference,observed,merges,assumptions,
        old_violation,coverage_goal,cutoff,query_prefix,io_state,source_identity,state):
    require(type(state) is dict and not state,"f7 reduction fresh record")
    state.update(profile=REDUCTION_PROFILE,limits=dict(REDUCTION_LIMITS),
        complete=False,phase="inputs",first_error=None,operations={},identity=[],
        rows={"reference":[],"machine":[]},new_smt_assumptions=0,
        additional_solver_checks=0,additional_parser_calls=0,
        guard_bijection_required=False,guard_exclusivity_required=False,
        new_goal_is_original_scalar_ite=True,whole_affine_proved=False)
    z,ctx,checkpoint = theory.z,theory.ctx,theory.check_time
    started = time.monotonic()

    def call(name,operation,*args):
        row = state["operations"].setdefault(name,
            {"attempted":0,"started":0,"returned":0,"elapsed_seconds":0.0})
        row["attempted"] += 1
        require(row["attempted"] <= REDUCTION_LIMITS[name],"f7 reduction "+name+" cap")
        checkpoint()
        row["started"] += 1
        before = time.monotonic()
        try:
            result = operation(*args)
            row["returned"] += 1
        finally:
            row["elapsed_seconds"] += time.monotonic()-before
        checkpoint()
        return result

    def fingerprint(roots):
        require(len(state["identity"]) < REDUCTION_LIMITS["identity_passes"],"f7 reduction identity pass cap")
        row = {"attempted":True,"returned":False}
        state["identity"].append(row)
        before = time.monotonic()
        try:
            result = identity_only(z,theory,roots,row)
            row["returned"] = True
        finally:
            row["elapsed_seconds"] = time.monotonic()-before
        checkpoint()
        return result

    try:
        require(type(theory) is LoopCallerTheory and type(machine) is LoopCallerExecutor
                and machine.t is theory and observed is machine.outcomes
                and theory.merge.__func__ is _Theory.merge,
                "f7 fixed model and original priority merge")
        require(all(source_identity.get(k) == v for k,v in MERGE_SOURCES.items()),
                "f7 reduction fixed merge/model source identity")
        require(type(assumptions) is list and len(assumptions) == REDUCTION_LIMITS["assumptions"],
                "f7 reduction original assumption count")
        require(type(merges) is tuple and len(merges) == 2
                and all(type(m) is tuple and len(m) == 4 for m in merges),
                "f7 original merge four-tuples")
        rc,ra,rv,rm = merges[0]
        mc,ma,mv,mm = merges[1]
        require(all(z.is_bool(x) and x.ctx == ctx for x in
                    (rc,ra,mc,ma,old_violation,coverage_goal,cutoff))
                and all(z.is_bv(x) and x.size() == 64 and x.ctx == ctx for x in (rv,mv)),
                "f7 original merge/goal sorts")
        require(type(query_prefix) is list and len(query_prefix) == 6
                and [r["name"] for r in query_prefix[:5]] == list(PREFIX_NAMES)
                and all(r.get("started") is True and r.get("returned") is True
                        and r.get("result") == r["expected"] for r in query_prefix[:5])
                and [r["result"] for r in query_prefix[:5]] ==
                    ["unsat","sat","unsat","unsat","unsat"],
                "f7 current invocation completed first five checks")
        coverage = query_prefix[4]
        require(coverage["function"] == "f7" and coverage["expected"] == "unsat"
                and coverage["query_file"] == "f7-04-all_inputs_reach_a_terminal_model_outcome.smt2"
                and io_state["attempted_files"] == io_state["completed_files"] == 10
                and io_state["failures"] == [],
                "f7 current coverage row and saved query prefix")
        scalar = call("neq",lambda a,b:a!=b,rv,mv)
        original = call("Or",z.Or,call("neq",lambda a,b:a!=b,ra,ma),
            call("And",z.And,call("Not",z.Not,ra),scalar),
            call("neq",lambda a,b:a!=b,rm,mm))
        cover = call("Or",z.Or,call("Not",z.Not,rc),call("Not",z.Not,mc),cutoff)
        require(call("structural_eq",old_violation.eq,original)
                and call("structural_eq",coverage_goal.eq,cover),
                "f7 original scalar/Array and coverage goal correspondence")
        lists = {"reference":reference,"machine":observed}
        roots = assumptions+[old_violation,coverage_goal,scalar,theory.memory]+list(merges[0])+list(merges[1])
        for side,rows in lists.items():
            require(type(rows) is list and 1 <= len(rows) <= REDUCTION_LIMITS["outcomes_each"],
                    "f7 reduction complete outcome count:"+side)
            for row in rows:
                checkpoint()
                require(type(row) is dict and set(row) == {"kind","path","value","memory"}
                        and row["kind"] == "return","f7 reduction all original outcomes return")
                roots.extend(row[k] for k in ("path","value","memory"))
        state["phase"] = "original_identity"
        raw_ids = fingerprint(roots)
        original_H = [raw_ids[a.get_id()] for a in assumptions]
        require(original_H == ORIGINAL_ASSUMPTIONS_SHA256
                and raw_ids[old_violation.get_id()] == ORIGINAL_VIOLATION_SHA256,
                "f7 reduction exact original H and goal")
        encoding = coverage["serialization"]
        coverage_roots = original_H+[raw_ids[coverage_goal.get_id()]]
        require(encoding["profile"] == SERIALIZATION_PROFILE and encoding["limits"] == DAG_LIMITS
                and encoding["complete"] is True and encoding["parser_calls"] == 1
                and encoding["parser_returned"] is True and encoding["solver_assertions_equal"] is True
                and encoding["original_assertion_sha256"] == coverage_roots
                and encoding["roundtrip_equal_assertions"] == encoding["assertions"] == 16
                and encoding["query_bytes"] == coverage["query_bytes"] <= 1048576
                and encoding["additional_free_constants"] == encoding["extra_solver_checks"]
                == encoding["rewritten_or_simplified_assertions"] == 0,
                "f7 current coverage UNSAT binds these exact H/coverage ASTs")
        state["original_assumptions_sha256"] = original_H
        state["original_goal_sha256"] = raw_ids[old_violation.get_id()]
        state["equivalent_goal_sha256"] = raw_ids[scalar.get_id()]
        state["coverage_goal_sha256"] = raw_ids[coverage_goal.get_id()]
        state["base_memory_sha256"] = raw_ids[theory.memory.get_id()]
        state["merge_sha256"] = {side:[raw_ids[x.get_id()] for x in merge]
                                 for side,merge in zip(lists,merges)}
        state["same_invocation_coverage"] = {
            "index":4,"query_file":coverage["query_file"],"query_bytes":coverage["query_bytes"],
            "query_sha256":coverage["query_sha256"],"result":"unsat",
            "assertion_sha256":coverage_roots,"query_prefix_count":5,
            "same_invocation_row":True,"saved_prefix":dict(io_state)}
        indices = tuple(theory.bv(i) for i in range(8))
        state["literal_constructors"] = {"BV64":8}
        normalized = []
        state["phase"] = "all_row_Store8"
        for side,rows in lists.items():
            for ordinal,row in enumerate(rows):
                checkpoint()
                record = {"ordinal":ordinal,"kind":"return","complete":False,
                    "raw_sha256":{k:raw_ids[row[k].get_id()] for k in ("path","value","memory")}}
                state["rows"][side].append(record)
                value = call("simplify",z.simplify,row["value"])
                require(z.is_bv(value) and value.size() == 64,"f7 reduction u64 row value")
                expected = theory.memory
                for i in range(8):
                    part = call("Extract",z.Extract,8*i+7,8*i,value)
                    expected = call("Store",z.Store,expected,indices[i],part)
                expected = call("simplify",z.simplify,expected)
                actual = call("simplify",z.simplify,row["memory"])
                require(call("structural_eq",actual.eq,expected),
                        "f7 reduction full Array equals common-base Store8")
                normalized.append((record,value,expected,actual))
                record.update(complete=True,Store8_structurally_equal=True)
        require(z.is_false(call("simplify",z.simplify,ra))
                and z.is_false(call("simplify",z.simplify,ma)),
                "f7 reduction all-return abort flags")
        state["phase"] = "memory_identity"
        ids = fingerprint([scalar]+[node for entry in normalized for node in entry[1:]])
        for record,value,expected,actual in normalized:
            record["normalized_sha256"] = {k:ids[x.get_id()] for k,x in
                (("value",value),("expected_memory",expected),("actual_memory",actual))}
        require(ids[scalar.get_id()] == state["equivalent_goal_sha256"],"f7 raw scalar goal retained")
        state["identity_limits"] = dict(IDENTITY_LIMITS)
        checkpoint()
        state.update(complete=True,phase="complete",all_rows_are_return=True,
            equivalence_scope="Under the exact original H and this invocation's proved coverage, old D iff original rv != mv; arbitrary overlapping guards and original priority order.",
            trusted_premises="Original _Theory.merge semantics and semantics-preserving default simplify; same initial Array and little-endian result indices 0..7.")
        return scalar
    except BaseException as exc:
        state["first_error"] = {"type":type(exc).__name__,"message":str(exc),"phase":state["phase"]}
        raise
    finally:
        state["elapsed_seconds"] = time.monotonic()-started
