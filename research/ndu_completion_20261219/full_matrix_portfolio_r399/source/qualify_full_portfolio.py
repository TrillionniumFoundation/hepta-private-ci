"""Fixed full-matrix/portfolio qualification; SOURCE_ONLY until owner admission.
The three frozen dependencies are unchanged. This file performs no external IO.
"""
from dataclasses import fields, is_dataclass, replace
from fractions import Fraction as F
from math import isqrt

import full_matrix_state as full
import risk_interval as risk
from joint_moment_state import Evaluation


def plain(value):
    if type(value) is F or value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"type": "builtins.float", "repr": repr(value),
                "accepted_numeric_value": False}
    if is_dataclass(value) and not isinstance(value, type):
        return {"type": type(value).__name__,
                "fields": {f.name: plain(getattr(value, f.name)) for f in fields(value)}}
    if type(value) in (tuple, list):
        return [plain(v) for v in value]
    if type(value) is dict:
        return {k: plain(v) for k, v in value.items()}
    return {"type": type(value).__module__ + "." + type(value).__qualname__,
            "repr": repr(value), "unsupported_fixed_input_type": True}


def error_record(error):
    return {"type": type(error).__name__, "message": str(error)}


class Run:
    def __init__(self, report):
        if type(report) is not dict or report:
            raise ValueError("fresh exact report required")
        self.report = report
        report.update(schema="hepta.full-portfolio.fixed133.v1", status="STARTED",
                      entered=0, returned=0, calls_entered=0, calls_returned=0,
                      raised=0, expected_refusals=0, current_case=None,
                      entered_by_kind={k: 0 for k in ("reduce", "evaluate", "risk", "difference")},
                      returned_by_kind={k: 0 for k in ("reduce", "evaluate", "risk", "difference")},
                      calls=[], checks=[], checks_attempted=0, checks_passed=0,
                      references=[], reference_root_started=0, reference_root_returned=0,
                      root_witnesses_checked=0, first_error=None,
                      model_calls=0, provider_calls=0, H_calls=0, h_calls=0,
                      hia_calls=0, old_qualification_replays=0,
                      physical_law_admitted=False, statistical_calibration_admitted=False,
                      actual_generator_admitted=False, global_training_optimum_claimed=False)

    def check(self, label, actual, expected):
        row = {"label": label, "actual": plain(actual), "expected": plain(expected),
               "passed": None}
        self.report["checks"].append(row)
        self.report["checks_attempted"] += 1
        row["passed"] = actual == expected
        if not row["passed"]:
            raise AssertionError(label)
        self.report["checks_passed"] += 1

    def require(self, label, condition, evidence):
        row = {"label": label, "evidence": plain(evidence), "passed": None}
        self.report["checks"].append(row)
        self.report["checks_attempted"] += 1
        row["passed"] = bool(condition)
        if not row["passed"]:
            raise AssertionError(label)
        self.report["checks_passed"] += 1

    def call(self, label, kind, args, expected_error=None):
        row = {"id": label, "kind": kind, "inputs": args,
               "expected_error": expected_error, "entered": False, "returned": False,
               "status": "PREPARED", "journal": {}, "result": None, "exception": None}
        self.report["calls"].append(row)
        self.report["current_case"] = label
        row["inputs"] = plain(args)
        journal = row["journal"]
        target = {"reduce": full.reduce_atoms, "evaluate": full.evaluate,
                  "risk": risk.risk_interval, "difference": full.difference_bound}[kind]
        row.update(entered=True, status="ENTERED")
        self.report["entered"] += 1
        self.report["calls_entered"] += 1
        self.report["entered_by_kind"][kind] += 1
        try:
            result = target(*args, journal)
        except BaseException as error:
            row.update(status="RAISED", exception=error_record(error))
            self.report["raised"] += 1
            try:
                row["journal"] = plain(journal)
            except BaseException as retention_error:
                row["journal_plain_error"] = error_record(retention_error)
                error.add_note("journal conversion secondary: " + str(retention_error))
                raise error
            if expected_error is None or type(error) is not ValueError or str(error) != expected_error:
                raise
            self.check(label + ".exception", row["exception"],
                       {"type": "ValueError", "message": expected_error})
            self.check(label + ".status", journal.get("status"), "REFUSED")
            self.check(label + ".first_error", journal.get("first_error"), row["exception"])
            row["status"] = "EXPECTED_REFUSAL"
            self.report["expected_refusals"] += 1
            return None, journal
        row.update(returned=True, status="RETURNED", result=result)
        self.report["returned"] += 1
        self.report["calls_returned"] += 1
        self.report["returned_by_kind"][kind] += 1
        row["result"] = plain(result)
        row["journal"] = plain(journal)
        if expected_error is not None:
            raise AssertionError(label + ": expected refusal returned")
        expected_type = {"reduce": full.FullMoments, "evaluate": Evaluation,
                         "risk": risk.RiskInterval, "difference": full.DifferenceBound}[kind]
        self.check(label + ".return_type", type(result) is expected_type, True)
        self.check(label + ".status", journal["status"], "COMPLETE")
        self.check(label + ".effects", tuple(journal[k] for k in
                   ("model_calls", "provider_calls", "H_calls", "budget_mutations",
                    "physical_law_admitted", "policy_activation")), (0, 0, 0, 0, False, False))
        return result, journal

    def reference(self, label, mode, inputs):
        row = {"id": label, "mode": mode, "inputs": plain(inputs),
               "status": "STARTED", "current": None, "result": None}
        self.report["references"].append(row)
        self.report["current_case"] = label
        return row


