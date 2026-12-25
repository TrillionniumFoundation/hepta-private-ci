"""Exact terminal pairing for fixed F7 models, conditional on their split lemma."""
import time
from .hia_safe_core import require
from .hia_affine_f7_reference import LoopCallerTheory
from .hia_affine_f7_machine import LoopCallerExecutor
from .hia_affine_f7_identity import identity_only,IDENTITY_LIMITS

PAIRING_PROFILE = "ndu.f7.fixed-model.terminal-pairing.v1"
PAIRING_LIMITS = {
    "outcomes_each":512,"guard_flatten_visits":262144,"guard_pending":131072,"guard_literals_total":131072,
    "guard_literals_each":8192,"simplify":4096,"Store":8192,"Extract":8192,
    "guard_And":1024,"structural_eq":34816,"value_difference":512,
    "pair_And":512,"final_Or":1,"identity_passes":2,"assumptions":15,"assumption_literals":32,
}
PARTITION_SOURCES = {
    "extension/hia_affine_f7_reference.py":"0455512b108984cbf3d49833fc6f62303a405f8eea06936fb46d842ad66e2a70",
    "extension/hia_affine_f7_machine.py":"93978e2d686be9de29b24ac17814806c9908584aab58308ad4cf810e3e137651",
    "existing/hepta/hia_safe_core_x64.py":"8a6e2248ecf57df25718b59e918cd6c0db1090ec1898a8d902e42efb75e762a7",
    "existing/hepta/hia_safe_core.py":"9d7f95fe06ec70ab984b24c750339b288e421ceb6849c4d2547501b213f8c79b",
    "extension/hia_affine_f7_summary.py":"829835a9eb4a94271c42c1f29e1cd7e4d2414752015dd6f5117bb9a69dcd588c",
    "extension/hia_affine_leaf_machine.py":"c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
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


def paired_observable_goal(theory,machine,reference,observed,assumptions,old_violation,source_identity,state):
    """The fixed caller constructs both original models; no arbitrary-list authority."""
    require(type(state) is dict and not state,"f7 pairing fresh record")
    state.update(profile=PAIRING_PROFILE,limits=dict(PAIRING_LIMITS),complete=False,
        phase="inputs",first_error=None,rows={"reference":[],"machine":[]},pairs=[],
        operations={},identity=[],guard_flatten_visits=0,guard_pending_maximum=0,guard_literals_total=0,
        canonical_guard_pairs=0,identical_value_pairs=0,difference_terms=0,
        explicitly_false_rows=0,assumption_false_rows=0,assumption_facts=[],
        assumptions_used_without_addition=True,additional_solver_checks=0,additional_parser_calls=0,
        source_partition_lemma="fixed reciprocal-fork induction; all terminal pairs disjoint",
        trusted_pure_simplifier="Z3 default simplify only; no tactic or Solver.check",
        new_smt_assumptions=0,whole_affine_proved=False)
    z,ctx = theory.z,theory.ctx
    checkpoint = theory.check_time
    started = time.monotonic()
    false,true,indices = None,None,None
    known,normalized_assumptions,fact_terms = {},[],[]

    def call(name,operation,*args):
        row = state["operations"].setdefault(name,{"attempted":0,"started":0,"returned":0,"elapsed_seconds":0.0})
        row["attempted"] += 1
        require(row["attempted"] <= PAIRING_LIMITS[name],"f7 pairing "+name+" cap")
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
        require(len(state["identity"]) < PAIRING_LIMITS["identity_passes"],
                "f7 pairing identity-pass cap")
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

    def flatten(raw):
        simplified = call("simplify",z.simplify,raw)
        pending,terms = [simplified],{}
        while pending:
            checkpoint()
            state["guard_flatten_visits"] += 1
            require(state["guard_flatten_visits"] <= PAIRING_LIMITS["guard_flatten_visits"],
                    "f7 pairing total guard traversal")
            node = pending.pop()
            require(z.is_bool(node) and node.ctx == ctx,"f7 pairing Bool guard/context")
            if z.is_false(node):
                return simplified,None
            if z.is_true(node):
                continue
            if node.decl().kind() == 261:
                count = node.num_args()
                require(count <= IDENTITY_LIMITS["arity"] and len(pending)+count <= PAIRING_LIMITS["guard_pending"],
                        "f7 pairing pending guard cap")
                pending.extend(node.arg(i) for i in range(count))
                state["guard_pending_maximum"] = max(state["guard_pending_maximum"],len(pending))
            else:
                terms[node.get_id()] = node
                state["guard_literals_total"] += 1
                require(state["guard_literals_total"] <= PAIRING_LIMITS["guard_literals_total"]
                        and len(terms) <= PAIRING_LIMITS["guard_literals_each"],
                        "f7 pairing guard literal cap")
        return simplified,terms

    def signed(node):
        if node.decl().kind() == 265:
            require(node.num_args() == 1,"f7 pairing unary NOT")
            return node.arg(0),False
        return node,True

    def guard(raw,record):
        _simplified,terms = flatten(raw)
        if terms is None:
            return None,false,"literal_false"
        kept = {}
        record["assumption_reductions"] = []
        for key,node in terms.items():
            checkpoint()
            atom,positive = signed(node)
            if atom.get_id() in known:
                polarity,ordinal,original = known[atom.get_id()]
                require(call("structural_eq",atom.eq,original),"f7 pairing exact assumed literal")
                same = positive == polarity
                record["assumption_reductions"].append({"fact_ordinal":ordinal,"same_polarity":same})
                if not same:
                    return None,false,"assumption_false"
            else:
                kept[key] = node
        keys = tuple(sorted(kept))
        canonical = call("guard_And",z.And,*[kept[k] for k in keys]) if keys else true
        return keys,canonical,None

    try:
        require(type(theory) is LoopCallerTheory and type(machine) is LoopCallerExecutor
                and machine.t is theory and observed is machine.outcomes,
                "f7 pairing exact fixed model objects")
        require(all(source_identity.get(k) == v for k,v in PARTITION_SOURCES.items()),
                "f7 pairing fixed split-model source identity")
        require(z.is_bool(old_violation) and old_violation.ctx == ctx,
                "f7 pairing original Bool violation")
        false,true = z.BoolVal(False,ctx=ctx),z.BoolVal(True,ctx=ctx)
        indices = tuple(theory.bv(i) for i in range(8))
        state["literal_constructors"] = {"BoolVal":2,"BV64":8}
        require(type(assumptions) is list and len(assumptions) == PAIRING_LIMITS["assumptions"],
                "f7 pairing exact original assumption count")
        lists = {"reference":reference,"machine":observed}
        roots = assumptions+[old_violation]
        for side,rows in lists.items():
            require(type(rows) is list and 1 <= len(rows) <= PAIRING_LIMITS["outcomes_each"],
                    "f7 pairing complete bounded outcome table:"+side)
            for row in rows:
                checkpoint()
                require(type(row) is dict and set(row) == {"kind","path","value","memory"},
                        "f7 pairing complete original row shape")
                roots.extend(row[k] for k in ("path","value","memory"))
        raw_ids = fingerprint(roots)
        state["original_assumptions_sha256"] = [raw_ids[a.get_id()] for a in assumptions]
        require(state["original_assumptions_sha256"] == ORIGINAL_ASSUMPTIONS_SHA256,
                "f7 pairing exact original assumption ASTs")
        state["original_goal_sha256"] = raw_ids[old_violation.get_id()]
        require(state["original_goal_sha256"] == ORIGINAL_VIOLATION_SHA256,
                "f7 pairing exact retained original obligation AST")
        state["phase"] = "original_assumption_facts"
        for assertion_ordinal,assertion in enumerate(assumptions):
            normalized_assertion,terms = flatten(assertion)
            require(terms is not None,"f7 pairing inconsistent original assumption")
            normalized_assumptions.append(normalized_assertion)
            for node in terms.values():
                atom,positive = signed(node)
                if atom.get_id() in known:
                    require(known[atom.get_id()][0] == positive,"f7 pairing inconsistent assumed literals")
                    continue
                require(len(fact_terms) < PAIRING_LIMITS["assumption_literals"],
                        "f7 pairing assumption literal cap")
                ordinal = len(fact_terms)
                fact_terms.append(node)
                known[atom.get_id()] = positive,ordinal,atom
                state["assumption_facts"].append({"ordinal":ordinal,
                    "from_assertion":assertion_ordinal,"positive":positive})
        indexed,normalized = {},[]
        for side,rows in lists.items():
            state["phase"] = "normalize_"+side
            table = {}
            indexed[side] = table
            for ordinal,row in enumerate(rows):
                checkpoint()
                record = {"ordinal":ordinal,"kind":row["kind"],"status":"started",
                    "raw_sha256":{k:raw_ids[row[k].get_id()] for k in ("path","value","memory")}}
                state["rows"][side].append(record)
                key,path,empty = guard(row["path"],record)
                if key is None:
                    record.update(status=empty,normal_guard_is_false_under_original_assumptions=True)
                    state["explicitly_false_rows" if empty == "literal_false" else "assumption_false_rows"] += 1
                    continue
                require(row["kind"] == "return","f7 pairing nonfalse abort is unsupported")
                require(z.is_bv(row["value"]) and row["value"].size() == 64
                        and row["value"].ctx == ctx,"f7 pairing full u64 result")
                value = call("simplify",z.simplify,row["value"])
                expected = theory.memory
                for byte in range(8):
                    part = call("Extract",z.Extract,8*byte+7,8*byte,value)
                    expected = call("Store",z.Store,expected,indices[byte],part)
                expected = call("simplify",z.simplify,expected)
                actual = call("simplify",z.simplify,row["memory"])
                require(call("structural_eq",actual.eq,expected),
                        "f7 pairing whole observable memory must equal fixed Store8")
                require(key not in table,"f7 pairing duplicate nonfalse canonical guard")
                entry = {"ordinal":ordinal,"path":path,"value":value,"memory":expected,"record":record}
                table[key] = entry
                normalized.append(entry)
                record.update(status="normalized",Store8_structurally_equal=True)
        state["phase"] = "bijection"
        left,right = indexed["reference"],indexed["machine"]
        require(set(left) == set(right),"f7 pairing complete canonical guard bijection")
        terms = []
        for key in sorted(left):
            checkpoint()
            a,b = left[key],right[key]
            require(call("structural_eq",a["path"].eq,b["path"]),
                    "f7 pairing actual guard AST equality")
            same = call("structural_eq",a["value"].eq,b["value"])
            state["canonical_guard_pairs"] += 1
            state["identical_value_pairs"] += int(same)
            state["pairs"].append({"reference_ordinal":a["ordinal"],"machine_ordinal":b["ordinal"],
                "guard_structurally_equal":True,"value_structurally_equal":same})
            if not same:
                difference = call("value_difference",lambda x,y:x!=y,a["value"],b["value"])
                terms.append(call("pair_And",z.And,a["path"],difference))
        goal = call("final_Or",z.Or,*terms,false)
        state["difference_terms"] = len(terms)
        state["phase"] = "normalized_identity"
        normalized_roots = [goal]+normalized_assumptions+fact_terms+[
            entry[k] for entry in normalized for k in ("path","value","memory")]
        final_ids = fingerprint(normalized_roots)
        for entry in normalized:
            entry["record"]["normalized_sha256"] = {
                k:final_ids[entry[k].get_id()] for k in ("path","value","memory")}
        state["normalized_assumptions_sha256"] = [final_ids[a.get_id()] for a in normalized_assumptions]
        for row,node in zip(state["assumption_facts"],fact_terms):
            row["normalized_literal_sha256"] = final_ids[node.get_id()]
        state["equivalent_goal_sha256"] = final_ids[goal.get_id()]
        state["identity_limits"] = dict(IDENTITY_LIMITS)
        checkpoint()
        state.update(complete=True,phase="complete",
            equivalence_scope="Under exactly the original assumptions, all u64/initial memory assignments including no-coverage; fixed-model split lemma and pure simplifier remain premises.")
        return goal
    except BaseException as exc:
        state["first_error"] = {"type":type(exc).__name__,"message":str(exc),"phase":state["phase"]}
        raise
    finally:
        state["elapsed_seconds"] = time.monotonic()-started
