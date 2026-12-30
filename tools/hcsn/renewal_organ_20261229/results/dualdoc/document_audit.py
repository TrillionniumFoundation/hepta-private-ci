"""Cross-check HIA against independent FP32 operations and explicit ages."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from document_hia import *
from span_dual import one,advance,edit,ZERO
import time
def audit(fn,width=1024):
    mats=maps(width);engine=Dual(mats,fn)
    table=np.ascontiguousarray(mats,dtype=np.float32).T.copy()
    # Monotonic box and every possible exponent in every intermediate operation.
    low=(np.float32(.125),np.float32(.25));top=(BOX,BOX)
    for output in [one(low,mats),one(top,mats)]:
        assert output[0].min()>=.125 and output[1].min()>=.25
        assert output[0].max()<=BOX and output[1].max()<=BOX
    assert int(float(BOX)*Q)==2149631232
    terms=[min(mats[0])*.125,min(mats[1][2:])*.25,min(mats[3])*.25]
    assert min(terms)>=2**-7 and max(mats[1][:2])*BOX<2**-31
    assert np.min(mats[0])*.125>=2**-5
    assert np.all(table>=0)and np.max(table)<1
    assert np.all(table[:,0]+table[:,1]+table[:,2]<1.002) and np.max(table[:,3]+table[:,4])<1.002
    points=[low,top,(np.float32(.1875),np.float32(1)),(np.float32(.5),np.float32(.5))]
    t0=time.monotonic_ns()
    matches=0
    for state in points:
        a,c=one(state,mats)
        assert a.dtype==c.dtype==np.dtype('f4')
        for j in range(len(table)):
            engine.state=state;engine.tick(j)
            assert engine.state==(a[j],c[j]),(width,j)
            matches+=1
    rng=np.random.default_rng(985915)
    s=(np.float32(.5),np.float32(.5))
    engine.state=s
    indices=list(map(int,rng.integers(0,len(table),size=10000)))
    for j in indices:
        s=one(s,table[j]);engine.tick(j)
        assert s==engine.state
    engine.reset()
    point=ZERO;initial=engine.microsteps
    seq=rng.integers((0,0,0,0),(11,3,17,6),size=(1024,4))
    seq[::49,0]=100000
    for gap,op,value,deny in seq.tolist():
        point=advance(point,gap)
        if op and not deny:point=edit(point,op-1,value)
        res=engine.operate(gap,op-1 if op else None,value,bool(deny))
        assert point==res
    negatives=0
    for card,state in [(b'xx',(Q//2,)*2),(struct.pack('<Q',17698),(Q//2,)*2),
                       (struct.pack('<Q',0),(Q//2,Q//8)),(struct.pack('<Q',1),(Q*2,Q))]:
        out=(C.c_uint64*2)(*state)
        assert fn(card,len(card),engine.bank,len(engine.bank),out,16)==1 and tuple(out)==state
        negatives+=1
    return dict(width=width,weights=digest(engine.bank),q31_bytes=len(engine.bank),codebook=len(table),
         one_step_per_corner=matches,stream_fp32= len(indices),abstract_clock_checks=len(seq),negative=negatives,
         preserved=engine.microsteps-initial,min_kept_product=float(min(terms)),
         greatest_ignored_rhs=float(max(mats[1][:2])*BOX),cpu_wall_seconds=(time.monotonic_ns()-t0)/1e9)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=ROOT)as d:
        p=Path(d);comp=build(program(),'dual',sys.argv[1],p);f=function(p/'dual.so','dual')
        report=dict(source=comp,tests=[audit(f,n)for n in (1024,2048,2560)])
        print(json.dumps(report,sort_keys=True))