def reduce_checked(run, label, atoms, component, total, fee):
    result, journal = run.call(label, "reduce", (atoms, component, total, fee))
    d = len(component)
    ref = run.reference(label, "direct_ordered_atom_moments", (atoms, component, total, fee))
    ref.update(total_count=sum(a.count for a in atoms), atoms=[], m=[F(0)] * d,
               A=[[F(0) for _ in range(d)] for _ in range(d)], b=[F(0)] * d,
               c0=F(0), d0=F(0))
    for index, atom in enumerate(atoms):
        row = {"index": index, "weight": F(atom.count, ref["total_count"]),
               "exposure": atom.exposure, "fee": atom.fee}
        ref["atoms"].append(row)
        ref["current"] = {"atom": index, "stage": "MEAN"}
        p = row["weight"]
        for i in range(d):
            ref["current"] = {"atom": index, "stage": "MEAN", "i": i}
            ref["m"][i] += p * atom.exposure[i]
            ref["b"][i] += p * atom.exposure[i] * atom.fee
            for j in range(d):
                ref["current"] = {"atom": index, "stage": "ORDERED_A", "i": i, "j": j}
                ref["A"][i][j] += p * atom.exposure[i] * atom.exposure[j]
        ref["current"] = {"atom": index, "stage": "FEE"}
        ref["c0"] += p * atom.fee
        ref["d0"] += p * atom.fee * atom.fee
    expected = (tuple(ref["m"]), tuple(ref["A"][i][j] for i in range(d) for j in range(i, d)),
                tuple(ref["b"]), ref["c0"], ref["d0"])
    ref.update(current=None, result=plain(expected), status="COMPLETE")
    run.check(label + ".direct_moments", (result.m, result.A_upper, result.b, result.c0, result.d0), expected)
    run.check(label + ".support_identity", (result.component_gamma, result.total_gamma, result.fee_max),
              (component, total, fee))
    run.check(label + ".finite_witness", journal["joint_law_witness_checked"], True)
    run.check(label + ".all_atoms", (journal["atom_admission"]["accepted_count"],
              journal["accumulation"]["atoms_completed"]), (len(atoms), len(atoms)))
    return result, journal


