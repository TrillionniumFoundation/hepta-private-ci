"""Eight new finite reference groups. Importing defines tests but does not run them."""
from dataclasses import replace
from fractions import Fraction as F
import itertools
from rational_arithmetic import ReferenceError, BudgetError, traced
from rational_records import Context, BINDING_NAMES, canonical
from probability_projection import project_parent_probabilities as project
from protected_recovery import (
    make_physical_statistics as make_stat, aggregate_protected_statistics as aggregate,
    recover_owner_coefficients as recover, _solve_statistics)

LOG = []
ORACLE = {"active_subsets": 0, "direct_dot_terms": 0}
SAVED = {}
CURRENT_GROUP = ""


def context(rows=(0,), target=0, protection=1, owners=(("one", (0, 1)),)):
    return Context(tuple((name, str(i + 1) * 64) for i, name in enumerate(BINDING_NAMES)),
                   ("prefix0",), tuple("protection" + str(i) for i in range(protection)),
                   rows, (target,), (F(1),), owners)


def call(function, *args, expected=None, supplied_trace=None, kind="public"):
    trace = {} if supplied_trace is None else supplied_trace
    before = repr(args)
    original_trace = dict(trace)
    entry = {"group": CURRENT_GROUP, "api": function.__name__, "kind": kind,
             "expected_rejection": expected is not None, "trace": trace, "returned": False}
    LOG.append(entry)
    if sum(x["kind"] == "public" for x in LOG) > 64 or sum(x["kind"] == "helper" for x in LOG) > 16:
        raise AssertionError("Qualification call budget")
    try:
        result = function(*args, trace=trace)
    except BaseException as error:
        entry.update(error_type=type(error).__name__, error=str(error)[:160])
        if expected is None or not isinstance(error, expected):
            raise
        if original_trace:
            assert trace == original_trace
        else:
            assert trace["attempted"] == 1 and trace["completed"] == 0 and trace["status"] == "failed"
        return None
    else:
        entry["returned"] = True
        if expected is not None:
            raise AssertionError("Expected rejection did not occur")
        assert trace["attempted"] == trace["completed"] == 1 and trace["status"] == "completed"
        return result
    finally:
        assert repr(args) == before


def direct_multiply(a, b):
    result = []
    for row in a:
        out = []
        for j in range(len(b[0])):
            value = F(0)
            for k in range(len(b)):
                ORACLE["direct_dot_terms"] += 1
                value += row[k] * b[k][j]
            out.append(value)
        result.append(tuple(out))
    return tuple(result)


def direct_transpose(a):
    return tuple(zip(*a))


def active_oracle(p, rows, y, alpha):
    outside = tuple(i for i in range(len(p)) if i not in rows)
    po = sum((p[j] for j in outside), F(0))
    comp = [(j, p[j], alpha) for j in rows if j != y]
    comp.append(("outside", po, alpha * max(p[j] for j in outside) / po))
    answers = set()
    for bits in itertools.product((False, True), repeat=len(comp)):
        ORACLE["active_subsets"] += 1
        if ORACLE["active_subsets"] > 32:
            raise AssertionError("Oracle subset cap")
        t = (p[y] + sum((pc for bit, (_, pc, _) in zip(bits, comp) if bit), F(0))) / (
            1 + sum((1 / ac for bit, (_, _, ac) in zip(bits, comp) if bit), F(0)))
        if any((ac * pc < t if bit else ac * pc > t) for bit, (_, pc, ac) in zip(bits, comp)):
            continue
        qcomp = tuple(min(pc, t / ac) for _, pc, ac in comp)
        full = list(p)
        full[y] = t
        for (cid, _, _), qc in zip(comp[:-1], qcomp[:-1]):
            full[cid] = qc
        for j in outside:
            full[j] = qcomp[-1] * p[j] / po
        assert sum(full) == 1 and all(x > 0 for x in full)
        assert all(full[y] >= alpha * full[j] for j in range(len(p)) if j != y)
        answers.add(tuple(full))
    assert len(answers) == 1
    return answers.pop()


