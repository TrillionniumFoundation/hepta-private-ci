"""Owned finite queries followed by one exhaustive exact upper-envelope LP."""
from joint_bounded_score_v1.inherited_work import Work
from joint_bounded_dag_v1.contract import need
from .contract import Progress, Result, fresh
from .meter import Meter, ledger
from .points import admit, collect, SCALE
from .cuts import prepare
from .simplex import enumerate_bases, finish_lp

THIN_UPPER = 1114112


def evaluate(base, *, expected_scope, epsilon, queries, work, progress):
    if not fresh(progress):
        raise TypeError("FRESH_BUNDLE_PROGRESS_REQUIRED")
    p = progress
    p.entered, p.source, p.expected_scope = True, base, expected_scope
    p.epsilon, p.queries, p.work = epsilon, queries, work
    try:
        need(isinstance(work, Work), "ORIGINAL_SHARED_WORK_REQUIRED")
        work.check()
        p.work_before = ledger(work)
        m = Meter(work, p, "session")
        p.edge_count = admit(base, expected_scope, epsilon, queries, m)
        m.finish()
        for query in queries:
            collect(base, expected_scope, epsilon, query, work, p)
        m = Meter(work, p, "lp_setup")
        prepare(epsilon, p, m)
        m.finish()
        if p.lp_state["total_bases"]:
            enumerate_bases(work, p)
        m = Meter(work, p, "final")
        raw, upper, gap, witness = finish_lp(epsilon, p, m)
        lower = m.fraction(p.lower_units, SCALE)
        numerator = m.op("mul", upper.numerator, SCALE)
        ceil_units = m.perform("ceil_p256",
            lambda: -((-numerator) // upper.denominator), 4,
            arguments=(numerator, upper.denominator))
        need(-9 * SCALE <= ceil_units <= 0, "BUNDLE_CEIL_DOMAIN")
        full = [m.fraction(0, 1)] * len(base.weights)
        for axis, weight in zip(p.points[0].face.indices, witness["weights"]):
            full[axis] = weight
        witness["full_weights"] = tuple(full)
        charged = sum(row["reservation"] for row in p.stages if row["reserved"])
        need(charged <= THIN_UPPER, "BUNDLE_TOTAL_RESERVATION")
        for point in p.points:
            need(m.compare(gap, point.gap.gap_upper) <= 0, "BUNDLE_GAP_DOMINATION")

        def retain():
            p.provisional = Result(base, expected_scope, epsilon, queries,
                tuple(p.points), tuple(p.cuts), p.selected_point, lower,
                p.scalar_upper, raw, upper, gap, ceil_units, witness,
                tuple(p.basis_records), tuple(p.stages), p.work_before,
                ledger(work), charged)
        m.perform("result_fields", retain,
                  64 + len(p.basis_records) + 2 * len(p.stages))
        m.finish()
        p.returned, p.phase = True, "RETURNED"
        return p.provisional
    except BaseException as error:
        p.primary, p.primary_traceback = error, error.__traceback__
        raise
