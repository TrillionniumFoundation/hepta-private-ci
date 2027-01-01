"""Conditional full-exposure moment algebra; no external effects.
Dependency joint_moment_state.py stays byte-identical (SHA256 1287a5be501790bb
2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db).
"""
from dataclasses import dataclass
from fractions import Fraction as F
from joint_moment_state import (
    Work, Evaluation, DifferenceBound, MAX_DIMENSION, MAX_ATOMS, MAX_TOTAL_COUNT,
)


@dataclass(frozen=True)
class FullAtom:
    count: int
    exposure: tuple
    fee: F


@dataclass(frozen=True)
class FullMoments:
    component_gamma: tuple
    total_gamma: F
    fee_max: F
    m: tuple
    A_upper: tuple
    b: tuple
    c0: F
    d0: F


def _scope(work):
    work.journal.update(
        schema="hepta.full-matrix-moment.algebra.v1",
        work_schema="hepta.joint-moment.algebra.v1",
        upper_triangle_order="lexicographic (i,j), i<=j",
        physical_law_admitted=False, statistical_calibration_admitted=False,
        joint_law_witness_checked=False, variance_clamped=False,
        phase="ADMISSION",
    )


def _finish(work, result):
    work.journal["prepared_result"] = result
    work.journal["phase"] = "RETURN_PREPARED"
    return work.finish(result)


def _sum(work, values, state, key):
    state[key] = F(0)
    for index, value in enumerate(values):
        state["summing"] = {"key": key, "index": index}
        state[key] = work.op("add", state[key], value)
    state["summing"] = None
    return state[key]


def _support(work, component_gamma, total_gamma, fee_max):
    row = {"status": "STARTED", "components": [], "current_component": None,
           "total_gamma": None, "fee_max": None, "stage": "DIMENSION"}
    work.journal.setdefault("support_checks", []).append(row)
    if type(component_gamma) is not tuple or not 1 <= len(component_gamma) <= MAX_DIMENSION:
        raise ValueError("component dimension bound")
    row["dimension"] = len(component_gamma)
    for i, value in enumerate(component_gamma):
        row.update(stage="COMPONENT_SUPPORT", current_component=i, current_value=None)
        work.number(value)
        row["current_value"] = value
        if not 0 <= value <= 4:
            raise ValueError("declared component support outside [0,4]")
        row["components"].append(value)
    row["current_component"] = None
    for key, value in (("total_gamma", total_gamma), ("fee_max", fee_max)):
        row.update(stage=key, current_value=None)
        work.number(value)
        row[key] = value
        if not 0 <= value <= 4:
            raise ValueError("declared total or fee support outside [0,4]")
    row.update(status="COMPLETE", stage="COMPLETE")
    return len(component_gamma)


