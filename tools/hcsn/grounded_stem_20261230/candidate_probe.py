"""Portable, independent, synthetic math probes. No data or device calls."""
from pathlib import Path
import hashlib
import json
from fractions import Fraction as F
from dataclasses import replace
from support_m4 import m4_box


def pins():
    folder = Path(__file__).resolve().parent
    lines = (folder / "frozen_math.sha256").read_text().splitlines()
    assert len(lines) == 10
    for line in lines:
        sha, path = line.split("  ")
        assert hashlib.sha256((folder / path).read_bytes()).hexdigest() == sha


pins()
from continuation_moment_ndu_v1.types import (
    ResidualNode as N, ResidualProblem as P, ResidualAction as A,
    TerminalBox as T, TargetMoments as TM, MomentBox as B, DeterministicFee as C)
from continuation_moment_ndu_v1.bindings import bind_critic
from continuation_moment_ndu_v1.work import Attempt, Deadline, MomentFailure
from continuation_moment_ndu_v1.moments import backup
from continuation_moment_ndu_v1.residual_solver import residual_bounds


FULL = tuple(map(F, (-4, 0, 0, 16)))
TASK = hashlib.sha256(b"pure-math-fixed-M4-finite-v1").hexdigest()
FEE = C(F(1, 192), F(1, 64))
CASES = [
    ([-3, -2, -1], FULL),
    ([-2, -1, 0], (-4, 0, F(1, 2), F(5, 2))),
    ([F(-7, 3), F(-1, 3)], (-4, 0, 1, 2)),
    ([-4, -2, -1, 0], (F(-9, 4), F(-3, 4), 1, 10)),
    ([-1], FULL),
    ([-1, F(-1, 2)], (F(-7, 8), F(-3, 4), F(5, 8), 1)),
]


def main():
    deadline = Deadline()
    log = []

    def call(fn, *args, **kw):
        result, record = fn(*args, attempt=Attempt(deadline), **kw)
        assert result["authority"] == "DENY_ALL"
        assert result["natural_population_coverage"] is result["actual_host_fee"] is None
        assert record["status"] == "COMPLETE"
        log.append([record["kind"], record["attempted_units"], record["arithmetic_work"]])
        return result

    probes = []
    for support, broad in CASES:
        support, broad = tuple(map(F, support)), tuple(map(F, broad))
        tight = m4_box(broad, support)
        value = call(backup, B(*tight), FEE)["backup"]
        probes.append(dict(raw=list(map(str, broad)), xs=list(map(str, support)),
                           tight=list(map(str, tight)), result=value))
    # Inconsistent for singleton support {-1}, but admissible over [-4,0].
    impossible = tuple(map(F, (-1, -1, 2, 2)))
    broad = call(backup, B(*impossible), FEE)["backup"]
    # Root uses two powers of support, not a presumed law on those states.
    leaves = tuple(N(x, T(x, x), ()) for x in (F(-2), F(-3, 2), F(-1), F(-1, 4)))
    fee = C(F(0), F(0))
    initial = (N(F(-1), None, (A("first", None, fee, (1, 2)),
                                 A("second", None, fee, (3, 4)))), *leaves)
    ids = call(bind_critic, TASK, 1, initial)

    def problem(tight):
        root = initial[0]
        actions = []
        for i, a in enumerate(root.actions):
            raw = m4_box(FULL, [initial[j].critic for j in a.children]) if tight else FULL
            m = TM(B(*raw), ids["critic_sha256"], ids["context_sha256"][0][i])
            actions.append(replace(a, moments=m))
        return P(TASK, ids["critic_sha256"], 1,
                 (replace(root, actions=tuple(actions)), *leaves))

    loose, sharp = problem(False), problem(True)
    trees = dict(raw=call(residual_bounds, loose), tight=call(residual_bounds, sharp),
                 tight_old=call(residual_bounds, sharp, policy=(0, None, None, None, None)))
    rejected = {}
    for name, changed, policy in [
        ("stale_critic", replace(sharp, nodes=(replace(sharp.nodes[0], critic=F(-2)), *leaves)), None),
        ("partial_policy", sharp, (0,))]:
        attempt = Attempt(deadline)
        try:
            residual_bounds(changed, attempt, policy)
        except MomentFailure as failure:
            assert failure.root is failure.gap is failure.policy is None
            assert attempt.counts["inverse_entries"] == 0
            rejected[name] = attempt.status
        else:
            raise AssertionError("expected pre-arithmetic refusal")
    return dict(probes=probes, impossible_without_support=broad,
                trees=trees, attempted_success=log, refusals=rejected)


if __name__ == "__main__":
    payload = json.dumps(main(), sort_keys=True, separators=(",", ":")).encode() + b"\n"
    path = Path("finite_candidate.json")
    if not path.exists():
        with path.open("xb") as f:
            f.write(payload)
    assert path.read_bytes() == payload
    print(path.name, len(payload), hashlib.sha256(payload).hexdigest())
