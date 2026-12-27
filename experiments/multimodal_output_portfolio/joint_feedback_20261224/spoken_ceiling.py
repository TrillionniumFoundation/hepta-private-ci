"""Text-only ceilings under the uniform GRID grammar and the empirical recording law."""
from collections import defaultdict
from itertools import product
import math
import os
from pathlib import Path
import sys

import numpy as np
from audience_data import dates
from av_data import digest, dump
from ewt_data import LETTERS
from resource_opt import require
from spoken_panel import fetch, confirm
from spoken_source import SPLIT, references
from spoken_text import WORDS


def grammar():
    sets = [v.split() if v else [k for k in LETTERS[:-1] if k != "w"] for v in WORDS]
    require(math.prod(map(len, sets)) == 64000, "controlled language")
    for terms in product(*sets):
        yield " ".join(terms)[:16], 1./64000.


def binary(p, q):
    require(0 <= p <= 1. and 0 <= q <= 1., "binary law")
    if p <= q:
        return 0.
    if q == 0.:
        return math.inf
    return p*math.log(p/q)+(0. if p == 1. else (1.-p)*math.log((1.-p)/(1.-q)))


def optimize(law):
    # Every possible exact bonus winner is in support. The separate marginal mode
    # accounts for every unsupported action, even a fictitious string.
    total = sum(law.values())
    count = [defaultdict(int) for _ in range(8)]
    for key, p in law.items():
        for i, a in enumerate(key):
            count[i][a] += p
    guess = "".join(min(row, key=lambda a: (-row[a], a)) for row in count)
    hit = sum(c[letter] for c, letter in zip(count, guess))
    best = max(law.values())
    scores = {key: sum(c[a] for c, a in zip(count, key)) for key in law}
    h = math.fsum(-p*math.log2(p/total) for p in law.values())
    hchar = math.fsum(-p*math.log2(p/total) for c in count for p in c.values())
    bayes = math.fsum(total-math.fsum(v*v/total for v in c.values()) for c in count)/16.
    tied = [v for k, v in law.items() if scores[k] == hit]
    return dict(exact=best, char=hit/8., marginal_exact=law.get(guess, 0),
                any_valid_tie=total*int(bool(tied)), best_marginal_exact=max(tied, default=0),
                constrained_char=max(scores.values())/8., exact_char=max(v for k, v in scores.items() if law[k] == best)/8.,
                combined=max([hit]+[v+8*law[k] for k, v in scores.items()])/16., brier=bayes,
                entropy=h, marginal_bits=hchar, correlation=hchar-h,
                invalid_mass=total*float(guess not in law))


def solve(data):
    rows = list(data)
    require(abs(math.fsum(w for _, w in rows)-1.) < 1.e-12 and all(len(x) == 16 for x, _ in rows), "law")
    den = [round(1./w) for x, w in rows]
    denom = math.lcm(*set(den))
    require(all(abs(w*d-1.) < 1.e-14 for (x, w), d in zip(rows, den)) and
            sum(denom//v for v in den) == denom, "exact integer weights")
    out = []
    for t in dates():
        groups = defaultdict(lambda: defaultdict(int))
        for (x, _), v in zip(rows, den):
            groups[x[:t]][x[8:16]] += denom//v
        answers = [optimize(r) for r in groups.values()]
        metrics = {k: math.fsum(m[k] for m in answers)/denom for k in answers[0]}
        require(metrics["marginal_exact"] <= metrics["exact"]+1.e-12 and
                metrics["constrained_char"] <= metrics["char"]+1.e-12 and
                metrics["combined"] <= .5*(metrics["char"]+metrics["exact"])+1.e-12 and
                metrics["correlation"] >= -1.e-10, "oracle")
        out.append(dict(date=t, prefixes=len(groups), **metrics))
    shared = {k: math.fsum(m[k] for m in out)/4. for k in answers[0]}
    for k, a in zip(out, out[1:]):
        require(k["exact"] <= a["exact"]+1.e-12 and k["char"] <= a["char"]+1.e-12 and
                k["entropy"] >= a["entropy"]-1.e-10, "information")
    return dict(rows=len(rows), distinct=len(set(x[8:16] for x, _ in rows)), dates=out, mean=shared,
        bits_for_exact={str(j): binary(j/100., shared["exact"])/math.log(2.) for j in (10, 25, 50, 75, 90)})


def empirical(root, stage):
    confirm(root, stage)
    refs = references(root)
    for i in SPLIT[stage]:
        d, _ = fetch(root, i, refs)
        prefix = d["x"][:, :, :27].argmax(2)
        y = d["y"][:, :216].reshape(-1, 8, 27).argmax(2)
        weight = 1./(len(prefix)*len(SPLIT[stage]))
        for codes in np.column_stack((prefix, y)):
            yield "".join(LETTERS[c] for c in codes), weight


if __name__ == "__main__":
    stage = sys.argv[1]
    src = {k: digest(k) for k in ("spoken_ceiling.py", "spoken_text.py")}
    if stage == "grammar":
        data = grammar()
    else:
        key = f"spoken-{stage}-panel.json"
        src[key] = digest(key)
        data = empirical(Path(os.environ["GRID_ROOT"]), stage)
    out = solve(data)
    print(stage, out["rows"], out["mean"], out["bits_for_exact"])
    dump(Path(f"spoken-{stage}-ceiling.json"), dict(stage=stage, result=out, sources=src))
