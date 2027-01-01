"""One complete P0 evaluation followed by values-only rectangular TV lower backups."""
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from tv104_joint_bounded_dag_v1 import evaluate as evaluate_fixed
from tv104_joint_bounded_dag_v1.contract import ScoreLeaf, Chance, TVChance
from tv104_p256_adapter_v1 import LawScope
from joint_bounded_dag_v1.contract import Progress as DagProgress, need
from joint_bounded_dag_v1.tracing import Trace, TracedArithmetic
from joint_bounded_dag_v1.backup import _phi
from joint_bounded_dag_v1.inherited_arithmetic import BOX
from .contract import Bound, Progress, RowSet
from .extrema_call import reservation, worst_row


def _fresh(progress):
    if type(progress) is not Progress:
        return False
    defaults = Progress().__dict__
    return progress.__dict__.keys() == defaults.keys() and all(
        type(progress.__dict__[key]) is type(value)
        and progress.__dict__[key] == value for key, value in defaults.items())


def bound(problem, *, expected_scope, work, progress):
    if not _fresh(progress):
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    p = progress
    p.entered, p.source, p.expected_scope, p.work = True, problem, expected_scope, work
    try:
        need(all(callable(getattr(work, name, None))
            for name in ("take", "check", "atomic", "snapshot")), "SHARED_WORK_REQUIRED")
        work.check()
        p.work_before = work.snapshot()
        work.check()
        p.completed.update(fixed_p0_attempts=0, fixed_p0_returns=0,
            extrema_attempts=0, extrema_returns=0, row_enclose_attempts=0,
            row_enclose_returns=0, lower_backups_started=0, lower_backups=0,
            inverse_attempts=0, inverse_calls=0)
        t = Trace(work, p)
        a = TracedArithmetic(t)
        p.phase = "FIXED_P0"
        t.step("rectangular_profile", lambda: need(fixed.DELTA == fixed.ONE
            and fixed.M.lo == fixed.M.hi == 9 * fixed.SCALE
            and fixed.BETA.lo == fixed.BETA.hi
            and 0 <= 9 * fixed.BETA.lo <= fixed.SCALE
            and 0 <= fixed.LAMBDA.hi < fixed.RHO.lo, "FIXED_MONOTONE_PROFILE"), 8)
        p.fixed_progress = DagProgress()

        def fixed_call():
            p.completed["fixed_p0_attempts"] += 1
            result = evaluate_fixed(problem, expected_scope=expected_scope,
                                    work=work, progress=p.fixed_progress)
            p.fixed_result = result
            p.completed["fixed_p0_returns"] += 1
            return result

        fixed_result = t.step("fixed_p0_evaluate", fixed_call)
        original_plan = dict(fixed_result.planned)
        n, edges = original_plan["nodes"], original_plan["edges"]
        p.phase = "LOWER"

        def prepare():
            rows, reserve = [], 0
            for index, node in enumerate(problem.nodes):
                if type(node) is TVChance:
                    law = node.law
                    rows.append(RowSet(index, node.children, "TV", law.scope,
                        law.counts, law.sample_count, law.radius_numerator,
                        law.radius_denominator, None))
                    reserve += reservation(len(node.children))
                elif type(node) is Chance:
                    rows.append(RowSet(index, node.children, "FIXED", None,
                                       None, None, None, None, node.probabilities))
            p.uncertainty_spec = tuple(rows)
            j, r, et = (original_plan[key] for key in ("backups", "tv_rows", "tv_edges"))
            extra = 4096 + 128 * n + 128 * edges + 200064 * j + 94 * r + 24 * et + reserve
            p.planned.update(fixed_p0_calls=1, leaf_calls=original_plan["leaf_calls"],
                fixed_p0_backups=j, lower_backups=j, extrema_calls=r,
                additional_row_enclose_calls=r, additional_probability_enclosures=et,
                total_phi_calls=3 * j, total_moments_calls=4 * j,
                total_inverse_calls=2 * j, extrema_reservation=reserve,
                fixed_reservation_upper=original_plan["reserved_units_upper_bound"],
                additional_reservation_upper=extra,
                reserved_units_upper_bound=original_plan["reserved_units_upper_bound"] + extra)
            p.leaves.update(fixed_result.leaves)
            return {row.node_index: row.row_id for row in expected_scope.rows}

        row_ids = t.step("lower_plan", prepare, 8 * n + 2 * edges)
        for index, node in enumerate(problem.nodes):
            if type(node) is ScoreLeaf:
                value = a.call("intersect", p.leaves[index].value_interval, BOX)
                p.lower_units[index] = t.step("leaf_lower", lambda: value.lo,
                                             arguments=(index, value))
                continue
            units = t.step("lower_children",
                lambda: tuple(p.lower_units[child] for child in node.children),
                len(node.children), arguments=(index, node.children))
            fee = p.fixed_progress.fees[index]
            record = dict(children=node.children, child_lower_units=units, fee=fee,
                          probabilities=None, phi=None, rhs=None, inverse=None, lower_units=None)
            p.node_records[index] = record
            if type(node) is TVChance:
                row_scope = LawScope(row_ids[index], expected_scope.joint_model_id,
                    expected_scope.dag_scope.objective_id, expected_scope.joint_axis_id,
                    expected_scope.dag_scope.epoch, node.children)
                probabilities = worst_row(index, node, units, row_scope, a, p)
            else:
                probabilities = p.fixed_progress.laws[index]
            p.laws[index] = record["probabilities"] = probabilities
            p.completed["lower_backups_started"] += 1
            record["phi"] = _phi(units, probabilities, a, p)
            record["rhs"] = a.call("sub", record["phi"], fee)
            p.completed["inverse_attempts"] += 1
            record["inverse"] = a.inverse(record["rhs"])
            p.completed["inverse_calls"] += 1
            record["lower_units"] = record["inverse"].lo
            p.lower_units[index] = record["lower_units"]
            p.completed["lower_backups"] += 1
            t.step("lower_backup_complete", lambda: record, arguments=(index,))
        p.phase = "FINAL"
        lower, upper = p.lower_units[n - 1], fixed_result.value.hi
        t.step("inner_order", lambda: need(BOX.lo <= lower <= upper <= 0,
                                           "LOWER_FIXED_UPPER_ORDER"))
        gap = t.step("inner_gap", lambda: Fraction(upper - lower, fixed.SCALE))
        nodes = t.step("lower_nodes", lambda: tuple(p.lower_units[i] for i in range(n)), n)

        def finish():
            p.provisional = Bound(problem, expected_scope, p.uncertainty_spec,
                fixed_result, nodes, lower, upper, fixed_result.gradient, gap,
                tuple(sorted(p.extrema_rows.items())), tuple(sorted(p.planned.items())),
                tuple(sorted(p.completed.items())), p.work_before, work.snapshot())
            return p.provisional

        result = t.step("rectangular_return", finish)
        p.returned, p.phase = True, "RETURNED"
        return result
    except BaseException as error:
        p.primary, p.primary_traceback = error, error.__traceback__
        raise