def g1():
    fixtures = [
        ((F(1, 2), F(1, 6), F(1, 6), F(1, 6)), (0,), F(1, 2),
         (F(1, 2), F(1, 6), F(1, 6), F(1, 6)), (F(1),)),
        ((F(1, 10), F(2, 5), F(1, 2)), (0, 1), F(1, 2),
         (F(1, 2), F(1, 4), F(1, 4)), (F(10), F(5, 4))),
        ((F(1, 10), F(1, 10), F(4, 5)), (0, 1), F(3, 5),
         (F(3, 5), F(1, 10), F(3, 10)), (F(16), F(8, 3))),
        ((F(1, 10), F(1, 4), F(13, 20)), (0, 1), F(1, 2),
         (F(1, 2), F(1, 4), F(1, 4)), (F(13), F(13, 5))),
    ]
    answers = []
    for p, rows, t, expected_q, ratios in fixtures:
        answer = call(project, context(rows), 0, p, F(2))
        assert answer.target_probability == t and answer.q_full == expected_q
        assert answer.exp_logit_shift == ratios
        assert answer.q_full == active_oracle(p, rows, 0, F(2))
        assert answer.normalization_multiplier == 1
        assert answer.logit_shift is None and answer.numeric_kl is None
        for cid, ac, mu in zip(answer.competitor_ids, answer.a, answer.mu):
            pc = answer.p_compressed[-1] if cid == "outside" else p[cid]
            qc = answer.q_compressed[-1] if cid == "outside" else answer.q_full[cid]
            assert -pc / qc + 1 + ac * mu == 0 and mu >= 0
            assert mu * (ac * qc - answer.target_probability) == 0
        assert -p[0] / t + 1 - sum(answer.mu) == 0
        answers.append(answer)
    assert answers[0].a[-1] == F(2, 3) and answers[0].active == ()
    assert answers[1].mu == (F(3, 10), F(1, 2))
    assert answers[2].q_full[1] == fixtures[2][0][1]
    assert answers[3].active == ("outside",) and answers[3].ties == (1,)
    SAVED["probability"] = (fixtures, tuple(answers))


def g2():
    fixtures, answers = SAVED["probability"]
    for (p, rows, _, _, _), answer in zip(fixtures, answers):
        outside = tuple(j for j in range(len(p)) if j not in rows)
        po = sum((p[j] for j in outside), F(0))
        scale = po + sum((p[j] * r for j, r in zip(rows, answer.exp_logit_shift)), F(0))
        assert all(p[j] * r / scale == answer.q_full[j] for j, r in zip(rows, answer.exp_logit_shift))
        assert all(p[j] / scale == answer.q_full[j] for j in outside)
    swapped = call(project, context((1, 0)), 0, fixtures[1][0], F(2))
    assert swapped.q_full == answers[1].q_full
    assert dict(zip(swapped.edited_rows, swapped.exp_logit_shift)) == dict(zip(answers[1].edited_rows, answers[1].exp_logit_shift))


def g3():
    c = context()
    for p, alpha, ctx in [
        ((F(0), F(1)), F(2), c),
        ((F(1, 3), F(1, 3)), F(2), c),
        ((0.5, F(1, 2)), F(2), c),
        ((True, F(1, 2)), F(2), c),
        ((F(1, 2), F(1, 2)), F(1), c),
        ((F(1, 2), F(1, 2)), F(2), replace(c, targets=(1,))),
        ((F(1, 2), F(1, 2)), F(2), context((0, 1))),
        ((F(1, 2), F(1, 2)), F(2), replace(c, prefix_weights=(F(0),))),
    ]:
        call(project, ctx, 0, p, alpha, expected=ReferenceError)


def geometry(protection, h, k):
    c = context(protection=protection, owners=(("left", (0,)), ("right", (1,))))
    stats = tuple(call(make_stat, c, owner, (h[i],), (k[i],)) for i, (owner, _) in enumerate(c.owners))
    solution = call(aggregate, c, stats)
    local = tuple(call(recover, c, owner, (h[i],), (k[i],), stats[i], solution)
                  for i, (owner, _) in enumerate(c.owners))
    E = tuple(item.E[0] for item in local)
    assert direct_multiply(direct_transpose(k), E) == tuple((F(0),) for _ in range(protection))
    assert direct_multiply(direct_transpose(h), E) == ((F(1),),)
    assert direct_multiply(direct_transpose(E), E) == solution.G_inverse
    assert direct_multiply(solution.Q, solution.T) == solution.M
    return c, stats, solution, local, E


def g4():
    h, k = ((F(1),), (F(-1),)), ((F(1),), (F(1),))
    c, stats, common, local, E = geometry(1, h, k)
    assert E == ((F(1, 2),), (F(-1, 2),)) and common.G == ((F(2),),)
    delta_t = direct_multiply(E, ((F(2),),))
    assert delta_t == ((F(1),), (F(-1),))
    assert sum(row[0] ** 2 for row in delta_t) == 2
    assert delta_t[0][0] * k[0][0] == 1 and delta_t[1][0] * k[1][0] == -1
    reordered = call(aggregate, c, tuple(reversed(stats)))
    assert reordered == common
    SAVED["geometry"] = (c, stats, common, h, k)