def evaluate_checked(run, label, moments, values, atoms, expected=None):
    result, journal = run.call(label, "evaluate", (moments, values))
    ref = run.reference(label, "direct_payoffs_centered_variance", (atoms, values))
    ref.update(total_count=sum(a.count for a in atoms), rows=[], mean=F(0),
               second=F(0), variance=F(0))
    for index, atom in enumerate(atoms):
        row = {"index": index, "weight": F(atom.count, ref["total_count"]),
               "payoff": None, "centered_square": None}
        ref["rows"].append(row)
        ref["current"] = {"index": index, "stage": "PAYOFF"}
        row["payoff"] = sum((x * v for x, v in zip(atom.exposure, values)), F(0)) - atom.fee
        ref["mean"] += row["weight"] * row["payoff"]
        ref["second"] += row["weight"] * row["payoff"] ** 2
    for index, row in enumerate(ref["rows"]):
        ref["current"] = {"index": index, "stage": "CENTERED_SQUARE"}
        row["centered_square"] = (row["payoff"] - ref["mean"]) ** 2
        ref["variance"] += row["weight"] * row["centered_square"]
    triple = (ref["mean"], ref["second"], ref["variance"])
    ref.update(current=None, result=plain(triple), status="COMPLETE")
    run.check(label + ".direct_payoffs", (result.mean, result.second, result.variance), triple)
    if expected is not None:
        run.check(label + ".hand_triple", triple, expected)
    run.check(label + ".conditional_only", (journal["conditional_on_valid_joint_law"],
              journal["joint_law_witness_checked"], journal["variance_clamped"]), (True, False, False))
    return result, journal


