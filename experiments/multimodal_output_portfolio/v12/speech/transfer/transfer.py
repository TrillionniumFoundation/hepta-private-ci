"""Replay archived trajectories. No synthesis, model calls, or media downloads."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ETA = 3.


def probabilities(fail_a, fail_b):
    """Cell order is 00, 01, 10, 11 where 1 denotes failure."""
    a, b = np.asarray(fail_a), np.asarray(fail_b)
    if a.ndim != 1 or not len(a) or a.shape != b.shape or not np.isin([a, b], [0, 1]).all():
        raise ValueError("expected paired binary losses")
    return np.bincount((2*a + b).astype(int), minlength=4) / len(a)


def independent(p):
    a, b = p[2] + p[3], p[1] + p[3]
    return np.array([(1-a)*(1-b), (1-a)*b, a*(1-b), a*b])


def law(p):
    v = np.asarray(p, float)
    if v.shape != (4,) or not np.isfinite(v).all() or (v < 0).any() or abs(v.sum()-1) > 1e-10:
        raise ValueError("bad probability law")
    return v


def moment(p, w):
    return p[0] + p[1]*np.exp(ETA*(1-w)) + p[2]*np.exp(ETA*w) + p[3]*np.exp(ETA)


def optimal(p):
    q = law(p)
    if q[1] == q[2]:
        return .5
    if q[1] == 0 or q[2] == 0:
        return float(q[1] > 0)
    return float(np.clip(.5 + np.log(q[1]/q[2])/(2*ETA), 0, 1))


def regret(p, w):
    return np.log(moment(p, w) / moment(p, optimal(p))) / ETA


def robust(p, rho):
    """Minimize worst CE regret over (1-rho) p + rho * any joint law."""
    if not 0 <= rho <= 1:
        raise ValueError("contamination must be a probability")
    vertices = (1-rho)*law(p) + rho*np.eye(4)
    points = [0., 1.]
    quadratics = []
    for q in vertices:
        v = optimal(q)
        points.append(v)
        quadratics.append(np.array([q[2], q[0]+q[3]*np.exp(ETA),
                                    q[1]*np.exp(ETA)]) / moment(q, v))
    for x, y in combinations(quadratics, 2):
        for root in np.roots(x-y):
            if abs(root.imag) < 1e-10 and 1 < root.real < np.exp(ETA):
                points.append(float(np.log(root.real)/ETA))
    def objective(w):
        return max(regret(q, w) for q in vertices)
    best = min(points, key=lambda w: (objective(w), abs(w-.5)))
    return best, float(objective(best))


def lottery(p, w):
    return (1-w)*moment(p, 0.) + w*moment(p, 1.)


def robust_lottery(p, rho):
    """Minimax CE regret among mixtures choosing a single entire delivery."""
    if not 0 <= rho <= 1:
        raise ValueError("contamination must be a probability")
    vertices = (1-rho)*law(p) + rho*np.eye(4)
    points = [0., .5, 1.]
    lines = []
    for q in vertices:
        b, a = moment(q, 0.), moment(q, 1.)
        lines.append(np.array([b, a-b])/min(a, b))
    for x, y in combinations(lines, 2):
        offset, slope = x-y
        if slope and 0 < -offset/slope < 1:
            points.append(float(-offset/slope))
    def objective(w):
        return float(np.log(max(c+d*w for c, d in lines))/ETA)
    best = min(points, key=lambda w: (objective(w), abs(w-.5)))
    return best, objective(best)


def needed_contamination(p, target):
    a = law(p)
    return float(max(0., 1-np.min(law(target)[a>0]/a[a>0])))


def profile(a, b):
    p = probabilities(a, b)
    f = independent(p)
    v = optimal(p)
    return dict(cells=np.rint(p*len(a)).astype(int).tolist(),
                joint_fail_if_independent=float(f[3]*len(a)), best_share_a=v,
                independent_share_a=optimal(f), cost_of_independence=float(regret(p, optimal(f))))


def archived_shapes(root):
    sys.path.insert(0, str(root / "v10/generation"))
    import end_to_end as e
    import final_media
    import stratified

    runs = [e.load("cases"), e.rows(), final_media.requests(), stratified.data()]
    scores = e.compare()
    if scores != e.load("end_to_end"):
        raise ValueError("unmatched first stages")
    packets = [scores["initial"], scores["revised"]]
    for r, module, name in zip(runs[2:], (final_media, stratified), ("last", "stratified"), strict=True):
        result = e.score(r, module.items(), e.load(name+"_checked"), e.load(name+"_asr"))
        if result != e.load(name+"_scores"):
            raise ValueError("unmatched late stages")
        packets.append(result)
    for group in zip(*runs, strict=True):
        if len({(r["case"], r["input_sha_chain"], tuple(r["requested"])) for r in group}) != 1:
            raise ValueError("unpaired input")
    y = np.array([r["requested"] for r in runs[0]])
    z = np.array([[r["inferred"] for r in run] for run in runs])
    exact = z == y[None]
    rows = np.array([entry["rows"] for entry in packets])
    if not np.array_equal(rows[:, :, 2], exact.all(axis=2)):
        raise ValueError("grounding mismatch")
    failures = 1-rows[:, :, 3]
    names = ["initial", "sampling", "acoustic", "spelling"]
    comparisons = {names[i]+"_"+names[j]: profile(failures[i], failures[j])
                   for i, j in combinations(range(4), 2)}
    # Per-field plurality with deterministic latest-available tie break.
    ballots = np.eye(4, dtype=int)[z].sum(axis=0)
    merged = np.zeros_like(y)
    for proposal in z:
        count = np.take_along_axis(ballots, proposal[:, :, None], axis=2)[:, :, 0]
        merged = np.where(count == ballots.max(axis=2), proposal, merged)
    return dict(pairs=comparisons, joint_fail_ids=np.flatnonzero(failures.all(0)).tolist(),
                joint_fail_if_independent=float(len(y)*np.prod(failures.mean(axis=1))),
                impossible_fields=np.argwhere(~exact.any(axis=0)).tolist(),
                common_asr_fail_ids=np.flatnonzero((1-rows[:, :, 1]).all(axis=0)).tolist(),
                semantics=dict(latest=int(exact[-1].all(1).sum()),
                               vote=int((merged==y).all(1).sum()),
                               complete_ceiling=int(exact.all(2).any(0).sum()),
                               splice_ceiling=int(exact.any(0).all(1).sum())))


def domain_pairs(root):
    sys.path[:0] = [str(root / "v11/open/fresh"), str(root / "v11/open")]
    import score

    old = [score.read(arm)[0] for arm in ("template", "location")]
    import check

    new = [check.summarize(arm)[0] for arm in check.ARMS]
    if {r["place"] for r in score.PANEL} & {r["place"] for r in check.PANEL}:
        raise ValueError("overlapping regions")
    # 'compressed' requires both ASRs and picture/text, unlike 'joint_aac'.
    for key, j, k in [("primary", score.BOTH, "primary"), ("dual", score.STRICT, "compressed")]:
        yield key, [1 - x[:, j] for x in old], [1 - x[:, check.KEYS.index(k)] for x in new]


def transfer(old, new):
    p = probabilities(*old)
    target = probabilities(*new)
    def risk(q, w):
        return float(np.log(moment(q, w))/ETA)
    best_single = min(risk(target, 0.), risk(target, 1.))
    rng = np.random.default_rng(2154956)
    # Retain the ten fixed date windows, resample within each date.
    draws = rng.integers(6, size=(9999, 6, 10))*10+np.arange(10)
    def performance(w):
        a, b = new
        def resample(v):
            return np.log(np.exp(ETA*(v*a+(1-v)*b))[draws].mean((1,2)))/ETA
        mix = lottery(target, w)
        return dict(year_share=w, old=risk(p, w), transferred=risk(target, w),
                    one_draw=float(np.log(mix)/ETA), target_regret=float(regret(target, w)),
                    margin_vs_best_single=best_single-risk(target, w),
                    diff_vs_old_rule_interval=np.quantile(
                        resample(w)-resample(optimal(p)), [.025, .975]).tolist())
    plans = {"old_optimum": performance(optimal(p)),
             "old_independent": performance(optimal(independent(p))),
             "equal": performance(.5), "year": performance(1.)}
    single = {}
    for rho in (.1, .25, .5, .75, 1.):
        w, bound = robust(p, rho)
        plans["robust_"+str(rho)] = dict(performance(w), worst_ce_regret=bound)
        u, cap = robust_lottery(p, rho)
        paid = float(np.log(lottery(target, u))/ETA)
        single[str(rho)] = dict(probability_year=u, worst_ce_regret=cap,
                                target_ce=paid, target_regret=paid-best_single)
    return dict(old=profile(*old), new=profile(*new),
                target_best_ce=risk(target, optimal(target)),
                min_contamination=needed_contamination(p, target), strategies=plans,
                robust_single=single, best_single_ce=best_single)


def run(root):
    for entry in (HERE/"inputs.sha256").read_text().splitlines():
        expected, name = entry.split("  ")
        if sha256((root/name).read_bytes()).hexdigest() != expected:
            raise ValueError("unrecognized archival input "+name)
    shapes = archived_shapes(root)
    domains = {key: transfer(old, new) for key, old, new in domain_pairs(root)}
    return dict(shapes=shapes, regions=domains)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    print(json.dumps(run(parser.parse_args().root.resolve()), indent=2, allow_nan=False))
