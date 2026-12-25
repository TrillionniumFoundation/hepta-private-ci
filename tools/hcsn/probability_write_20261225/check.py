"""Independent geometry, analytic counterexamples, and same-data minimax checks."""
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter
import torch
from probability_write import ProbabilityBox, ProbabilityGuard
from conserved_write import ConservedGuard, SumBox
from guarded_write import basis
from check_geometry import run as geometry_check


def reject(fn):
    try:
        fn()
    except (ValueError, ArithmeticError):
        return 1
    raise AssertionError("invalid input accepted")


def run():
    started = perf_counter()
    torch.set_num_threads(1)
    gen = torch.Generator().manual_seed(2026122508)
    rand = lambda *shape: torch.randn(*shape, dtype=torch.float64, generator=gen)
    t = lambda value: torch.tensor(value, dtype=torch.float64)
    mass = 1/math.sqrt(2)
    x, base = t([[1.]]), t([[mass, 2.]])
    lo, hi = t([[0., -3.]]), t([[0., 0.]])
    guard = ProbabilityGuard(x, x[:, :0], lam=.25)
    domain = ProbabilityBox(lo, hi, base)
    zero = torch.zeros_like(lo)
    SumBox(lo, hi, t([0.]), 1).check(zero)
    rejected = reject(lambda: domain.check(zero))
    d, z, analytic = guard.solve(lo, hi, base, tol=1e-13)
    expected_target, expected = mass-2, .8*(2-mass)**2
    assert abs(float(z[0, 1])-expected_target) < 2e-15
    assert abs(float(d[0, 1])-.8*expected_target) < 2e-15
    assert abs(analytic["worst"]-expected) < 1e-13
    box_d, box_z, *_ = guard.protected(lo, hi)
    row_d, row_z, row_info = ConservedGuard(x, x[:, :0]).solve(lo, hi, t([0.]), 1)
    assert not box_d.count_nonzero() and not row_d.count_nonzero()
    predicted = base+x@d
    minimum_prediction = float((predicted[:, :1]-predicted[:, 1:].abs()).min()/math.sqrt(2))
    assert minimum_prediction < 0  # Target feasibility does not constrain predictions.
    analytic.update(expected=expected, target=z.tolist(), delta=d.tolist(),
                    row_only_worst=row_info["worst"],
                    minimum_updated_prediction_probability=minimum_prediction)
    SumBox(zero, zero, t([0.]), 1).check(zero)
    rejected += reject(lambda: ProbabilityBox(zero, zero, base))
    rejected += reject(lambda: ProbabilityBox(lo, hi, torch.zeros_like(base)))
    rejected += reject(lambda: ProbabilityBox(lo.float(), hi.float(), base.float()))
    rejected += reject(lambda: ProbabilityBox(lo, hi, t([[mass, float("nan")]])))
    rejected += reject(lambda: ProbabilityBox(t([[0., 0., 0.]]), t([[1., 1., 1.]]), t([[0., 0., 0.]])))
    rejected += reject(lambda: domain.project(torch.full_like(lo, float("nan"))))
    rejected += reject(lambda: guard.solve(lo, hi, base, maxiter=-1))
    # A representable absolute probability may disappear when translated to a
    # huge residual base. Such round trips must fail closed, not widen tolerance.
    catastrophic = ProbabilityBox(t([[-1e20, -1e20]]), t([[0., 1e20]]), t([[1e20, 0.]]))
    rejected += reject(lambda: catastrophic.project(t([[0., 0.]])))
    rejected += reject(lambda: catastrophic.linear(t([[0., 0.]])))
    records = []
    for seed in range(3):
        x, memory = rand(5, 9), rand(2, 9)
        solver = ProbabilityGuard(x, basis(memory))
        old = x@(rand(9, 20)*.03)
        probability = rand(5, 20).softmax(1)
        plus, minus = probability.chunk(2, 1)
        absolute = torch.cat((plus+minus, plus-minus), 1)/math.sqrt(2)
        actual = absolute-old
        required = mass-old[:, :10].sum(1)
        for wi, width in enumerate((.02, .1, .4)):
            lo, hi = actual-width, actual+width
            full_domain = ProbabilityBox(lo, hi, old)
            full_domain.check(actual)
            sums = SumBox(lo, hi, required, 10)
            answers, seconds = {}, {}
            order = ["box", "sum", "full"]
            order = order[(seed+wi)%3:]+order[:(seed+wi)%3]
            for name in order:
                begin = perf_counter()
                if name == "box":
                    delta, target, *_ = solver.protected(lo, hi, maxiter=4096, tol=1e-12)
                    elapsed = perf_counter()-begin
                    report = solver.evaluate(delta, lo, hi, target, actual)
                    report.update(steps=solver.last_solve["steps"])
                elif name == "sum":
                    other = ConservedGuard(solver.x, solver.columns, solver.lam)
                    begin = perf_counter()
                    delta, target, report = other.solve(lo, hi, required, 10, maxiter=4096, tol=1e-12)
                    elapsed = perf_counter()-begin
                    report.update(other.evaluate_set(delta, sums, target, actual))
                else:
                    delta, target, report = solver.solve(lo, hi, old, maxiter=4096, tol=1e-12)
                    elapsed = perf_counter()-begin
                    report.update(solver.evaluate_set(delta, full_domain, target, actual))
                    assert float((memory@delta).abs().max()) < 1e-10
                    assert report["gap"] < 2e-9
                absolute_target = old+target
                a, dd = absolute_target.chunk(2, 1)
                report["min_target_probability"] = float(((a-dd.abs())/math.sqrt(2)).min())
                report["target_probability_mass_error"] = float((a.sum(1)*math.sqrt(2)-1).abs().max())
                answers[name], seconds[name] = report, elapsed
            assert answers["sum"]["worst"] >= answers["box"]["worst"]-2e-9
            assert answers["full"]["worst"] >= answers["sum"]["worst"]-2e-9
            assert answers["full"]["min_target_probability"] >= -1e-12
            records.append(dict(seed=seed, width=width, results=answers, seconds=seconds))
    locked = ProbabilityGuard(t([[1.]]), t([[1.]]))
    delta, _, locked_info = locked.solve(t([[0., -3.]]), t([[0., 0.]]), base)
    assert not delta.count_nonzero() and locked_info["worst"] == 0
    geometry = geometry_check()
    root = Path(__file__).resolve().parent
    hashes = {name:hashlib.sha256((root/name).read_bytes()).hexdigest()
              for name in ("polytope.py", "probability_write.py", "check_geometry.py", "check.py")}
    for relative in ("conserved_write_20261225/conserved_write.py",
                     "paired_renewal_20261225/active/guarded_write.py"):
        hashes[relative] = hashlib.sha256((root.parent/relative).read_bytes()).hexdigest()
    return dict(synthetic_only=True, cpu_fp64=True, max_pairs=32, torch=torch.__version__,
                torch_threads=torch.get_num_threads(), rejected=rejected,
                geometry=geometry, analytic_counterexample=analytic,
                full_protection=locked_info, minimax_cases=records,
                source_sha256=hashes, seconds=perf_counter()-started)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
