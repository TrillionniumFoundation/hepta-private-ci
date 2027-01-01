"""Complete original admission and nominal rows, then each original leaf once."""
from joint_bounded_score_v1 import leaf
from tv104_p256_adapter_v1 import LawScope, Progress as RowProgress, enclose
from tv104_joint_bounded_dag_v1.admission import admit
from tv104_joint_bounded_dag_v1.contract import ScoreLeaf, Chance, TVChance
from joint_bounded_dag_v1.backup import SIGNED_GRADIENT_BOX
from joint_bounded_dag_v1.inherited_arithmetic import BOX


def admit_all(problem, expected_scope, t):
    k, row_ids = admit(problem, expected_scope, t)
    p = t.p
    p.original_plan = dict(p.planned)
    p.row_ids = row_ids
    return k


def prepare_rows(problem, expected_scope, a, p):
    t = a.trace
    for index, node in enumerate(problem.nodes):
        p.fees.append(a.exact(problem.fees[index]))
        if type(node) is Chance:
            p.laws[index] = tuple(a.exact(x) for x in node.probabilities)
        elif type(node) is TVChance:
            scope = LawScope(p.row_ids[index], expected_scope.joint_model_id,
                expected_scope.dag_scope.objective_id, expected_scope.joint_axis_id,
                expected_scope.dag_scope.epoch, node.children)
            state = RowProgress()
            record = dict(index=index, expected_scope=scope, progress=state, result=None)
            p.admissions.append(("tv104", index, record))

            def prepare():
                p.completed["tv_row_attempts"] += 1
                result = enclose(node.law, expected_scope=scope, work=p.work, progress=state)
                record["result"] = result
                p.completed["tv_row_returns"] += 1
                p.nominal_rows[index] = result
                p.laws[index] = result.intervals
                return result

            t.step("tv104_row", prepare, arguments=(index, node.law, scope))


def evaluate_leaves(problem, a, p):
    for index, node in enumerate(problem.nodes):
        if type(node) is not ScoreLeaf:
            continue
        state = leaf.Progress()
        p.leaf_progress[index] = state
        p.completed["leaf_attempts"] += 1
        result = leaf.evaluate(node.source, expected_scope=node.source.scope,
                               work=p.work, progress=state)
        p.leaves[index] = result
        p.completed["leaf_calls"] += 1
        p.nodes[index] = (a.call("intersect", result.value_interval, BOX),
            tuple(a.call("intersect", x, SIGNED_GRADIENT_BOX)
                  for x in result.gradient_intervals))
