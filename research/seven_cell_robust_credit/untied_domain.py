"""Global two-coordinate Q32 optimization on the frozen T6 training inputs only."""
from hashlib import sha256
from itertools import product
import importlib.util
import json
from pathlib import Path
import sys

from tied_domain import STATES,L,W,MODEL,TRAIN,FUTURE,SEEDS,encoded,pin,prepare,require,segment
from curvature_interval import point,plus,minus,times,scale

LIMIT = 4096
HERE = Path(__file__).resolve().parent
ORIGIN = (0,0)
WIDTH = 2*L+1
BOX = ((-L,L),(-L,L))


def evaluate(rows,box):
    # Each state has its own policy coordinate. Differentiate through both
    # rows of the transition law, including changes in downstream occupancy.
    zero = (0,0)
    total = zero
    slope = [zero,zero]
    for r,q,prior,terminal,beta,gamma in rows:
        c = [segment(r[j],*box[j]) for j in STATES]
        p = [[segment(t,*box[j]) for t in q[j]] for j in STATES]
        v = list(map(point,terminal))
        dv = [[zero,zero],[zero,zero]]
        for _ in range(10):
            vn,dn = [],[]
            for j in STATES:
                row = p[j]
                z = plus(times(row[0],v[0]),times(row[1],v[1]))
                s = plus(scale(q[j][0][1],v[0]),scale(q[j][1][1],v[1]))
                k = plus(point(beta),scale(2*gamma,z))
                vn.append(plus(c[j],times(z,plus(point(beta),scale(gamma,z)))))
                dd = []
                for t in STATES:
                    dz = plus(times(row[0],dv[0][t]),times(row[1],dv[1][t]))
                    if t==j:
                        dd.append(plus(point(r[j][1]),times(k,plus(s,dz))))
                    else:
                        dd.append(times(k,dz))
                dn.append(dd)
            v,dv = vn,dn
        for j in STATES:
            total = plus(total,scale(prior[j],v[j]))
            for t in STATES:
                slope[t] = plus(slope[t],scale(prior[j],dv[j][t]))
    return total,slope


def singleton(x):
    return tuple((t,t) for t in x)


def volume(box):
    return (box[0][1]-box[0][0]+1)*(box[1][1]-box[1][0]+1)


def optimize(rows):
    points = {}
    def observe(x):
        if x not in points:
            points[x] = evaluate(rows,singleton(x))[0]
        return points[x]
    for pt in product((-L,L),repeat=2):
        observe(pt)
    trace = sha256()
    todo = [BOX]
    collapsed = discarded = leaves = n = 0
    while todo and n<LIMIT:
        box = todo.pop()
        v,g = evaluate(rows,box)
        n += 1
        trace.update(encoded([box,v,g]))
        if v[1]<max(d[0] for d in points.values()):
            discarded += volume(box)
            continue
        widths = [b-a for a,b in box]
        if not max(widths):
            pt = tuple(a for a,b in box)
            require(observe(pt)==v)
            leaves += 1
            continue
        reduced = []
        for j,(a,b) in enumerate(box):
            reduced.append((b,b) if g[j][0]>0 else (a,a) if g[j][1]<0 else (a,b))
        if tuple(reduced)!=box:
            collapsed += volume(box)-volume(reduced)
            todo.append(tuple(reduced))
            continue
        t = int(widths[1]>widths[0])
        a,b = box[t]
        m = (a+b)//2
        for part in ((m+1,b),(a,m)):
            child = list(box)
            child[t] = part
            todo.append(tuple(child))
    unexamined = sum(map(volume,todo))
    require(unexamined+collapsed+discarded+leaves==WIDTH**2)
    top = max(points,key=lambda p:points[p][0])
    unique = not todo and all(points[top][0]>v[1] for x,v in points.items() if x!=top)
    return dict(best=top if unique else None,certified=unique,boxes=n,levels_digest=trace.hexdigest(),
                removed_by_slope=str(collapsed),removed_by_value=str(discarded),points=len(points),
                leaves=leaves,remaining=str(unexamined))


def signs(diff):
    return 1 if diff[0]>0 else -1 if diff[1]<0 else 0


def compare(rows,tied,choice):
    value = lambda x:evaluate(rows,singleton(x))[0]
    common = value(ORIGIN)
    old = value(tied)
    new = old if choice==tied else value(choice)
    gain = minus(new,common)
    change = (0,0) if choice==tied else minus(new,old)
    return dict(gain=gain,over_shared=change,sign=signs(gain),pair_sign=signs(change),
                gain_lo=gain[0]/(len(rows)*W),pair_lo=change[0]/(len(rows)*W))


def main(root):
    model_path = root/"t4/source/ndu_model.py"
    pin(model_path,MODEL)
    spec = importlib.util.spec_from_file_location("frozen_family",model_path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    families = {s:model.family(s) for s in SEEDS}
    train = {s:model.worlds(families[s],s+17000000,12) for s in SEEDS}
    require(sha256(encoded(dict(families=families,worlds=train,new_family_data=True))).hexdigest()==TRAIN)
    rows = {s:optimize(list(map(prepare,train[s]))) for s in SEEDS}
    selected = sha256(encoded(rows)).hexdigest()
    # Only the frozen training tables enter optimize. Reuse existing Q32 results
    # and assessment worlds only after fixing all 24 two-coordinate decisions.
    ref = json.loads(pin(HERE/"tied_domain.json",
                         "ea8d7885ebc1380b18b5a0350c16e6e8c39c813fb61ac3d172a88befefde004f"))
    test = {s:model.worlds(families[s],s+51000000,32) for s in SEEDS}
    require(sha256(encoded(test)).hexdigest()==FUTURE)
    for seed,row in rows.items():
        if not row["certified"]:
            continue
        linked = (ref["training"][str(seed)]["maximum"],)*2
        word = row["best"]
        row["tied"] = linked
        row["training"] = compare(list(map(prepare,train[seed])),linked,word)
        require(row["training"]["pair_sign"]==int(word!=linked))
        row["assessment"] = compare(list(map(prepare,test[seed])),linked,word)
    complete = [v for v in rows.values() if v["certified"]]
    totals = {}
    for key in ("training","assessment"):
        counts = {}
        for field in ("sign","pair_sign"):
            counts[field] = [sum(v[key][field]==i for v in complete) for i in (-1,0,1)]
        counts["mean_gain_lower_display"] = sum(v[key]["gain_lo"] for v in complete)/max(1,len(complete))
        counts["mean_paired_lower_display"] = sum(v[key]["pair_lo"] for v in complete)/max(1,len(complete))
        totals[key] = counts
    return dict(training_commitment=selected,max_boxes=LIMIT,domain_points=str(WIDTH**2),proofs=rows,
                summary=totals,certified=len(complete),boxes=sum(v["boxes"] for v in rows.values()))


if __name__=="__main__":
    sys.stdout.buffer.write(encoded(main(Path(sys.argv[1]))))
