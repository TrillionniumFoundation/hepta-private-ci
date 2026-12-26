"""同一实验可独立打包运行。输出精确非线性目标、预定 T 和平坦策略回放。"""
from pathlib import Path
import json
import numpy as np
from nested import Rule, law, rc, tx, solve, root
from fit_nested import train, evaluate


def gradient(kind):
    rule = Rule(kind)
    w = np.random.default_rng(6004).normal(0, .6, 48)
    data = tx.population(6, 136)
    loss, parts = evaluate(w, data, 5, rule, True)
    fd = np.array([(evaluate(w + u, data, 5, rule)
                    - evaluate(w - u, data, 5, rule)) / 2.e-5
                   for u in np.eye(len(w)) * 1.e-5])
    error = np.max(abs(fd - parts.sum(-1)))
    dropped = np.max(abs(fd - parts[:, :3].sum(-1)))
    assert error < 2.e-7 and dropped > 1.e-5
    return dict(loss=loss, error=float(error), dropped=float(dropped))


def benchmark(w, data, h, rule):
    tab = law(w, *data, rule)
    sol = solve(tab, h, rule, details=True, fixed=True)
    flat = rc.solve(*tab, h=h)
    replay = root(tab, flat["S"], sol["dw"], rule, "flat")
    first = sol["S"]
    conditional_flat = root(tab, first, sol["dw"], rule, "flat")
    disagree = (conditional_flat["T"] != sol["T"]).any(-1)
    mass = float(rc.product_prob(tab[3][first]) @ disagree)
    utility = float(rule.utility(sol["value"]))
    gain = utility - float(rule.utility(sol["pre"]["value"]))
    flat_gap = utility - float(rule.utility(replay["value"]))
    assert min(gain, flat_gap) >= -1.e-11
    assert sol["lower"] - 1.e-11 <= sol["value"] <= sol["upper"] + 1.e-11
    return dict(S=first.tolist(), flat_S=flat["S"].tolist(), value=sol["value"],
                lower=sol["lower"], upper=sol["upper"], examined=sol["visited"],
                total=sol["total"], pre_examined=sol["fixed_visited"],
                utility=utility, gain_pre=gain, gain_flat=flat_gap,
                changed_T_given_nested_S=mass)


def run(seed=9442):
    out = {}
    for kind in ("power", "harmonic"):
        rule = Rule(kind)
        check = gradient(kind)
        w = train(seed, rule)
        test = benchmark(w, tx.population(16, seed + 3000), 8, rule)
        out[kind] = dict(gradient=check, test=test)
    return out


if __name__ == "__main__":
    report = run()
    Path("result.json").write_text(json.dumps(report, allow_nan=False, sort_keys=True) + "\n")
    print(json.dumps(report, allow_nan=False, sort_keys=True))
