"""Post-outcome integer-grid oracle and an analytic local-level diagnostic."""
from fractions import Fraction
from pathlib import Path
import json
import sys

import numpy as np

from check_trace import link
from eligibility import BASE, HERE, NAMES, Q, losses, validated
from swap import check


def moments(prefix):
    # Random walk plus white observation noise. Estimate the zero-mean second
    # moments on A. Enforce nonnegative process and observation variances.
    diff = [y-x for x, y in zip(prefix, prefix[1:])]
    c0 = Fraction(sum(x*x for x in diff), len(diff))
    c1 = Fraction(sum(x*y for x, y in zip(diff, diff[1:])), len(diff)-1)
    r = min(c0/2, max(0, -c1))
    q = c0-2*r
    if q+r == 0:
        return BASE
    # a*q - (1-a)^2*r is increasing in a. Compare at exact grid midpoints.
    for m in range(32, 992):
        a = Fraction(2*m+1, 2048)
        if a*q >= (1-a)**2*r:
            return m
    return 992


def grid(series, start):
    m = np.arange(32, 993, dtype=np.int64)
    x = np.full_like(m, series[0])
    total = np.zeros_like(m)
    check((len(series)-start)*(8*Q)**2 < 2**63, "denominator")
    for i, y in enumerate(series[1:], 1):
        if i >= start:
            total += (x-y)**2
        z = m*x+(1024-m)*y
        x = np.sign(z)*(np.abs(z)//1024)
    return total


def run(folder, lib):
    api = link(lib)
    scores = json.loads((HERE/"eligibility_scores.json").read_bytes())
    rows = {}
    for name in NAMES:
        series, info = validated(folder, name)
        a, b = info["a"], info["b"]
        terminal = grid(series, b)
        best = int(np.argmin(terminal))+32
        fit = moments(series[:a])
        adopted = fit if losses(series[:b], a, fit, api) < losses(series[:b], a, BASE, api) else BASE
        choices = scores["by_source"][name]["selected"]
        for action in {best, fit, adopted, *choices.values()}:
            if action:
                check(int(terminal[action-32]) == losses(series, b, action, api), "grid versus HIA")
        cap = min(losses(series, b, choices[k], api) for k in ("parent","tuned","previous"))
        n = (len(series)-b)*2*Q*Q
        rows[name] = dict(oracle=best, oracle_gain=(cap-int(terminal[best-32]))/n,
                          reachable=int(sum(terminal < cap)), moment=fit, adopted=adopted,
                          moment_loss=int(terminal[adopted-32])/n)
    return dict(post_hoc=True, sources=rows, positive=sum(r["reachable"] > 0 for r in rows.values()),
                moment_mean=sum(r["moment_loss"] for r in rows.values())/len(rows))


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
