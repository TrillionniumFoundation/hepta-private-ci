"""Prove the entire recorded fifth violation false, plus bounded controls.

This is a new finite-rule consumer of old evidence. It neither invokes Z3 nor
builds or runs the subject. A nonzero abstraction is UNPROVED, not a concrete
bitvector counterexample.
"""
from collections import Counter
import time

from smt_ast import ARRAY, BOOL, Dag, Unsupported, expression, parse_query, require
from finite_rewrite import Normalizer
from finite_bdd import BDD, Logic


def parts(d, root):
    require(d.op(root) == "or" and len(d.args(root)) == 3, "whole violation shape")
    abort_difference, guarded_return, memory_difference = d.args(root)
    require(d.op(abort_difference) == d.op(memory_difference) == "distinct", "difference shape")
    ra, ma = d.args(abort_difference)
    rm, mm = d.args(memory_difference)
    require(d.sort(ra) == BOOL and d.sort(rm) == ARRAY, "difference types")
    require(d.op(guarded_return) == "and" and len(d.args(guarded_return)) == 2, "return guard shape")
    no_abort, return_difference = d.args(guarded_return)
    require(d.op(no_abort) == "not" and d.args(no_abort) == (ra,), "original Core abort guard")
    require(d.op(return_difference) == "distinct", "return difference shape")
    rv, mv = d.args(return_difference)
    require(d.sort(rv) == ("bv", 64), "full returned word")
    return {"ra": ra, "ma": ma, "rv": rv, "mv": mv, "rm": rm, "mm": mm}


def rebuild(d, p, machine_value):
    return d.make("or", (
        d.make("distinct", (p["ra"], p["ma"])),
        d.make("and", (d.make("not", (p["ra"],)),
                        d.make("distinct", (p["rv"], machine_value)))),
        d.make("distinct", (p["rm"], p["mm"]))))


def chain(d, value):
    rows = []
    while d.op(value) == "ite":
        require(len(rows) < 32, "terminal chain cap")
        guard, leaf, value = d.args(value)
        rows.append((guard, leaf))
    return rows, value


def raw_outcomes(d, p, initial_memory):
    both = []
    for side in ("r", "m"):
        aborts = p[side + "a"]
        require(d.op(aborts) == "or" and len(d.args(aborts)) == 15, "14 recorded abort guards")
        arguments = d.args(aborts)
        require(d.literal(arguments[-1]) == 0 and d.sort(arguments[-1]) == BOOL, "abort OR false tail")
        abort_set = set(arguments[:-1])
        require(len(abort_set) == 14, "distinct raw abort guards")
        values, default = chain(d, p[side + "v"])
        memories, memory_default = chain(d, p[side + "m"])
        require(len(values) == len(memories) == 17 and d.literal(default) == 0, "17 terminal merge branches")
        require([x[0] for x in values] == [x[0] for x in memories], "value/memory priority orders agree")
        require(memory_default == initial_memory and all(x[1] == initial_memory for x in memories),
                "entire initial caller array preserved in every raw branch and default")
        require(len(set(x[0] for x in values)) == 17, "distinct raw terminal guards")
        require(abort_set <= set(x[0] for x in values), "all aborts included in priority merge")
        require(Counter(d.literal(v) for _, v in values) == {0: 15, 1: 1, 2: 1}, "full return leaf inventory")
        rows = [{"index_in_outer_ITE_order": i, "guard": g, "value": v,
                 "kind": "abort" if g in abort_set else "return", "memory": initial_memory}
                for i, (g, v) in enumerate(values)]
        require(sum(x["kind"] == "return" for x in rows) == 3, "three returned statuses")
        both.append(rows)
    return both


