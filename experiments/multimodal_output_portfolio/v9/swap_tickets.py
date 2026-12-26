"""Repair counts by exchanging coordinates and preserving all four marginal tables."""
import tickets as t
from tickets import c,np,sys,json,m,Path

# Swapping a subset or its complement produces the same unordered pair.
MASKS=np.array([sum(3*4**j for j in range(3) if k>>j&1) for k in range(1,8)])


def improve(v,h,risk,level,bits):
    total=1<<bits
    z=t.allocate(v,bits)
    history=[]
    for step in range(65):
        prob=z/total
        dist=float(prob@h@prob)
        value=float(risk@prob)
        history.append((dist,value))
        if step==64:
            break
        occ=np.flatnonzero(z)
        ii,jj=np.triu_indices(len(occ),1)
        i,j=occ[ii],occ[jj]
        swap=(i[:,None]^j[:,None])&MASKS
        a=(i[:,None]^swap).ravel()
        b=(j[:,None]^swap).ravel()
        i=np.repeat(i,7)
        j=np.repeat(j,7)
        valid=(a!=i)&(a!=j)
        i,j,a,b=(q[valid] for q in (i,j,a,b))
        if not len(i):
            break
        row=h@prob
        ds=2*(row[a]+row[b]-row[i]-row[j])/total
        ds+=(h[a,a]+h[b,b]+h[i,i]+h[j,j]+2*(h[a,b]+h[i,j]-h[a,i]-h[b,i]-h[a,j]-h[b,j]))/total**2
        dv=(risk[a]+risk[b]-risk[i]-risk[j])/total
        ok=np.flatnonzero(dist+ds<=level-1.e-14)
        if len(ok):
            q=ok[dv[ok].argmin()]
            if dist<=level and dv[q]>=-1.e-14:
                break
        else:
            q=ds.argmin()
            if ds[q]>=-1.e-14 or dist<=level:
                break
        z[i[q]]-=1
        z[j[q]]-=1
        z[a[q]]+=1
        z[b[q]]+=1
        assert int(z.min())>=0 and np.array_equal(c.EQ@z,total*c.RHS)
        assert abs((z/total)@h@(z/total)-dist-ds[q])<1.e-12
    best,history0=t.compile_law(v,h,level,bits)
    replaced=dist>level or float(best@risk)<value
    if replaced:
        z=(best*total).astype(np.int64)
    assert np.array_equal(c.EQ@z,total*c.RHS)
    return z/total,dict(swaps=len(history)-1,initial_h=history[0][0],fallback=replaced,
                  counts={str(i):int(u) for i,u in enumerate(z) if u},
                  tv=float(abs(z/total-v).sum()/2),sha=m.sha(z.astype("<u8").tobytes()))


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
            cost=c.average(risk,a).mean(0)
            v,proof=c.optimize(gram,cost)
            tables={}
            level=proof["level"]
            totals.update(level=level,tables={})
            for bits in (8,12,16,24,32):
                u,detail=improve(v,gram,cost,level,bits)
                assert u@gram@u<=level
                detail.update(gap=float((u-v)@cost+proof["gap"]))
                tables[bits]=u
                totals["tables"][str(bits)]=detail
        scores={}
        for bits,z in tables.items():
            d,u=c.score(a,h,risk,z).mean(0)
            scores[str(bits)]=[float(d),float(np.log(u)/m.ETA)]
        totals[key]=scores
    return totals


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps(run(data+[other[2]]),allow_nan=False))