def _validate_moments(work, moments):
    row = {"status": "STARTED", "stage": "TYPE", "m": [], "A_upper": [],
           "b": [], "current_field": None, "current_index": None,
           "c0": None, "d0": None, "bound_check": None}
    work.journal.setdefault("moment_validation", []).append(row)
    if type(moments) is not FullMoments:
        raise ValueError("exact FullMoments required")
    d = _support(work, moments.component_gamma, moments.total_gamma, moments.fee_max)
    row["dimension"] = d
    sizes = (("m", d), ("A_upper", d * (d + 1) // 2), ("b", d))
    for name, length in sizes:
        values = getattr(moments, name)
        row.update(stage="VECTOR_SHAPE", current_field=name, current_index=None, current_value=None)
        if type(values) is not tuple or len(values) != length:
            raise ValueError("full moment tuple shape")
        for i, value in enumerate(values):
            row.update(stage="NUMBER", current_index=i, current_value=None)
            work.number(value)
            row["current_value"] = value
            if value < 0:
                raise ValueError("negative support moment")
            row[name].append(value)
    for name in ("c0", "d0"):
        row.update(stage="NUMBER", current_field=name, current_index=None, current_value=None)
        value = getattr(moments, name)
        work.number(value)
        row[name] = value
        if value < 0:
            raise ValueError("negative support moment")
    row.update(stage="FIRST_MOMENT_SUPPORT", current_field=None, current_index=None, current_value=None)
    m_sum = _sum(work, moments.m, row, "m_sum")
    if m_sum > moments.total_gamma or moments.c0 > moments.fee_max:
        raise ValueError("first moment support bound")
    for i, value in enumerate(moments.m):
        row["current_index"] = i
        if value > moments.component_gamma[i]:
            raise ValueError("component first moment support bound")
    k = 0
    for i in range(d):
        for j in range(i, d):
            step = {"field": "A_upper", "index": k, "i": i, "j": j}
            row.update(stage="SECOND_SUPPORT", bound_check=step)
            step["first_limit"] = work.op("mul", moments.component_gamma[i], moments.m[j])
            if moments.A_upper[k] > step["first_limit"]:
                raise ValueError("exposure second moment support bound")
            if i != j:
                step["second_limit"] = work.op("mul", moments.component_gamma[j], moments.m[i])
                if moments.A_upper[k] > step["second_limit"]:
                    raise ValueError("exposure second moment support bound")
            k += 1
    for i in range(d):
        step = {"field": "b", "index": i}
        row.update(stage="FEE_SUPPORT", bound_check=step)
        step["limit"] = work.op("mul", moments.fee_max, moments.m[i])
        if moments.b[i] > step["limit"]:
            raise ValueError("joint fee moment support bound")
    row.update(stage="FEE_SECOND_SUPPORT", bound_check={"field": "d0"})
    row["bound_check"]["limit"] = work.op("mul", moments.fee_max, moments.c0)
    if moments.d0 > row["bound_check"]["limit"]:
        raise ValueError("fee second moment support bound")
    row.update(stage="TOTAL_EXPOSURE_SECOND", ordered_second_sum=F(0))
    k = 0
    for i in range(d):
        for j in range(i, d):
            row["bound_check"] = {"field": "ordered_A", "index": k, "i": i, "j": j}
            row["ordered_second_sum"] = work.op("add", row["ordered_second_sum"], moments.A_upper[k])
            if i != j:
                row["bound_check"]["copy"] = 2
                row["ordered_second_sum"] = work.op("add", row["ordered_second_sum"], moments.A_upper[k])
            k += 1
    row["total_second_limit"] = work.op("mul", moments.total_gamma, m_sum)
    if row["ordered_second_sum"] > row["total_second_limit"]:
        raise ValueError("total exposure second moment support bound")
    row.update(status="COMPLETE", stage="COMPLETE", bound_check=None,
               current_field=None, current_index=None)
    return d


def reduce_atoms(atoms, component_gamma, total_gamma, fee_max, journal):
    with Work(journal, "full_finite_joint_law_reduction") as work:
        _scope(work)
        admission = {"rows": [], "accepted_witness": [], "current_atom": None,
                     "accepted_count": 0, "total_count": 0}
        journal["atom_admission"] = admission
        d = _support(work, component_gamma, total_gamma, fee_max)
        if type(atoms) is not tuple or not 1 <= len(atoms) <= MAX_ATOMS:
            raise ValueError("finite atom count bound")
        for index, atom in enumerate(atoms):
            row = {"input_index": index, "stage": "TYPE", "exposure": [],
                   "exposure_sum": F(0), "current_component": None}
            admission["rows"].append(row)
            admission["current_atom"] = row
            if type(atom) is not FullAtom:
                raise ValueError("exact FullAtom required")
            row["stage"] = "COUNT"
            if type(atom.count) is not int or not 0 <= atom.count <= MAX_TOTAL_COUNT:
                raise ValueError("nonnegative integer count bound")
            row["count"] = atom.count
            row["stage"] = "EXPOSURE_SHAPE"
            if type(atom.exposure) is not tuple or len(atom.exposure) != d:
                raise ValueError("atom exposure tuple shape")
            for i, value in enumerate(atom.exposure):
                row.update(stage="EXPOSURE_SUPPORT", current_component=i, current_value=None)
                work.number(value)
                row["current_value"] = value
                if not 0 <= value <= component_gamma[i]:
                    raise ValueError("atom outside component exposure support")
                row["exposure"].append(value)
                row["exposure_sum"] = work.op("add", row["exposure_sum"], value)
            row.update(stage="TOTAL_EXPOSURE", current_component=None, current_value=None)
            if row["exposure_sum"] > total_gamma:
                raise ValueError("atom outside total exposure support")
            row.update(stage="FEE_SUPPORT", current_value=None)
            work.number(atom.fee)
            row["fee"] = atom.fee
            if not 0 <= atom.fee <= fee_max:
                raise ValueError("atom outside fee support")
            row["stage"] = "TOTAL_COUNT"
            new_total = admission["total_count"] + atom.count
            row["proposed_total_count"] = new_total
            if new_total > MAX_TOTAL_COUNT:
                raise ValueError("total count bound")
            accepted = {"input_index": index, "count": atom.count,
                        "exposure": tuple(row["exposure"]), "fee": atom.fee}
            admission["accepted_witness"].append(accepted)
            admission["total_count"] = new_total
            admission["accepted_count"] = index + 1
            row["stage"] = "COMPLETE"
        admission["current_atom"] = None
        if admission["total_count"] == 0:
            raise ValueError("zero total count")
        acc = {"m": [F(0) for _ in range(d)],
               "A_upper": [F(0) for _ in range(d * (d + 1) // 2)],
               "b": [F(0) for _ in range(d)], "fee_moments": [F(0), F(0)],
               "atoms_completed": 0, "current_atom_index": None, "current_term": None}
        journal.update(phase="REDUCING", accumulation=acc)
        for index, atom in enumerate(admission["accepted_witness"]):
            acc.update(current_atom_index=index, current_term={"stage": "WEIGHT"}, pX=[], probability=None)
            p = work.op("div", F(atom["count"]), F(admission["total_count"]))
            acc["probability"] = p
            for i, value in enumerate(atom["exposure"]):
                acc["current_term"] = {"stage": "P_X", "i": i}
                acc["pX"].append(work.op("mul", p, value))
            for i in range(d):
                acc["current_term"] = {"stage": "MEAN", "i": i}
                acc["m"][i] = work.op("add", acc["m"][i], acc["pX"][i])
            k = 0
            for i in range(d):
                for j in range(i, d):
                    step = {"stage": "SECOND", "index": k, "i": i, "j": j}
                    acc["current_term"] = step
                    step["product"] = work.op("mul", acc["pX"][i], atom["exposure"][j])
                    acc["A_upper"][k] = work.op("add", acc["A_upper"][k], step["product"])
                    k += 1
            for i in range(d):
                step = {"stage": "FEE_CROSS", "i": i}
                acc["current_term"] = step
                step["product"] = work.op("mul", acc["pX"][i], atom["fee"])
                acc["b"][i] = work.op("add", acc["b"][i], step["product"])
            step = {"stage": "FEE_MOMENTS"}
            acc["current_term"] = step
            step["weighted_fee"] = work.op("mul", p, atom["fee"])
            acc["fee_moments"][0] = work.op("add", acc["fee_moments"][0], step["weighted_fee"])
            step["weighted_square"] = work.op("mul", step["weighted_fee"], atom["fee"])
            acc["fee_moments"][1] = work.op("add", acc["fee_moments"][1], step["weighted_square"])
            acc["atoms_completed"] = index + 1
        acc.update(current_atom_index=None, current_term=None)
        result = FullMoments(component_gamma, total_gamma, fee_max, tuple(acc["m"]),
                             tuple(acc["A_upper"]), tuple(acc["b"]), *acc["fee_moments"])
        journal["phase"] = "FINAL_MOMENT_VALIDATION"
        _validate_moments(work, result)
        journal.update(dimension=d, total_count=admission["total_count"],
                       supplied_atom_count=len(atoms), joint_law_witness_checked=True,
                       witness_scope="supplied finite atom law only")
        return _finish(work, result)


def evaluate(moments, values, journal):
    with Work(journal, "full_fixed_continuation_evaluation") as work:
        _scope(work)
        journal["phase"] = "MOMENT_VALIDATION"
        d = _validate_moments(work, moments)
        checked = {"values": [], "current_index": None}
        journal.update(phase="CONTINUATION_ADMISSION", continuation_admission=checked)
        if type(values) is not tuple or len(values) != d:
            raise ValueError("continuation dimension")
        for i, value in enumerate(values):
            checked.update(current_index=i, current_value=None)
            work.number(value)
            checked["current_value"] = value
            if abs(value) > 4:
                raise ValueError("continuation outside [-4,4]")
            checked["values"].append(value)
        checked.update(current_index=None, current_value=None)
        calc = {"mean": F(0), "quadratic": F(0), "fee_cross": F(0), "current_term": None}
        journal.update(phase="EVALUATING", evaluation_prefix=calc)
        for i in range(d):
            step = {"stage": "MEAN", "i": i}
            calc["current_term"] = step
            step["product"] = work.op("mul", moments.m[i], values[i])
            calc["mean"] = work.op("add", calc["mean"], step["product"])
        calc["current_term"] = {"stage": "MEAN_FEE"}
        calc["mean"] = work.op("sub", calc["mean"], moments.c0)
        k = 0
        for i in range(d):
            for j in range(i, d):
                step = {"stage": "QUADRATIC", "index": k, "i": i, "j": j}
                calc["current_term"] = step
                step["value_product"] = work.op("mul", values[i], values[j])
                step["weighted_product"] = work.op("mul", moments.A_upper[k], step["value_product"])
                if i != j:
                    step["weighted_product"] = work.op("mul", F(2), step["weighted_product"])
                calc["quadratic"] = work.op("add", calc["quadratic"], step["weighted_product"])
                k += 1
        for i in range(d):
            step = {"stage": "FEE_CROSS", "i": i}
            calc["current_term"] = step
            step["product"] = work.op("mul", moments.b[i], values[i])
            calc["fee_cross"] = work.op("add", calc["fee_cross"], step["product"])
        calc["current_term"] = {"stage": "SECOND_AND_VARIANCE"}
        calc["twice_fee_cross"] = work.op("mul", F(2), calc["fee_cross"])
        calc["second_without_fee_square"] = work.op("sub", calc["quadratic"], calc["twice_fee_cross"])
        calc["second"] = work.op("add", calc["second_without_fee_square"], moments.d0)
        calc["mean_square"] = work.op("mul", calc["mean"], calc["mean"])
        calc["variance"] = work.op("sub", calc["second"], calc["mean_square"])
        if calc["variance"] < 0:
            raise ValueError("negative variance: supplied full moments lack a valid witness")
        calc["current_term"] = None
        journal.update(dimension=d, joint_law_witness_checked=False,
                       conditional_on_valid_joint_law=True)
        return _finish(work, Evaluation(calc["mean"], calc["second"], calc["variance"]))


def difference_bound(left, right, value_box, beta, journal):
    """Conditional risk-error bound; both inputs need valid joint-law witnesses."""
    with Work(journal, "full_centered_moment_error_bound") as work:
        _scope(work)
        journal["phase"] = "LEFT_MOMENT_VALIDATION"
        d = _validate_moments(work, left)
        journal["phase"] = "RIGHT_MOMENT_VALIDATION"
        if _validate_moments(work, right) != d:
            raise ValueError("common exposure coordinates required")
        inputs = {"current_field": "value_box"}
        journal.update(phase="BOUND_ADMISSION", bound_inputs=inputs)
        if type(value_box) is not tuple or len(value_box) != 2:
            raise ValueError("two endpoint value box required")
        lo, hi = value_box
        for key, value in (("lo", lo), ("hi", hi), ("beta", beta)):
            inputs["current_field"] = key
            work.number(value)
            inputs[key] = value
        if not -4 <= lo <= hi <= 4 or not 0 <= beta <= 4:
            raise ValueError("value box or beta outside fixed bounds")
        inputs["current_field"] = None
        calc = {"stage": "PAYOFF_BOX"}
        journal.update(phase="BOUNDING", bound_prefix=calc)
        gamma, fee = max(left.total_gamma, right.total_gamma), max(left.fee_max, right.fee_max)
        calc["lower_product"] = work.op("mul", gamma, lo)
        calc["lower"] = work.op("sub", min(F(0), calc["lower_product"]), fee)
        calc["upper_product"] = work.op("mul", gamma, hi)
        calc["upper"] = max(F(0), calc["upper_product"])
        calc["width"] = work.op("sub", calc["upper"], calc["lower"])
        calc["endpoint_sum"] = work.op("add", calc["lower"], calc["upper"])
        calc["center"] = work.op("div", calc["endpoint_sum"], F(2))
        value_bound = max(abs(lo), abs(hi))
        calc["value_bound"] = value_bound
        diffs = {"m": [], "A_upper": [], "b": [], "c0": None, "d0": None, "current": None}
        journal["moment_differences"] = diffs
        calc["stage"] = "MOMENT_DIFFERENCES"
        for name in ("m", "A_upper", "b"):
            for i, (x, y) in enumerate(zip(getattr(left, name), getattr(right, name))):
                diffs["current"] = {"field": name, "index": i}
                diffs[name].append(work.op("sub", x, y))
        for name in ("c0", "d0"):
            diffs["current"] = {"field": name}
            diffs[name] = work.op("sub", getattr(left, name), getattr(right, name))
        diffs["current"] = None
        calc["stage"] = "MEAN_ERROR"
        mean_norm = _sum(work, (abs(x) for x in diffs["m"]), calc, "mean_L1")
        calc["weighted_mean_error"] = work.op("mul", value_bound, mean_norm)
        calc["mean_error"] = work.op("add", calc["weighted_mean_error"], abs(diffs["c0"]))
        calc.update(stage="CENTERED_CROSS", shifted_cross=[], current_coordinate=None)
        for i, (db, dm) in enumerate(zip(diffs["b"], diffs["m"])):
            calc.update(current_coordinate=i, current_center_product=None)
            calc["current_center_product"] = work.op("mul", calc["center"], dm)
            calc["shifted_cross"].append(work.op("add", db, calc["current_center_product"]))
        calc["current_coordinate"] = None
        cross_norm = _sum(work, (abs(x) for x in calc["shifted_cross"]), calc, "shifted_cross_L1")
        calc["stage"] = "CENTERED_CONSTANT"
        calc["twice_center"] = work.op("mul", F(2), calc["center"])
        calc["shifted_fee_mean"] = work.op("mul", calc["twice_center"], diffs["c0"])
        calc["constant_error"] = abs(work.op("add", diffs["d0"], calc["shifted_fee_mean"]))
        calc.update(stage="MATRIX_L1", matrix_L1=F(0), current_term=None)
        k = 0
        for i in range(d):
            for j in range(i, d):
                step = {"index": k, "i": i, "j": j, "absolute_difference": abs(diffs["A_upper"][k])}
                calc["current_term"] = step
                term = step["absolute_difference"]
                if i != j:
                    term = work.op("mul", F(2), term)
                step["ordered_contribution"] = term
                calc["matrix_L1"] = work.op("add", calc["matrix_L1"], term)
                k += 1
        calc.update(stage="FINAL_ERRORS", current_term=None)
        calc["value_bound_square"] = work.op("mul", value_bound, value_bound)
        calc["quadratic_error"] = work.op("mul", calc["value_bound_square"], calc["matrix_L1"])
        calc["twice_value_bound"] = work.op("mul", F(2), value_bound)
        calc["cross_error"] = work.op("mul", calc["twice_value_bound"], cross_norm)
        calc["second_without_constant"] = work.op("add", calc["quadratic_error"], calc["cross_error"])
        calc["second_error"] = work.op("add", calc["second_without_constant"], calc["constant_error"])
        calc["mean_square_error"] = work.op("mul", calc["width"], calc["mean_error"])
        calc["variance_error"] = work.op("add", calc["second_error"], calc["mean_square_error"])
        calc["half_beta"] = work.op("div", beta, F(2))
        calc["risk_penalty_error"] = work.op("mul", calc["half_beta"], calc["variance_error"])
        calc["risk_error"] = work.op("add", calc["mean_error"], calc["risk_penalty_error"])
        calc["stage"] = "COMPLETE"
        journal.update(dimension=d, conditional_on_valid_joint_laws=True,
                       joint_law_witness_checked=False, common_physical_units_required=True,
                       monotone_bellman_transport_claimed=False)
        result = DifferenceBound(calc["lower"], calc["upper"], calc["mean_error"],
                                 calc["second_error"], calc["variance_error"], calc["risk_error"])
        return _finish(work, result)
