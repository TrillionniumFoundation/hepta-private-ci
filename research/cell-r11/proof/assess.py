"""Finite-panel bounds, game decomposition and witness checking."""
from intervention import *
from math import comb, lcm
import json, csv

ALL = 65535
ONLY_TOP = 0x5555
ONLY_JUDGE = 0xAAAA
INDEX = np.arange(65536)
NAMES = [f"{p}{g}" for g in [8,9,10] for p in ["time","sim"]]
# Keep exact integer objective coefficients small enough for joint max-min validation.
SCALE = 10**10
Q = 10**7


def payoffs(data):
    """Round each exact project-cluster-weighted reward down once per code, panel and time."""
    cols = []
    for d in range(2):
        pos = np.where(data["panel"] == d)[0]
        den = (data["weight"][pos]*data["denom"][pos]).tolist()
        common = lcm(*den)
        multiplier = np.array([common // n for n in den],dtype=object)
        counts = data["pay"][pos[None,:],data["action"][:,:,pos]]
        numerator = counts @ multiplier
        assert np.all((numerator >= 0) & (numerator <= common))
        cols.append((numerator*SCALE // common).astype(np.int64))
    return np.stack(cols, axis=-1)


def check_source(data, table):
    for k in range(5):
        routes = data["trace"][k,7:,:,-2]
        actual = table[np.arange(3)[:,None],routes].mean(axis=1)/SCALE
        assert np.max(np.abs(actual-data["reference"][k])) < 1.01/SCALE


def values(table, paths):
    return table[np.arange(3), paths].reshape(len(paths),6)


def aggregate(table, workers):
    scores = np.zeros((65536,6),np.int64)
    for path in workers:
        scores += values(table,path)
    return scores


def attribution(scores):
    """Shapley values for the full game, direct last-switch and cross-generation contrasts."""
    record = []
    counts = np.array([i.bit_count() for i in range(65536)])
    for bit in range(16):
        off = INDEX[INDEX & (1<<bit) == 0]
        on = off + (1<<bit)
        diff = (scores[on]-scores[off])/(64*SCALE)
        weight = np.array([1/(16*comb(15,j)) for j in range(16)])[counts[off]]
        assert abs(weight.sum()-1) < 1e-13
        contribution = weight @ diff
        for c, key in enumerate(NAMES):
            d = diff[:,c]
            record.append([key,3+bit//2,["proposer","judge"][bit%2],contribution[c],
                           d[-1], d[0], d.min(),d.max(), np.sum(d>1/SCALE),np.sum(d< -1/SCALE)])
    for j in range(6):
        assert abs(sum(row[3] for row in record if row[0] == NAMES[j]) -
                   (scores[-1,j]-scores[0,j])/(64*SCALE)) < 1e-14
    return record


def bound(xs):
    """Cutting-plane method to find a dual bound. Also obtain a near-optimal primal mixture.

    xs is a list of action x dimension return arrays. For one common schedule it contains just
    one array of sums over paths. For path-dependent schedules it contains one array per
    path, potentially after removing exact duplicates. Both normalize by 64 * SCALE.
    """
    from scipy.optimize import linprog
    d = xs[0].shape[1]
    assert all(x.dtype==np.int64 and x.shape[1]==d for x in xs)
    denominator = SCALE*64
    points = []
    supports = []
    w = np.full(d,1/d)
    for _ in range(200):
        selected = [int((x@w).argmax()) for x in xs]
        v = sum(x[i] for x,i in zip(xs,selected,strict=True))/denominator*1e4
        if len(points) and (float(v@w) <= r.fun + 1.e-8 or selected in supports):
            break
        points.append(v)
        supports.append(selected)
        r = linprog([0.]*d+[1.], A_ub=np.column_stack([points,-np.ones(len(points))]),
                    b_ub=np.zeros(len(points)), A_eq=[[1.]*d+[0.]], b_eq=[1.],
                    bounds=[(0,1)]*d+[(None,None)], method="highs")
        assert r.success
        w = r.x[:d]
    # Convert to integer dual and primal witnesses, then prove the interval by exact sums.
    def weight(a):
        out = np.maximum(np.rint(a*Q).astype(np.int64),0)
        out[np.argmax(out)] += Q-out.sum()
        assert out.sum() == Q and out.min()>=0
        return out
    dual = weight(w)
    primal = weight(-r.ineqlin.marginals)
    mix = [(int(a), row) for a,row in zip(primal,supports,strict=True) if a]
    lower, upper = audit(xs, dual, mix)
    assert 0 <= upper-lower < 1e-7
    return {"lower":lower,"upper":upper,"weights":dual.tolist(),"mixture":mix}


def audit(xs, dual, mix):
    """Optimizers are not trusted. Test exact inequalities after integer rounding."""
    dual = np.array(dual,dtype=np.int64)
    assert (dual >= 0).all() and dual.sum()==Q
    assert sum(a for a,_ in mix)==Q and all(0 < a <= Q and len(j)==len(xs) for a,j in mix)
    # Weighted integer sums are safe under the observed extrema.
    assert sum(int(np.abs(x).max()) for x in xs)*Q < 2**63
    high = sum(int((x @ dual).max()) for x in xs)
    reward = np.zeros(len(dual),np.int64)
    for z,ids in mix:
        for x,j in zip(xs,ids,strict=True):
            assert 0 <= j < len(x)
            reward += z*x[j]
    low = int(reward.min())
    assert low <= high
    # Each worker exact score is in [reported, reported+1/SCALE).
    # Paired values therefore need at most 1/SCALE clearance in either direction.
    return (low-64*Q)/(64*SCALE*Q), (high+64*Q)/(64*SCALE*Q)


def scenarios(table, workers, scores):
    for label,bits in [("both", ALL), ("proposer", ONLY_TOP), ("judge", ONLY_JUDGE),
                       ("final3", 0xfc00)]:
        reset = ALL ^ bits
        valid = INDEX[INDEX & reset == reset]
        difference = scores[valid]-scores[reset]
        yield label,"common", valid, difference, [difference]
        local = []
        for path in workers:
            support = np.unique(path[valid],axis=0)
            local.append(values(table,support) - values(table,path[[reset]]))
        yield label,"per_path",valid,difference,local


    for label in ["all_controls", "paired_controls"]:
        def gap(A):
            if label == "all_controls":
                return np.column_stack([A-A[j] for j in (0, ONLY_TOP, ONLY_JUDGE)])
            return np.column_stack([A-A[0], A-A[INDEX & ONLY_TOP], A-A[INDEX & ONLY_JUDGE]])
        joint = gap(scores)
        yield label,"common",INDEX,joint,[joint]
        local = []
        for p in workers:
            code = p.astype(np.uint32) @ np.array([1,256,65536],dtype=np.uint32)
            if label == "paired_controls":
                packed = np.column_stack([code,code[INDEX & ONLY_TOP],code[INDEX & ONLY_JUDGE]])
                code = np.ascontiguousarray(packed).view("V12").ravel()
            first = np.unique(code,return_index=True)[1]
            local.append(np.unique(gap(values(table,p))[first],axis=0))
        yield label,"per_path",INDEX,joint,local


def generate(table, workers, scores):
    out = []
    for label, setting, valid, diff, xs in scenarios(table,workers,scores):
        entry = {"active":label,"scope":setting,"schedules":len(valid),**bound(xs)}
        if setting == "common":
            best = diff.min(1).argmax()
            entry["best_mask"]=int(valid[best])
            entry["best_common_pure"]=(diff[best]/(64*SCALE)).tolist()
            entry["actual"]=(diff[-1]/(64*SCALE)).tolist()
            entry["single_coordinate_ceiling"]=(diff.max(0)/(64*SCALE)).tolist()
        out.append(entry)
        print(label, setting, entry["lower"]*100, entry["upper"]*100,
              min(entry["best_common_pure"])*100 if setting=="common" else "",flush=True)
    Path("bounds.json").write_text(json.dumps(out,indent=2) + "\n")


def main():
    data = np.load("v10_inputs.npz")
    workers = np.load("workers.npz")["workers"]
    table = payoffs(data)
    check_source(data,table)
    scores = aggregate(table,workers)
    rows = attribution(scores)
    with open("attribution.csv","w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow("panel source_generation control shapley remove_from_all add_to_empty min max positive negative".split())
        writer.writerows(rows)
    generate(table,workers,scores)


if __name__ == "__main__":
    main()
