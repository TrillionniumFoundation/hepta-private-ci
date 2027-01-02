"""Borrow the exact TV24 kernel, preserving its raw result and integer scaling."""
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from tv_robust_joint_law_v1.exact_law import extremal_joint_laws
from tv104_p256_adapter_v1 import CommonDenominatorLaw, Progress as RowProgress, enclose
from joint_bounded_dag_v1.contract import need


def reservation(size):
    return 4096 + 256 * size + 32 * size * (size - 1).bit_length()


def worst_row(index, node, units, expected_scope, arithmetic, progress):
    t, p, law = arithmetic.trace, progress, node.law
    record = dict(source=law, child_lower_units=units, expected_scope=expected_scope,
        values=[], kernel_work={}, kernel_result=None, reservation=reservation(len(units)),
        scale=None, scaled_numerators=[], prepared_law=None,
        row_progress=RowProgress(), row_result=None)
    p.extrema_rows[index] = record
    for position, value in enumerate(units):
        item = t.step("tv_lower_fraction", lambda: Fraction(value, fixed.SCALE),
                      arguments=(index, position, value))
        record["values"].append(item)
    radius = t.step("tv_radius", lambda: Fraction(law.radius_numerator,
                                                 law.radius_denominator))
    beta = t.step("tv_beta", lambda: Fraction(fixed.BETA.lo, fixed.SCALE))
    box = t.step("tv_box", lambda: Fraction(9))
    values = tuple(record["values"])

    def invoke(unused):
        p.completed["extrema_attempts"] += 1
        result = extremal_joint_laws(law.counts, values, radius=radius,
            box=box, beta=beta, work=record["kernel_work"], checkpoint=t.work.check)
        record["kernel_result"] = result
        p.completed["extrema_returns"] += 1
        return result

    raw = t.atomic("tv_extrema_reserved", record["reservation"], invoke, index)
    t.step("tv_result_source", lambda: need(raw["counts"] == law.counts
        and raw["sample_count"] == law.sample_count and raw["values"] == values
        and raw["radius"] == radius, "EXTREMA_SOURCE"), 2 * len(units) + 4)
    reduced_denominator = raw["denominator"]
    t.step("tv_scale_admission", lambda: need(type(reduced_denominator) is int
        and reduced_denominator > 0 and law.denominator % reduced_denominator == 0,
        "EXACT_DENOMINATOR_RESCALING"))
    scale = t.step("tv_scale", lambda: law.denominator // reduced_denominator)
    record["scale"] = scale
    t.step("tv_scale_identity", lambda: need(scale > 0
        and reduced_denominator * scale == law.denominator,
        "EXACT_DENOMINATOR_RESCALING"))
    t.step("tv_mass_axis", lambda: need(type(raw["worst_numerators"]) is tuple
        and len(raw["worst_numerators"]) == len(units), "EXTREMA_COMPLETE_AXIS"))
    for position, numerator in enumerate(raw["worst_numerators"]):
        t.step("tv_mass_admission", lambda: need(type(numerator) is int
            and 0 <= numerator <= reduced_denominator, "EXTREMA_NUMERATOR"),
            arguments=(index, position, numerator))
        scaled = t.step("tv_mass_scale", lambda: numerator * scale,
                        arguments=(index, position, numerator, scale))
        record["scaled_numerators"].append(scaled)
    prepared = t.step("tv_nominal_law", lambda: CommonDenominatorLaw(
        law.scope, law.counts, law.sample_count, law.radius_numerator,
        law.radius_denominator, law.denominator, tuple(record["scaled_numerators"])))
    record["prepared_law"] = prepared

    def convert():
        p.completed["row_enclose_attempts"] += 1
        result = enclose(prepared, expected_scope=expected_scope,
                         work=t.work, progress=record["row_progress"])
        record["row_result"] = result
        p.completed["row_enclose_returns"] += 1
        return result

    result = t.step("tv_lower_enclose", convert, arguments=(index, prepared))
    return result.intervals