def g5():
    h, k = ((F(1),), (F(0),)), ((F(1), F(2)), (F(1), F(2)))
    _, _, common, _, E = geometry(2, h, k)
    assert common.T == ((F(1, 2),), (F(0),)) and common.G == ((F(1, 2),),)
    assert E == ((F(1),), (F(-1),))
    alternate = ((F(1, 10),), (F(1, 5),))
    assert alternate != common.T
    assert direct_multiply(common.Q, alternate) == common.M
    assert direct_multiply(k, alternate) == direct_multiply(k, common.T)


def matrix_gate(Q, M, A, trace):
    with traced(trace, "internal_matrix_gate") as work:
        return _solve_statistics(Q, M, A, work)


def g6():
    call(matrix_gate, ((F(0), F(1)), (F(1), F(0))), ((F(0),), (F(0),)), ((F(1),),), expected=ReferenceError, kind="helper")
    call(matrix_gate, ((F(1), F(0)), (F(0), F(0))), ((F(0),), (F(1),)), ((F(2),),), expected=ReferenceError, kind="helper")
    call(matrix_gate, ((F(1),),), ((F(1),),), ((F(1),),), expected=ReferenceError, kind="helper")
    answer = call(matrix_gate, ((F(0),),), ((F(0),),), ((F(1),),), kind="helper")
    assert answer[0] == ((F(0),),) and answer[1] == ((F(1),),)


def g7():
    c, stats, common, h, k = SAVED["geometry"]
    call(aggregate, c, (replace(stats[0], axes=("protection,protection", "target,target", "protection,target")), stats[1]), expected=ReferenceError)
    call(aggregate, replace(c, protection_ids=("different",)), stats, expected=ReferenceError)
    call(aggregate, c, stats[:1], expected=ReferenceError)
    call(aggregate, c, (stats[0], stats[0]), expected=ReferenceError)
    call(aggregate, replace(c, owners=(("left", (0,)), ("right", (0,)))), stats, expected=ReferenceError)
    call(recover, c, "left", ((F(2),),), (k[0],), stats[0], common, expected=ReferenceError)


def encoding_gate(trace):
    with traced(trace, "internal_encoding_gate") as work:
        return canonical({"x": "x" * 65536}, work)


def g8():
    c = context()
    big = 2**510
    call(project, c, 0, (F(1, big), F(big - 1, big)), F(big), expected=BudgetError)
    assert LOG[-1]["trace"]["work"]["admitted_work"] > 0
    too_many = replace(c, prefix_ids=tuple("p" + str(i) for i in range(33)),
                       targets=(0,) * 33, prefix_weights=(F(1),) * 33)
    call(project, too_many, 0, (F(1, 2), F(1, 2)), F(2), expected=ReferenceError)
    call(encoding_gate, expected=BudgetError, kind="helper")
    call(project, c, 0, (F(1, 2), F(1, 2)), F(2),
         supplied_trace={"sentinel": True}, expected=ReferenceError)


GROUPS = (g1, g2, g3, g4, g5, g6, g7, g8)


def run_cases():
    global CURRENT_GROUP
    if LOG or SAVED or any(ORACLE.values()):
        raise RuntimeError("ONE_QUALIFICATION_PER_PROCESS")
    outcomes = []
    for function in GROUPS:
        CURRENT_GROUP = function.__name__
        try:
            function()
        except BaseException as error:
            outcomes.append({"group": CURRENT_GROUP, "passed": False, "error_type": type(error).__name__, "error": str(error)[:256]})
        else:
            outcomes.append({"group": CURRENT_GROUP, "passed": True})
    counts = {"public_attempts": sum(x["kind"] == "public" for x in LOG),
              "helper_attempts": sum(x["kind"] == "helper" for x in LOG),
              "returned": sum(x["returned"] for x in LOG),
              "expected_rejections_observed": sum(x["expected_rejection"] and "error_type" in x for x in LOG),
              "traced_entries": sum("status" in x["trace"] for x in LOG)}
    all_passed = all(x["passed"] for x in outcomes)
    expected_counts = {"public_attempts": 33, "helper_attempts": 5, "returned": 17,
                       "expected_rejections_observed": 21, "traced_entries": 37}
    if all_passed and (counts != expected_counts or ORACLE["active_subsets"] != 14):
        all_passed = False
    return {"schema": "sparse-head-rational-reference-controls-v1", "passed": all_passed,
            "groups": outcomes, "counts": counts, "expected_counts_if_all_pass": expected_counts,
            "oracle": dict(ORACLE), "api_log": LOG, "model_forwards": 0, "real_npz_reads": 0,
            "native_weights_constructed": 0, "scope": "synthetic exact rational reference only"}
