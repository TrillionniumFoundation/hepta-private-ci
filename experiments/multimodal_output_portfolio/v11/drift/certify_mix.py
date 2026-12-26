"""Outward bounds for every 18-bit mixture request. No actor-level logs."""
from certify import np, Path, json, sys, observed, scales, bounds, M, F, classify, summarize
from mixture import D, LEVELS, generate


def form(matrix, z):
    # Multiplying the last two operands as int64 could overflow at 18 bits.
    # Matrix entries have magnitude <= 2*M. The first dot fits in 64 bits.
    assert int(abs(matrix).max()) <= 2*M and int(z.sum())==1<<18 and z.min()>=0
    value = sum(int(x)*int(y) for x,y in zip(matrix@z,z,strict=True))
    return F(value,M*(1<<36))


def inspect(law, target, exact, count):
    z = np.repeat(count.ravel(),16)
    assert z.dtype.kind=="i" and np.all(count.sum(1)==LEVELS) and z.min()>=0
    mask = z>0
    active = [p.reshape(4*D*16,-1)[mask] for p in law]
    lo,hi = bounds(active,target,exact)
    lb,ub = form(lo,z[mask]),form(hi,z[mask])
    assert lb<=ub
    labels = active[0].argmax(1)
    assert np.all(np.bincount(labels,weights=z[mask])==(1<<16))
    return classify(lb,ub,lo,hi,labels),lb,ub


def certify_mix(bags,both,lock):
    tr = bags[0]
    exact = scales(tr[2])
    actor = np.concatenate([b[0] for b in bags[2:]])
    y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    out = {}
    for key,plan in lock["rules"].items():
        if not plan["feasible"]:
            continue
        count = np.array(plan["counts"])
        seen = both[key]
        refs = seen[2]+seen[3]
        # The generators are shared across an actor's requests. Generate once.
        people, first, index = np.unique(actor,return_index=True,return_inverse=True)
        vals = generate(tr,seen[0],[refs[i] for i in first])
        rows = [inspect([t[j] for t in vals],[t[i] for t in y],exact,count)
                for i,j in enumerate(index)]
        out[key] = dict(all=summarize(rows,actor),reference=summarize(rows[:133],actor[:133]),
                        additional=summarize(rows[133:],actor[133:]))
    return out


if __name__ == "__main__":
    lock = json.loads(Path(sys.argv[3]).read_text())
    args = list(map(Path,sys.argv[1:3]))
    history = Path(sys.argv[4]) if len(sys.argv) == 5 else None
    bags, both, _, digest = observed(*args, history, lock["history"])
    assert lock["history"] == digest
    print(json.dumps(certify_mix(bags,both,lock), allow_nan=False))
