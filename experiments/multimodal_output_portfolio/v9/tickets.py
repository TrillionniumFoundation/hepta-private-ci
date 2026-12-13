"""Compile a four-way coupling to dyadic draws while preserving every code marginal."""
import coupling as c
from coupling import np,json,Path,m,sys


def allocate(v,bits):
    if not 8<=bits<=32 or v.shape!=(256,) or v.min()<0 or np.max(abs(c.EQ@v-c.RHS))>1.e-10:
        raise ValueError("invalid ticket request")
    total=1<<bits
    slots=np.floor(total*v).astype(np.int64)
    shortfall=int(total-slots.sum())
    assert 0<=shortfall<=256
    matrix=slots.reshape((4,)*4)
    missing=[]
    for j in range(4):
        counts=matrix.sum(axis=tuple(i for i in range(4) if i!=j))
        assert max(counts)<=total//4
        missing.append(np.repeat(np.arange(4),total//4-counts))
    assert all(len(s)==shortfall for s in missing)
    holes=np.ravel_multi_index(tuple(missing),(4,)*4)
    np.add.at(slots,holes,1)
    assert np.array_equal(c.EQ@slots,c.RHS*total)
    return slots


def select(counts,ticket):
    if int(ticket)!=ticket or not 0<=ticket<counts.sum():
        raise ValueError("ticket outside support")
    # One draw. It determines the common tuple for all four response functions.
    return int(np.searchsorted(np.cumsum(counts),ticket,side="right"))


def compile_law(v,h,level,bits):
    # Include the strictly feasible independent plan, representable from 8 bits.
    anchor=min([c.INDEP,c.SHARED],key=lambda p:p@h@p)
    for blend in [0.]+[2.**j for j in range(-32,1)]:
        counts=allocate((1.-blend)*v+blend*anchor,bits)
        z=counts/(1<<bits)
        if z@h@z<=level:
            break
    else:
        raise ArithmeticError("no feasible dyadic mixture")
    start=0
    for i,w in enumerate(counts):
        if w:
            assert select(counts,start)==i==select(counts,start+w-1)
            start+=w
    assert start==1<<bits
    return z,dict(blend=blend,variation=float(abs(z-v).sum()/2),mmd2=float(z@h@z),
                  support=int((z>0).sum()),sha=m.sha(counts.astype("<u8").tobytes()),
                  counts={str(i):int(v) for i,v in enumerate(counts) if v} if bits==16 else None)


def run(data):
    bags=[c.groups(q) for q in data[:3]]+[c.groups(data[3],data[2])]
    outs,scale=c.generate(bags[0],[x[1] for x in bags[1:]])
    totals={}
    off=0
    for key,(a,_,y,_) in zip(("dev","reference","two_phrases"),bags[1:]):
        stop=off+len(a)
        h,risk=c.evaluate([x[off:stop] for x in outs],y,scale)
        off=stop
        if key=="dev":
            gram=c.average(h,a).mean(0)
            v,proof=c.optimize(gram,c.average(risk,a).mean(0))
            tables={}
            totals.update(level=proof["level"],float_gap=proof["gap"],tables={})
            for bits in (8,12,16,24,32):
                tables[bits],totals["tables"][str(bits)]=compile_law(v,gram,proof["level"],bits)
        scores={}
        for bits,z in tables.items():
            d,t=c.score(a,h,risk,z).mean(0)
            scores[str(bits)]=[float(d),float(np.log(t)/m.ETA)]
        totals[key]=scores
    return totals


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps(run(data+[other[2]]),allow_nan=False))