def risk_checked(run, label, evaluation, beta, delta, precision=32, expected=None):
    result, journal = run.call(label, "risk", (evaluation, beta, delta, precision))
    ref = run.reference(label, "integer_square_and_endpoint_checks", (evaluation, beta, delta, precision))
    w = journal["root_witness"]
    rad = F(1) + evaluation.variance / delta
    scale = 1 << precision
    ref.update(radicand=rad, scale=scale, scaled=rad.numerator * scale * scale,
               denominator=rad.denominator, floor=int(w["floor"]))
    k, n, d = ref["floor"], ref["scaled"], ref["denominator"]
    ref.update(lower_square=k * k * d, next_square=(k + 1) * (k + 1) * d)
    run.require(label + ".sqrt_witness", ref["lower_square"] <= n < ref["next_square"], ref)
    exact = ref["lower_square"] == n
    upper_k = k if exact else k + 1
    expected_witness = (str(rad.numerator), str(rad.denominator), scale, str(n),
                        str(n // d), str(k), str(ref["lower_square"]),
                        str(upper_k), str(upper_k * upper_k * d), exact)
    actual_witness = tuple(w[key] for key in ("numerator", "denominator", "scale",
                           "scaled_numerator", "isqrt_operand", "floor",
                           "lower_square_product", "upper_numerator",
                           "upper_square_product", "exact_square"))
    run.check(label + ".full_root_fields", actual_witness, expected_witness)
    run.check(label + ".target_identity", (result.mean, result.variance, result.beta, result.delta, result.precision_bits),
              (evaluation.mean, evaluation.variance, beta, delta, precision))
    lower, upper = F(k, scale), F(upper_k, scale)
    lo = evaluation.mean - beta * delta * (upper - 1)
    hi = evaluation.mean - beta * delta * (lower - 1)
    ref.update(sqrt_lower=lower, sqrt_upper=upper, value_lower=lo, value_upper=hi)
    run.check(label + ".endpoints", (result.sqrt_lower, result.sqrt_upper, result.value_lower,
              result.value_upper, result.width_upper_bound), (lower, upper, lo, hi, beta * delta / scale))
    run.require(label + ".width", 0 <= hi - lo <= beta * delta / scale, (lo, hi, beta, delta, scale))
    run.check(label + ".operations", journal["checked_operations"], 13)
    if expected is not None:
        run.check(label + ".hand_exact_risk", (lo, hi), (expected, expected))
    ref.update(result=plain((lo, hi)), status="COMPLETE")
    run.report["root_witnesses_checked"] += 1
    return result, journal


def law3(run, label, atoms, component, total, fee, values, triple, target, beta=F(1), delta=F(1, 12)):
    moments, _ = reduce_checked(run, label + ".reduce", atoms, component, total, fee)
    evaluation, _ = evaluate_checked(run, label + ".evaluate", moments, values, atoms, triple)
    interval, _ = risk_checked(run, label + ".risk", evaluation, beta, delta, expected=target)
    return moments, evaluation, interval


def normal_cases(run):
    A, z, o = full.FullAtom, F(0), F(1)
    run.report["normal_families"] = [f"F{i:02d}" for i in range(1, 11)]
    a1 = (A(1, (F(1, 2), z), F(1, 4)), A(1, (z, o), z))
    law3(run, "F01", a1, (o, o), o, F(1, 4), (-o, F(-1, 2)),
         (F(-5, 8), F(13, 32), F(1, 64)), F(-481, 768), F(1, 4), F(1, 192))
    plus = (A(1, (z, z), z), A(1, (F(1, 2), F(1, 2)), z))
    minus = (A(1, (F(1, 2), z), z), A(1, (z, F(1, 2)), z))
    mp, ep, rp = law3(run, "F02", plus, (o, o), o, z, (-o, -o),
                      (F(-1, 2), F(1, 2), F(1, 4)), F(-7, 12))
    mm, em, rm = law3(run, "F03", minus, (o, o), o, z, (-o, -o),
                      (F(-1, 2), F(1, 4), z), F(-1, 2))
    run.check("F02_F03.same_marginal_moments", (mp.m, (mp.A_upper[0], mp.A_upper[2])),
              (mm.m, (mm.A_upper[0], mm.A_upper[2])))
    run.check("F02_F03.H2u_difference", (rm.value_lower - rp.value_upper) / 2, F(1, 24))
    diff, _ = run.call("F04.difference", "difference", (mp, mm, (-o, z), o))
    run.check("F04.exact_error", (diff.mean_error, diff.centered_second_error,
              diff.variance_error, diff.risk_function_error), (z, F(1, 4), F(1, 4), F(1, 8)))
    run.check("F04.payoff_box", (diff.payoff_lower, diff.payoff_upper), (-o, z))
    run.require("F04.missing_cross_factor_fails", F(1, 16) < rm.value_lower - rp.value_upper,
                (F(1, 16), rm.value_lower - rp.value_upper))
    a5 = (A(1, (o, o), z),)
    m5, _ = reduce_checked(run, "F05.reduce", a5, (o, o), F(2), z)
    e50, _ = evaluate_checked(run, "F05.zero", m5, (z, z), a5, (z, z, z))
    e51, _ = evaluate_checked(run, "F05.quarter", m5, (F(1, 4), F(1, 4)), a5,
                              (F(1, 2), F(1, 4), z))
    run.check("F05.H2u_gain", (e51.mean - e50.mean) / 2, F(1, 4))
    run.require("F05.component_bound_is_insufficient", F(1, 4) > F(1, 8), (F(1, 4), F(1, 8)))
    paid = (A(1, (z,), z), A(1, (o,), o))
    unpaid = (A(1, (z,), z), A(1, (o,), z))
    mpaid, _ = reduce_checked(run, "F06.paid.reduce", paid, (o,), o, o)
    evaluate_checked(run, "F06.paid.evaluate", mpaid, (o,), paid, (z, z, z))
    mwrong, _, rwrong = law3(run, "F06.fee_omitted", unpaid, (o,), o, z, (o,),
                            (F(1, 2), F(1, 2), F(1, 4)), F(5, 12))
    run.check("F06.explicit_fee_counterexample", rwrong.value_lower - z, F(5, 12))
    r_end = []
    for u in (0, 1):
        atoms = (A(1, (F(u),), z),)
        _, _, interval = law3(run, "F07.u" + str(u), atoms, (o,), o, z, (o,),
                               (F(u), F(u), z), F(u))
        r_end.append(interval)
    run.require("F07.law_dependent_nonconcavity",
                rwrong.value_upper < (r_end[0].value_lower + r_end[1].value_lower) / 2,
                (rwrong.value_upper, r_end[0].value_lower, r_end[1].value_lower))
    a8 = (A(1, (z, o), z), A(1, (o, z), z))
    m8, _ = reduce_checked(run, "F08.reduce", a8, (o, o), o, z)
    f8 = []
    for i, v in enumerate(((z, o), (F(1, 2), F(1, 2)), (o, z))):
        triple = (F(1, 2), F(1, 4) if i == 1 else F(1, 2), z if i == 1 else F(1, 4))
        ev, _ = evaluate_checked(run, "F08.eval" + str(i), m8, v, a8, triple)
        ri, _ = risk_checked(run, "F08.risk" + str(i), ev, o, F(1, 12),
                             expected=F(1, 2) if i == 1 else F(5, 12))
        f8.append(ri)
    run.require("F08.fixed_law_concavity", f8[1].value_lower > (f8[0].value_upper + f8[2].value_upper) / 2,
                tuple(x.value_lower for x in f8))
    a9 = (A(1, (o, z), z), A(1, (o, o), z))
    m9, _ = reduce_checked(run, "F09.reduce", a9, (o, o), F(2), z)
    grid = {"N": 32, "rows": [], "current_index": None, "selection": None}
    run.report["N32"] = grid
    for j in range(33):
        row = {"j": j, "w": F(j, 32), "value": None}
        grid["rows"].append(row)
        grid["current_index"] = j
        v = (F(-11, 20) * (1 - row["w"]), -row["w"])
        mu, var = F(-11, 20) + F(j, 640), F(j * j, 4096)
        ev, _ = evaluate_checked(run, "F09.eval" + str(j), m9, v, a9, (mu, mu * mu + var, var))
        ri, _ = risk_checked(run, "F09.risk" + str(j), ev, F(1, 2), F(1, 8))
        row.update(values=v, mean=mu, variance=var, value=plain(ri), lower=ri.value_lower, upper=ri.value_upper)
    grid["current_index"] = None
    lower_choice = max(grid["rows"], key=lambda row: (row["lower"], -row["j"]))
    upper_choice = max(grid["rows"], key=lambda row: (row["upper"], -row["j"]))
    epsilon = F(1, 1 << 16) + F(1, 1 << 36)
    grid["selection"] = {"max_lower_j": lower_choice["j"], "max_upper_j": upper_choice["j"],
                         "selected_lower": lower_choice["lower"], "maximum_upper": upper_choice["upper"],
                         "curvature_grid_bound": F(1, 1 << 16), "epsilon_opt": epsilon,
                         "optimization_gap_upper_bound": F(1, 1 << 16) + upper_choice["upper"] - lower_choice["lower"]}
    run.check("F09.grid_choice", (lower_choice["j"], upper_choice["j"]), (16, 16))
    run.check("F09.epsilon", epsilon, F(1048577, 68719476736))
    run.require("F09.strict_discrete_max", lower_choice["lower"] > max(r["upper"] for r in grid["rows"] if r["j"] != 16),
                grid["selection"])
    run.require("F09.gap_bound", grid["selection"]["optimization_gap_upper_bound"] <= epsilon, grid["selection"])
    opt = run.reference("F09.sqrt17", "one_independent_integer_root", {"radicand": 17, "precision": 64})
    opt.update(scale=1 << 64, scaled_radicand=17 << 128, entered=True, returned=False,
               current={"stage": "ISQRT"})
    run.report["reference_root_started"] += 1
    opt["floor"] = isqrt(opt["scaled_radicand"])
    opt["returned"] = True
    run.report["reference_root_returned"] += 1
    opt["current"] = None
    k, scale = opt["floor"], opt["scale"]
    opt.update(lower_square=k * k, upper_square=(k + 1) ** 2,
               sqrt_lower=F(k, scale), sqrt_upper=F(k + 1, scale))
    run.require("F09.sqrt17_witness", opt["lower_square"] < opt["scaled_radicand"] < opt["upper_square"], opt)
    opt.update(w_lower=2 / opt["sqrt_upper"], w_upper=2 / opt["sqrt_lower"],
               optimum_lower=-(39 + opt["sqrt_upper"]) / 80,
               optimum_upper=-(39 + opt["sqrt_lower"]) / 80)
    run.require("F09.interior_optimum", F(15, 32) < opt["w_lower"] <= opt["w_upper"] < F(1, 2), opt)
    run.require("F09.independent_optimum_gap",
                upper_choice["upper"] <= opt["optimum_lower"] and
                opt["optimum_upper"] - lower_choice["lower"] <= epsilon, opt)
    opt.update(status="COMPLETE", result={"epsilon_opt": epsilon})
    a10 = tuple(A(1, (F(1, 8),) * 8, F(1, 4)) for _ in range(64))
    m10, j10r = reduce_checked(run, "F10.reduce", a10, (o,) * 8, o, F(1, 4))
    e10, j10e = evaluate_checked(run, "F10.evaluate", m10, (-o,) * 8, a10, (F(-5, 4), F(25, 16), z))
    _, j10v = risk_checked(run, "F10.risk", e10, F(1, 2), F(1, 8), expected=F(-5, 4))
    d10, j10d = run.call("F10.difference", "difference", (m10, m10, (-o, z), F(1, 2)))
    run.check("F10.complete_work_counts", tuple(j["checked_operations"] for j in (j10r, j10e, j10v, j10d)),
              (7634, 320, 13, 464))
    run.check("F10.payoff_box", (d10.payoff_lower, d10.payoff_upper), (F(-5, 4), z))
    run.check("F10.zero_difference", (d10.mean_error, d10.centered_second_error,
              d10.variance_error, d10.risk_function_error), (z, z, z, z))
    run.check("normal_call_count", (run.report["entered"], run.report["returned"]), (102, 102))
    return {"plus": mp, "minus": mm, "one": mwrong, "N32": m9}


def refusal_cases(run, context):
    A, z, o = full.FullAtom, F(0), F(1)
    atom = A(1, (z,), z)
    n32, one = context["N32"], context["one"]
    good = Evaluation(z, z, z)
    base_risk = (good, F(1, 2), F(1, 8), 32)
    D = (1 << 255) - 19
    cases = (
        ("N01", "reduce", ((), (o,), o, z), "finite atom count bound"),
        ("N02", "reduce", ((atom,), (), o, z), "component dimension bound"),
        ("N03", "reduce", ((A(-1, (z,), z),), (o,), o, z), "nonnegative integer count bound"),
        ("N04", "reduce", ((A(True, (z,), z),), (o,), o, z), "nonnegative integer count bound"),
        ("N05", "reduce", ((A(0, (z,), z), A(0, (o,), z)), (o,), o, z), "zero total count"),
        ("N06", "reduce", ((A(0, (o, o), z),), (o, o), o, z), "atom outside total exposure support"),
        ("N07", "reduce", ((A(1, (F(2),), z),), (o,), F(4), z), "atom outside component exposure support"),
        ("N08", "reduce", ((A(1, (z,), -o),), (o,), o, z), "atom outside fee support"),
        ("N09", "reduce", ((A(1, (), z),), (o,), o, z), "atom exposure tuple shape"),
        ("N10", "reduce", ((atom,), (1.0,), o, z), "exact Fraction required"),
        ("N11", "reduce", ((atom,) * 65, (o,), o, z), "finite atom count bound"),
        ("N12", "reduce", ((A(500001, (z,), z), A(500000, (z,), z)), (o,), o, z), "total count bound"),
        ("N13", "evaluate", (replace(n32, A_upper=(o, F(1, 2))), (z, z)), "full moment tuple shape"),
        ("N14", "evaluate", (replace(n32, A_upper=(o, z, F(1, 2))), (F(-11, 40), F(-1, 2))),
         "negative variance: supplied full moments lack a valid witness"),
        ("N15", "evaluate", (n32, (z,)), "continuation dimension"),
        ("N16", "evaluate", (n32, (z, F(5))), "continuation outside [-4,4]"),
        ("N17", "evaluate", (n32, (F(-11, 40), 0.5)), "exact Fraction required"),
        ("N18", "evaluate", ({"m": ()}, (z,)), "exact FullMoments required"),
        ("N19", "difference", (one, n32, (-o, z), o), "common exposure coordinates required"),
        ("N20", "difference", (context["plus"], context["minus"], [-o, z], o), "two endpoint value box required"),
        ("N21", "difference", (context["plus"], context["minus"], (-o, z), -o), "value box or beta outside fixed bounds"),
        ("N22", "reduce", ((A(1, (F(1, D),), z), A(1, (z,), z)), (o,), o, z), "fraction bit bound"),
        ("N23", "risk", ({}, *base_risk[1:]), "exact Evaluation required"),
        ("N24", "risk", (good, 0.5, F(1, 8), 32), "exact Fraction required"),
        ("N25", "risk", (good, F(1, 2), z, 32), "beta or delta outside fixed support"),
        ("N26", "risk", (*base_risk[:3], True), "precision bit bound"),
        ("N27", "risk", (*base_risk[:3], 65), "precision bit bound"),
        ("N28", "risk", (Evaluation(z, z, -o), *base_risk[1:]), "negative variance"),
        ("N29", "risk", (Evaluation(o, z, z), *base_risk[1:]), "inconsistent evaluation moments"),
        ("N30", "risk", (Evaluation(F(1 << 128), z, z), *base_risk[1:]), "fraction bit bound"),
        ("N31", "risk", (good, -o, F(1, 8), 32), "beta or delta outside fixed support"),
    )
    run.report["planned_refusals"] = [{"id": label, "kind": kind, "message": message}
                                     for label, kind, _, message in cases]
    run.check("refusal_menu_size", len(cases), 31)
    for label, kind, args, message in cases:
        _, journal = run.call(label, kind, args, message)
        check_refusal_prefix(run, label, journal, D)


def check_refusal_prefix(run, label, j, D):
    z, o = F(0), F(1)
    if label in ("N01", "N11"):
        run.check(label + ".empty_admission", j["atom_admission"]["rows"], [])
    elif label == "N02":
        run.check(label + ".support_prefix", j["support_checks"][0]["stage"], "DIMENSION")
    elif label in ("N03", "N04", "N07", "N08", "N09"):
        stage = {"N03": "COUNT", "N04": "COUNT", "N07": "EXPOSURE_SUPPORT",
                 "N08": "FEE_SUPPORT", "N09": "EXPOSURE_SHAPE"}[label]
        run.check(label + ".first_atom_stage", (j["atom_admission"]["current_atom"]["stage"],
                  j["atom_admission"]["accepted_count"]), (stage, 0))
    elif label == "N05":
        a = j["atom_admission"]
        run.check(label + ".all_zero_witness", (a["accepted_count"], a["total_count"],
                  a["current_atom"], len(a["accepted_witness"])), (2, 0, None, 2))
    elif label == "N06":
        a = j["atom_admission"]
        run.check(label + ".zero_count_support_not_skipped",
                  (a["current_atom"]["count"], a["current_atom"]["exposure_sum"],
                   a["current_atom"]["stage"], a["accepted_count"]), (0, F(2), "TOTAL_EXPOSURE", 0))
    elif label == "N10":
        run.check(label + ".float_support_prefix", (j["support_checks"][0]["current_component"],
                  j["support_checks"][0]["current_value"]), (0, None))
        run.check(label + ".float_record", run.report["calls"][-1]["inputs"][1][0],
                  {"type": "builtins.float", "repr": "1.0", "accepted_numeric_value": False})
    elif label == "N12":
        a = j["atom_admission"]
        run.check(label + ".retained_first_atom", (a["accepted_count"], a["total_count"],
                  len(a["accepted_witness"]), a["current_atom"]["input_index"],
                  a["current_atom"]["proposed_total_count"]), (1, 500001, 1, 1, 1000001))
    elif label == "N13":
        v = j["moment_validation"][0]
        run.check(label + ".moment_shape_prefix", (v["stage"], v["current_field"], len(v["m"]), v["A_upper"]),
                  ("VECTOR_SHAPE", "A_upper", 2, []))
    elif label == "N14":
        run.check(label + ".unclamped_bad_cross_variance",
                  (j["evaluation_prefix"]["variance"], j["variance_clamped"]), (F(-3, 40), False))
    elif label in ("N15", "N16", "N17"):
        v = j["continuation_admission"]
        expected = {"N15": ([], None), "N16": ([z], 1), "N17": ([F(-11, 40)], 1)}[label]
        run.check(label + ".continuation_prefix", (v["values"], v["current_index"]), expected)
        if label == "N17":
            run.check(label + ".fresh_failed_coordinate", v["current_value"], None)
            run.check(label + ".float_record", run.report["calls"][-1]["inputs"][1][1],
                      {"type": "builtins.float", "repr": "0.5", "accepted_numeric_value": False})
    elif label == "N18":
        run.check(label + ".exact_type_prefix", j["moment_validation"][0]["stage"], "TYPE")
    elif label == "N19":
        run.check(label + ".both_validators_complete",
                  tuple((x["dimension"], x["status"]) for x in j["moment_validation"]),
                  ((1, "COMPLETE"), (2, "COMPLETE")))
    elif label == "N20":
        run.check(label + ".box_shape_prefix", j["bound_inputs"], {"current_field": "value_box"})
    elif label == "N21":
        run.check(label + ".negative_beta_prefix",
                  (j["bound_inputs"]["beta"], j["bound_inputs"]["current_field"]), (-o, "beta"))
    elif label == "N22":
        a, acc = j["atom_admission"], j["accumulation"]
        run.check(label + ".late_bit_prefix", (a["accepted_count"], len(a["accepted_witness"]),
                  acc["atoms_completed"], acc["current_atom_index"], acc["m"],
                  acc["A_upper"], acc["current_term"]),
                  (2, 2, 0, 0, [F(1, 2 * D)], [z], {"stage": "SECOND", "index": 0, "i": 0, "j": 0}))
        run.check(label + ".oversize_operand", j["current_operation"], ["mul", str(F(1, 2 * D)), str(F(1, D))])
        run.check(label + ".bit_witness", (j["maximum_fraction_bits"], (2 * D * D).bit_length(),
                  j["checked_operations"]), (511, 511, 6))
    if label in tuple("N" + str(i) for i in range(23, 32)):
        run.check(label + ".no_root_attempt", j["root_witness"], {})
        if label == "N24":
            run.check(label + ".float_record", run.report["calls"][-1]["inputs"][1],
                      {"type": "builtins.float", "repr": "0.5", "accepted_numeric_value": False})
        elif label == "N29":
            run.check(label + ".inconsistent_moments_prefix", j["completed_fraction_stages"],
                      {"mean_square": "1", "recomputed_variance": "-1"})
        elif label == "N30":
            run.check(label + ".early_result_bit_failure",
                      (j["maximum_fraction_bits"], j["current_operation"], j["completed_fraction_stages"],
                       j["checked_operations"]), (257, ["mul", str(1 << 128), str(1 << 128)], {}, 1))


def qualify(report):
    run = Run(report)
    try:
        report["phase"] = "NORMAL_FAMILIES"
        context = normal_cases(run)
        report["phase"] = "EXACT_REFUSALS"
        refusal_cases(run, context)
        report["phase"] = "FINAL_JOIN"
        run.check("public_call_counts", (report["entered"], report["returned"], report["raised"],
                  report["expected_refusals"]), (133, 102, 31, 31))
        run.check("entered_by_kind", report["entered_by_kind"],
                  {"reduce": 24, "evaluate": 52, "risk": 52, "difference": 5})
        run.check("returned_by_kind", report["returned_by_kind"],
                  {"reduce": 11, "evaluate": 46, "risk": 43, "difference": 2})
        run.check("reference_and_root_counts", (len(report["references"]),
                  report["root_witnesses_checked"], report["reference_root_started"],
                  report["reference_root_returned"]), (101, 43, 1, 1))
        run.check("unique_call_identifiers", len({r["id"] for r in report["calls"]}), 133)
        run.require("all_checks_passed", report["checks_attempted"] == report["checks_passed"],
                    (report["checks_attempted"], report["checks_passed"]))
        report.update(status="PASS", phase="COMPLETE", current_case=None)
        return report
    except BaseException as error:
        report.update(status="FAILED", first_error=error_record(error))
        raise
