"""One complete, fixed-P0 DAG evaluation; no policy search or robust-law selection."""
from joint_bounded_score_v1 import leaf
from categorical256_ndu_interval_v1 import interval_fixed as f
from .contract import Progress, Evaluation, ScoreLeaf, Chance, need
from .admission import admit
from .tracing import Trace, TracedArithmetic
from .backup import backup, SIGNED_GRADIENT_BOX
from .inherited_arithmetic import BOX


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
            inverse_attempts=0, inverse_calls=0)
        t = Trace(work, p)
        a = TracedArithmetic(t)
        p.phase = "ADMISSION"
        t.step("profile", lambda: need(f.BITS == 256 and f.SCALE == 1 << 256,
                                       "P256_PROFILE"))
        k = admit(problem, expected_scope, t)
        for index, node in enumerate(problem.nodes):
            p.fees.append(a.exact(problem.fees[index]))
            if type(node) is Chance:
                p.laws[index] = tuple(a.exact(x) for x in node.probabilities)
        p.phase = "LEAVES"
        for index, node in enumerate(problem.nodes):
            if type(node) is not ScoreLeaf:
                continue
            state = leaf.Progress()
            p.leaf_progress[index] = state
            p.completed["leaf_attempts"] = p.completed.get("leaf_attempts", 0) + 1
            result = leaf.evaluate(node.source, expected_scope=node.source.scope,
                                   work=work, progress=state)
            p.leaves[index] = result
            p.completed["leaf_calls"] = p.completed.get("leaf_calls", 0) + 1
            p.nodes[index] = (a.call("intersect", result.value_interval, BOX),
                tuple(a.call("intersect", x, SIGNED_GRADIENT_BOX)
                      for x in result.gradient_intervals))
        p.phase = "BACKUPS"
        for index, node in enumerate(problem.nodes):
            if type(node) is Chance:
                backup(index, node, p.fees[index], k, a, p)
        p.phase = "FINAL"
        def finish():
            nodes = tuple(p.nodes[index] for index in range(len(problem.nodes)))
            p.provisional = Evaluation(problem, tuple(sorted(p.leaves.items())), nodes,
                nodes[-1][0], nodes[-1][1], tuple(sorted(p.planned.items())),
                tuple(sorted(p.completed.items())), p.work_before, work.snapshot())
            return p.provisional
        result = t.step("return", finish)
        p.returned, p.phase = True, "RETURNED"
        return result
    except BaseException as exc:
        p.primary, p.primary_traceback = exc, exc.__traceback__
        raise
