"""Exact weak-duality upper bounds for shared static E6 score reductions.

All proof arithmetic uses integers. HiGHS only proposes nonnegative multipliers.
Run without options to generate or --verify to check the stored witnesses.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
if __package__:
    from . import run as r
else:
    import run as r

np, sparse, linprog = r.np, r.sparse, r.linprog
HERE = Path(__file__).resolve().parent
D = 1 << 64
TOL_EXP = 36


def rows(public):
    return [(h, code, float(q[a]), float(q[b]))
            for _,h,code,_,a,b,q,_ in r.inventory(public).values() if code]


def scaled(values, unit):
    out = []
    for v in values:
        n, d = float(v).as_integer_ratio()
        assert unit % d == 0
        out.append(n * (unit // d))
    return out


def dataset(evidence):
    r.load(evidence)
    public = r.g.worlds.sample(*r.FIT, "static-fit")
    with ProcessPoolExecutor(3, initializer=r.load, initargs=(evidence,)) as pool:
        data = [x for group in pool.map(rows, public, chunksize=12) for x in group]
    # Exact integer denominator for all binary64 features and scores.
    unit = 1 << max(TOL_EXP, max(
        float(v).as_integer_ratio()[1].bit_length()-1 for h,_,a,b in data for v in (*h,a,b)))
    h = [scaled(x[0], unit) for x in data]
    margin = [i-j for i,j in (scaled([a,b], unit) for _,_,a,b in data)]
    assert min(margin) >= 0
    safe = [i for i,x in enumerate(data) if x[1]==1]
    unsafe = [i for i,x in enumerate(data) if x[1]==2]
    assert len(h)==len(safe)+len(unsafe) and max(abs(v) for row in h for v in row) <= unit
    return h, margin, safe, unsafe, unit


def constraints(data):
    h, m, safe, unsafe, unit = data
    tol = unit >> TOL_EXP
    # 0 <= z <= 1, m_i z_i - d_i <= tol.
    # A true switch requires d_i >= m_i - tol. The RHS slack
    # makes z=0 feasible also for d_i=-tol. This can only loosen a bound.
    rows = [(h[i], m[i]+tol, -1, 0) for i in unsafe]
    rows.extend(([-x for x in row], tol, -1, 0) for row in h)
    rows.extend(([-x for x in h[i]], tol, j, max(m[i], 0)) for j,i in enumerate(safe))
    return rows


def propose(data, objective, bound):
    h, margin, safe, unsafe, unit = data
    records = constraints(data)
    lhs = sparse.csr_matrix(np.array([row for row,_,_,_ in records], dtype=float)/float(unit))
    rhs = np.array([b for _,b,_,_ in records], dtype=float)/float(unit)
    cost = -np.r_[np.zeros(49), objective]
    aux = sparse.vstack([sparse.csr_matrix((len(records)-len(safe),len(safe))),
                         sparse.diags([margin[i]/unit for i in safe])])
    result = linprog(cost, A_ub=sparse.hstack([lhs,aux], format="csr"), b_ub=rhs,
                     bounds=[(-bound,bound)]*49+[(0.,1.)]*len(safe), method="highs-ipm")
    assert result.success
    return [[i, round(float(-v)*D)] for i,v in enumerate(result.ineqlin.marginals) if v < 0]


def verify(data, multipliers, objective):
    h, margin, safe, unsafe, unit = data
    records = constraints(data)
    denominator = unit * D
    bound = 0
    residual = [0]*49
    aux = [int(x)*denominator for x in objective]
    assert len(aux)==len(safe) and all(0 <= x <= denominator for x in aux)
    for i,y in multipliers:
        assert type(i) is int and type(y) is int and 0<=i<len(records) and y>=0
        row,b,j,coefficient = records[i]
        bound += y*b
        for k,x in enumerate(row):
            residual[k] -= y*x
        if j >= 0:
            aux[j] -= y*coefficient
    # |v_j| <= 3/8 relaxes 3||v||^2 <= 25/64. No dual feasibility
    # tolerance is needed, since unbalanced coefficients are paid in full.
    top = 8*(bound+sum(max(x,0) for x in aux)) + 3*sum(map(abs,residual))
    bottom = 8*denominator
    assert top >= 0
    return dict(numerator=str(top), denominator=str(bottom), joint_upper=top//bottom,
                safe=len(safe), guaranteed_unattainable=len(safe)-top//bottom)


def test_pair(data, i, j):
    h, margin, safe, unsafe, unit = data
    assert i in safe and j in unsafe
    # Necessary by Cauchy-Schwarz for ||v||^2 <= 25/192.
    gap = margin[i]-margin[j]-2*(unit >> TOL_EXP)
    return gap > 0 and 192*gap*gap > 25*sum((x-y)**2 for x,y in zip(h[i],h[j]))


def propose_pairs(data):
    from scipy.spatial.distance import cdist
    h, margin, safe, unsafe, unit = data
    features = np.array(h, dtype=float)/float(unit)
    gaps = np.array(margin, dtype=float)/float(unit)
    # Floating point chooses a witness. Integer arithmetic verifies it.
    penalties = gaps[unsafe] + np.sqrt(25/192)*cdist(features[safe], features[unsafe])
    result = []
    for i,k in zip(safe, penalties.argmin(axis=1), strict=True):
        j = unsafe[int(k)]
        if test_pair(data, i, j):
            result.append([i,j])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence",type=Path,default=HERE.parent / "neuron_evidence")
    parser.add_argument("--verify",type=Path)
    args = parser.parse_args()
    data = dataset(args.evidence)
    h,m,safe,unsafe,unit = data
    objective = [1]*len(safe)
    if args.verify:
        witness = json.loads(args.verify.read_bytes())
        multipliers = [[i, int(y)] for i, y in witness["multipliers"]]
        pairs = witness["pairs"]
    else:
        multipliers = propose(data,objective,3/8)
        pairs = propose_pairs(data)
    assert len(set(i for i,j in pairs)) == len(pairs)
    assert all(test_pair(data, i, j) for i,j in pairs)
    result = dict(pairs=pairs, individually_impossible_at_least=len(pairs),fit=r.FIT, rows=len(h), unsafe=len(unsafe), tol_exp=TOL_EXP,
                  denominator=str(D), data_sha256=sha256(r.g.context.canonical(data).encode()).hexdigest(),
                  source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  case="all nonnegative continuation reductions; shared static vector",
                  bound=verify(data,multipliers,objective),
                  multipliers=[[i, str(y)] for i, y in multipliers])
    if args.verify:
        assert json.loads(r.g.context.canonical(result)) == json.loads(args.verify.read_bytes())
        print(json.dumps(dict(result["bound"], individually_impossible_at_least=len(pairs)),sort_keys=True))
    else:
        print(json.dumps(result, sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    main()
