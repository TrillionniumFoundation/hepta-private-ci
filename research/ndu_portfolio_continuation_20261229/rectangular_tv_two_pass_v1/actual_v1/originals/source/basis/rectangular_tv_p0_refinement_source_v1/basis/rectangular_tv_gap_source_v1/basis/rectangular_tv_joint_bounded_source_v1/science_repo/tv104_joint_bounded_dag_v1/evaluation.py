"""One fixed complete P0; every TV row finishes before any public leaf or NDU call."""
from joint_bounded_score_v1 import leaf
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from tv104_p256_adapter_v1 import LawScope, Progress as RowProgress, enclose
from joint_bounded_dag_v1.tracing import Trace, TracedArithmetic
from joint_bounded_dag_v1.backup import backup, SIGNED_GRADIENT_BOX
from joint_bounded_dag_v1.inherited_arithmetic import BOX
from joint_bounded_dag_v1.contract import need
from .contract import Progress, Evaluation, ScoreLeaf, Chance, TVChance
from .admission import admit


def evaluate(problem, *, expected_scope, work, progress):
    if type(progress) is not Progress:
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    defaults = Progress().__dict__
    if progress.__dict__.keys() != defaults.keys() or not all(
            type(progress.__dict__[key]) is type(value)
            and progress.__dict__[key] == value for key, value in defaults.items()):
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    p = progress
    p.entered, p.source, p.expected_scope, p.work = True, problem, expected_scope, work
    try:
        need(all(callable(getattr(work, name, None))
                 for name in ("take", "check", "atomic", "snapshot")), "SHARED_WORK_REQUIRED")
        work.check()
        p.work_before = work.snapshot()
        work.check()
        p.completed.update(leaf_attempts=0, leaf_calls=0, backups_started=0, backups=0,
            phi_started=0, phi_calls=0, moments_started=0, moments=0,
            inverse_attempts=0, inverse_calls=0, tv_row_attempts=0, tv_row_returns=0)
        t = Trace(work, p)
        a = TracedArithmetic(t)
        p.phase = "ADMISSION"
        t.step("profile", lambda: need(fixed.BITS == 256
            and fixed.SCALE == 1 << 256, "P256_PROFILE"))
        k, row_ids = admit(problem, expected_scope, t)
        p.phase = "PREPARATION"
        tv_laws = {}
        for index, node in enumerate(problem.nodes):
            p.fees.append(a.exact(problem.fees[index]))
            if type(node) is Chance:
                p.laws[index] = tuple(a.exact(x) for x in node.probabilities)
            elif type(node) is TVChance:
                row_scope = LawScope(row_ids[index], expected_scope.joint_model_id,
                    expected_scope.dag_scope.objective_id, expected_scope.joint_axis_id,
                    expected_scope.dag_scope.epoch, node.children)
                state = RowProgress()
                record = dict(index=index, expected_scope=row_scope, progress=state, result=None)
                p.admissions.append(("tv104", index, record))
                def prepare():
                    p.completed["tv_row_attempts"] += 1
                    result = enclose(node.law, expected_scope=row_scope,
                                     work=work, progress=state)
                    record["result"] = result
                    p.completed["tv_row_returns"] += 1
                    tv_laws[index] = result
                    p.laws[index] = result.intervals
                    return result
                t.step("tv104_row", prepare, arguments=(index, node.law, row_scope))
        p.phase = "LEAVES"
        for index, node in enumerate(problem.nodes):
            if type(node) is not ScoreLeaf:
                continue
            state = leaf.Progress()
            p.leaf_progress[index] = state
            p.completed["leaf_attempts"] += 1
            result = leaf.evaluate(node.source, expected_scope=node.source.scope,
                                   work=work, progress=state)
            p.leaves[index] = result
            p.completed["leaf_calls"] += 1
            p.nodes[index] = (a.call("intersect", result.value_interval, BOX),
                tuple(a.call("intersect", x, SIGNED_GRADIENT_BOX)
                      for x in result.gradient_intervals))
        p.phase = "BACKUPS"
        for index, node in enumerate(problem.nodes):
            if type(node) in (Chance, TVChance):
                backup(index, node, p.fees[index], k, a, p)
        p.phase = "FINAL"
        def finish():
            nodes = tuple(p.nodes[index] for index in range(len(problem.nodes)))
            p.provisional = Evaluation(problem, tuple(sorted(tv_laws.items())),
                tuple(sorted(p.leaves.items())), nodes, nodes[-1][0], nodes[-1][1],
                tuple(sorted(p.planned.items())), tuple(sorted(p.completed.items())),
                p.work_before, work.snapshot())
            return p.provisional
        result = t.step("return", finish)
        p.returned, p.phase = True, "RETURNED"
        return result
    except BaseException as exc:
        p.primary, p.primary_traceback = exc, exc.__traceback__
        raise
