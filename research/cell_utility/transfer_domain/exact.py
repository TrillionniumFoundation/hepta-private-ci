"""Independent integer audit of coefficientwise round-to-nearest-even ridge edits."""
from fractions import Fraction
import json
from pathlib import Path
import sys

from prefix import Q, root
from .adapt import HERE, LEVELS, blocks, group
from .hia_prior import rounding_box


def exact_scaled(g, y, prior):
    """Return an inverse-free exact solution in Q24 coefficient units.

    Input rows and sufficient statistics themselves are unscaled binary counts.
    The caller checks the statistics against raw groups. A positive pivot by
    itself says nothing about how these inputs were collected.
    """
    n = len(g)
    if not n or not y or len(prior) != len(y) or any(len(r) != n for r in g+y+prior):
        raise ValueError("shape")
    if any(type(x) is not int for row in g+y+prior for x in row):
        raise ValueError("integer profile")
    if any(g[i][j]!=g[j][i] for i in range(n) for j in range(i)):
        raise ValueError("symmetric Gram required")
    a = [[x+4*int(i==j) for j,x in enumerate(row)] +
         [Q*rhs[i]+4*p[i] for rhs,p in zip(y,prior,strict=True)] for i,row in enumerate(g)]
    previous = 1
    for k in range(n):
        pivot = a[k][k]
        if pivot <= 0:
            raise ValueError("nonpositive leading minor")
        for i in range(k+1,n):
            b = a[i][k]
            for j in range(k+1,n+len(y)):
                a[i][j], rem = divmod(pivot*a[i][j]-b*a[k][j], previous)
                if rem:
                    raise ValueError("inexact elimination")
            a[i][k] = 0
        previous = pivot
    out = []
    for col in range(len(y)):
        w = [Fraction(0)]*n
        for i in reversed(range(n)):
            w[i] = Fraction(a[i][n+col]-sum(a[i][j]*w[j] for j in range(i+1,n)),a[i][i])
        for i,row in enumerate(g):
            lhs = 4*w[i]+sum(v*c for v,c in zip(w,row,strict=True))
            if lhs != Q*y[col][i]+4*prior[col][i]:
                raise ValueError("substitution failed")
        out.append(w)
    return out


def compare(g, y, p, proposed):
    exact = exact_scaled(g,y,p)
    errors = [abs(a-b) for r,s in zip(exact,proposed,strict=True) for a,b in zip(r,s,strict=True)]
    return dict(matches=[[round(x) for x in r] for r in exact] == proposed,
                coordinates=len(errors),ties=sum(e==Fraction(1,2) for e in errors),
                worst_error_in_grid_units=float(max(errors)))


def counterexample():
    # Identical columns can admit a large undetected contrast in the loose row bound.
    g = [[4,4],[4,4]]
    proposed = [[1,-1],[0,0]]
    zero = [[0,0],[0,0]]
    y = [[0,0],[4,4]]
    # Use actual one-hot labels, second coordinate row exactly round(Q/3).
    proposed[1] = [round(Fraction(Q,3))]*2
    r = [(sum(x*v for x,v in zip(row,g[i])) + 4*row[i]-Q*y[c][i])*Q**2
         for c,row in enumerate(proposed) for i in range(2)]
    return dict(box=rounding_box(r,g),**compare(g,y,zero,proposed))


def run(folder, edits, source):
    fit = json.loads(edits.read_bytes())
    src = json.loads(source.read_bytes())
    proof = json.loads((HERE/"adapt_freeze.json").read_bytes())
    if (root(fit),root(src)) != (proof["payload"],proof["prior"]):
        raise ValueError("model digest")
    data = group(folder)
    checks = {}
    for n in LEVELS:
        table = sum(blocks(data[k]) for k in fit["keys"][:n])
        if root(table.tolist()) != proof["checkpoints"][str(n)]["blocks"]:
            raise ValueError("moment source")
        w = fit["models"][str(n)]
        for idx,t in enumerate([table.sum(axis=0),*table]):
            prior = src["pooled"][0] if not idx else src["routed"][idx-1]
            for mode in ("local","centered"):
                tag = f"{n}-{idx}-{mode}"
                p = prior if mode == "centered" else [[0]*65 for _ in range(2)]
                candidate = w[mode][0] if not idx else w[mode+"_split"][idx-1]
                checks[tag] = compare(t[:,:65].tolist(),t[:,65:].T.tolist(),p,candidate)
    return dict(checked=checks,loose=counterexample())


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