def caller_contract(d, parsed):
    rsp = parsed["declarations"]["initial_rsp"]
    expected = [d.make("bvuge", (rsp, d.const(16384, 64))),
                d.make("bvule", (rsp, d.const((1 << 64) - 16, 64))),
                d.make("=", (d.make("bvand", (rsp, d.const(15, 64))), d.const(8, 64)))]
    require(parsed["assertions"][:3] == expected, "exact original live-SysV-stack assumptions")
    return {"exact_original_three_assertions_retained": True,
            "numeric_argument_domain_assumptions": 0,
            "new_proof_conditions_on_rsp": 0,
            "fifth_violation_checked_without_even_using_the_caller_restriction": True}


def verify_outcomes(d, n, logic, rows):
    reports, canonical = [], []
    for side in rows:
        converted = []
        for rec in side:
            item = dict(rec)
            item["normalized_guard"] = n.norm(rec["guard"])
            item["guard_BDD"] = logic.boolean(item["normalized_guard"])
            item["returned_constant"] = d.literal(rec["value"])
            converted.append(item)
        guards = [x["guard_BDD"] for x in converted]
        coverage = logic.bdd.fold("or", guards)
        require(coverage == 1, "entire terminal inventory must cover all abstract valuations")
        checked = 0
        for i in range(len(guards)):
            for j in range(i):
                require(logic.bdd.apply("and", guards[i], guards[j]) == 0,
                        "terminal guards are not disjoint")
                checked += 1
        reports.append({"terminal_count": len(converted), "coverage_BDD": coverage,
                        "disjoint_pairs_checked": checked, "outcomes": converted})
        canonical.append([(x["guard_BDD"], x["kind"], x["returned_constant"], x["memory"])
                          for x in converted])
    require(Counter(canonical[0]) == Counter(canonical[1]), "complete terminal multiset correspondence")
    available = list(enumerate(canonical[1]))
    matching = []
    for i, value in enumerate(canonical[0]):
        position = next(k for k, (_, v) in enumerate(available) if v == value)
        j, _ = available.pop(position)
        matching.append({"core_outer_ITE_index": i, "machine_outer_ITE_index": j})
    return {"sides": reports, "all_17_terminal_correspondences": matching,
            "cross_product_solver_queries": 0, "prioritized_merge_order_preserved": True}


def alter_chain(d, root, guard_changes=None, invalid_return_to_zero=False):
    rows, default = chain(d, root)
    changed_guards = changed_values = 0
    for i, (g, v) in enumerate(rows):
        if guard_changes and g in guard_changes:
            g = guard_changes[g]
            changed_guards += 1
        if invalid_return_to_zero and d.literal(v) == 2:
            v = d.const(0, 64)
            changed_values += 1
        rows[i] = (g, v)
    value = default
    for g, v in reversed(rows):
        value = d.make("ite", (g, v, value))
    return value, changed_guards, changed_values


def reversed_comparison(d, original_rows):
    def returns(rows):
        return {d.literal(x["value"]): x["guard"] for x in rows if x["kind"] == "return"}
    core, machine = map(returns, original_rows)
    require(set(core) == set(machine) == {0, 1, 2}, "three status branches for control")
    require(d.op(core[1]) == d.op(machine[1]) == d.op(machine[0]) == "and", "comparison guard form")
    source_predicate = d.args(core[1])[-1]
    require(d.op(source_predicate) == "bvule", "original Core final ULE")
    lhs, rhs = d.args(source_predicate)
    require(lhs != rhs and d.sort(lhs) == ("bv", 64), "nonidentical full-width final terms")
    prefix = d.args(machine[1])[:-1]
    require(prefix == d.args(machine[0])[:-1], "machine return prefixes identical")
    machine_predicate = d.args(machine[1])[-1]
    require(d.args(machine[0])[-1] == d.make("not", (machine_predicate,)), "machine comparison complements")
    opposite = d.make("bvule", (rhs, lhs))
    return {machine[1]: d.make("and", (*prefix, opposite)),
            machine[0]: d.make("and", (*prefix, d.make("not", (opposite,))))}


