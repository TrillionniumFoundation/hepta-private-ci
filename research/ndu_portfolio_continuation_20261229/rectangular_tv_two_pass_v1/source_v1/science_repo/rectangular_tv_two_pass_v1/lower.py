"""Values-only lower; a separately charged point inverse encloses the full rhs."""
from categorical256_ndu_interval_v1 import interval_fixed as f, elementary as e
from tv104_p256_adapter_v1 import LawScope
from tv104_joint_bounded_dag_v1.contract import ScoreLeaf, Chance, TVChance
from joint_bounded_dag_v1.contract import need
from joint_bounded_dag_v1.backup import _phi
from joint_bounded_dag_v1.inherited_arithmetic import BOX
from rectangular_tv_joint_bounded_v1.contract import RowSet
from rectangular_tv_joint_bounded_v1.extrema_call import reservation, worst_row

POINT_INVERSE_RESERVATION = 100_000


def prepare_schema(problem, t):
    p, original = t.p, t.p.original_plan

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
        p.uncertainty_spec, p.extrema_reservation = tuple(rows), reserve

    t.step("lower_plan", prepare, 8 * original["nodes"] + 2 * original["edges"])


def inverse_envelope(rhs, constant, a, p, record):
    t = a.trace
    t.step("lower_full_rhs_domain", lambda: need(type(rhs) is f.Interval
        and rhs.lo <= rhs.hi <= 0, "FULL_RHS_DOMAIN"))
    record["point_target"] = a.call("point", rhs.lo)
    p.completed["inverse_attempts"] += 1
    p.completed["lower_inverse_attempts"] += 1

    def solve(target):
        p.completed["lower_point_started"] += 1
        raw = e.inverse(target)
        record["point_inverse"] = raw
        p.completed["lower_point_returns"] += 1
        return raw

    raw = t.atomic("lower_inverse_point_reserved", POINT_INVERSE_RESERVATION,
                   solve, record["point_target"])
    record["constant"] = constant
    record["rhs_width"] = a.call("point", rhs.hi - rhs.lo)
    record["upper_enclosure"] = a.call("add", a.call("point", raw.hi),
        a.call("mul", constant, record["rhs_width"]))
    record["inverse"] = a.interval(raw.lo, min(0, record["upper_enclosure"].hi))
    return t.step("lower_inverse_envelope", lambda: record["inverse"])


def evaluate_lower(problem, expected_scope, a, p):
    t = a.trace
    p.inverse_constant = a.call("div", f.ONE,
        a.call("add", f.ONE, a.call("sub", f.RHO, f.LAMBDA)))
    t.step("lower_constant_domain", lambda: need(
        0 < p.inverse_constant.lo <= p.inverse_constant.hi <= f.SCALE,
        "INVERSE_CONSTANT_DOMAIN"), 4)
    for index, node in enumerate(problem.nodes):
        if type(node) is ScoreLeaf:
            value = a.call("intersect", p.leaves[index].value_interval, BOX)
            p.lower_units[index] = t.step("leaf_lower", lambda: value.lo,
                                         arguments=(index, value))
            continue
        units = t.step("lower_children",
            lambda: tuple(p.lower_units[child] for child in node.children),
            len(node.children), arguments=(index, node.children))
        record = dict(children=node.children, child_lower_units=units,
            fee=p.fees[index], probabilities=None, phi=None, rhs=None,
            point_target=None, point_inverse=None, inverse=None, lower_units=None)
        p.lower_records[index] = record
        if type(node) is TVChance:
            scope = LawScope(p.row_ids[index], expected_scope.joint_model_id,
                expected_scope.dag_scope.objective_id, expected_scope.joint_axis_id,
                expected_scope.dag_scope.epoch, node.children)
            probabilities = worst_row(index, node, units, scope, a, p)
        else:
            probabilities = p.laws[index]
        p.laws[index] = record["probabilities"] = probabilities
        p.completed["lower_backups_started"] += 1
        record["phi"] = _phi(units, probabilities, a, p)
        record["rhs"] = a.call("sub", record["phi"], record["fee"])
        value = inverse_envelope(record["rhs"], p.inverse_constant, a, p, record)
        p.completed["inverse_calls"] += 1
        p.completed["lower_inverse_calls"] += 1
        record["lower_units"] = value.lo
        p.lower_units[index] = value.lo
        p.completed["lower_backups"] += 1
        t.step("lower_backup_complete", lambda: record, arguments=(index,))