def prove(data, state, event):
    deadline = time.monotonic() + 60
    d = Dag(deadline)
    parsed = parse_query(data, d)
    require(len(parsed["bindings"]) == 78, "original let inventory")
    state["parse_stats"] = parsed["parse_stats"]
    state["caller_contract"] = caller_contract(d, parsed)
    root = parsed["assertions"][-1]
    p = parts(d, root)
    initial = parsed["declarations"]["initial_caller_bytes"]
    rows = raw_outcomes(d, p, initial)
    n = Normalizer(d)
    bdd = BDD(d.check_time)
    logic = Logic(d, bdd)
    checks = state["checks"]
    event({"phase": "typed_original_formula_and_34_terminal_branches_read"})

    # Two meaningful lexical controls distinguish simultaneous and sequential let.
    for expected, constant, name in ((0, "#x0000000000000001", "simultaneous_let_outer_binding"),
                                     (1, "#x0000000000000002", "reject_sequential_let_claim")):
        example = ("let", (("x", "#x0000000000000001"),),
                   ("let", (("x", "#x0000000000000002"), ("y", "x")),
                    ("distinct", "y", constant)))
        value = expression(example, d, {}, [])
        answer = logic.boolean(n.norm(value))
        checks.append({"name": name, "BDD": answer, "expected_BDD": expected})
        require(answer == expected, "simultaneous-let control failed")
    original = logic.boolean(n.norm(root))
    checks.append({"name": "entire_original_fifth_violation", "BDD": original, "expected_BDD": 0})
    event({"phase": "original_fifth_boolean_abstraction", "BDD": original})
    require(original == 0, "original violation remains UNPROVED; nonzero is not a concrete counterexample")
    state["terminal_inventory"] = verify_outcomes(d, n, logic, rows)

    bad_value, changed_guards, changed_values = alter_chain(d, p["mv"], invalid_return_to_zero=True)
    require(changed_guards == 0 and changed_values == 1, "fixed wrong-return mutation")
    wrong_return = logic.boolean(n.norm(rebuild(d, p, bad_value)))
    checks.append({"name": "negative_invalid_status_two_changed_to_zero", "BDD": wrong_return,
                   "expected": "nonzero; no proof", "changed_return_leaves": changed_values})
    require(wrong_return != 0, "wrong-return negative control was accepted")

    changes = reversed_comparison(d, rows)
    bad_value, changed_guards, changed_values = alter_chain(d, p["mv"], guard_changes=changes)
    require(changed_guards == 2 and changed_values == 0, "fixed reverse-order mutation")
    reversed_order = logic.boolean(n.norm(rebuild(d, p, bad_value)))
    checks.append({"name": "negative_machine_final_unsigned_comparison_reversed", "BDD": reversed_order,
                   "expected": "nonzero; no proof", "changed_guard_leaves": changed_guards})
    require(reversed_order != 0, "reversed-comparison negative control was accepted")

    try:
        d.make("bvslt", (parsed["declarations"]["abi_word_0"], d.const(0, 64)))
    except Unsupported as error:
        checks.append({"name": "unsupported_signed_order_rejected", "expected": "rejection",
                       "error": str(error), "rejected": True})
    else:
        raise Unsupported("unsupported operator control was accepted")
    require(len(checks) == 6, "fixed six-check inventory")
    state["statistics"] = {**logic.statistics(), "typed_DAG_nodes": len(d.nodes),
                           "type_checks": d.type_checks, "rewrite_steps": len(n.trace),
                           "rewrite_rule_counts": dict(Counter(x["rule"] for x in n.trace))}
    state["status"] = "RECORDED_FIFTH_VIOLATION_PROVED_FALSE_BY_FINITE_RULES"
    state["complete"] = True
    event({"phase": "six_checks_and_complete_terminal_correspondence_finished"})
    return {"schema": "hepta.ndu.finite-rule-derivation.v1", "typed_DAG": d.nodes,
            "original_assertions": parsed["assertions"], "normalized_node_map": sorted(n.memo.items()),
            "rewrite_steps": n.trace, "ROBDD_nodes": bdd.nodes,
            "Boolean_node_to_BDD": sorted(logic.boolean_cache.items()),
            "original_violation_BDD": original, "all_checks": checks}
