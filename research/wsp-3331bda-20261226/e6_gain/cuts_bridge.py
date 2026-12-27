"""Native HIA derivation from F64 hidden words and outward-rounded scalar inputs."""
from close_fours import *
sys.path.insert(0,str(Path('support_cut').resolve()))
from support import Engine as Deriver
PIN2='60a28346fc53406cda9bcfbd0cefe3e1833b1d4363445f0e46dbec228359cd20'
MASK2='3839603af7fca5f11dad5980b08067419f0426f5b2c93b1db8e9f21cc66c4fed'
BOOT={"support.py":"cc345faa8b2cbef71c8f288da5dfb230fd3e7e3e04750a224b8fbf7ff9b6dfb4","spemit.py":"b701d18b49f7f4e3bda59450e169bd429fcd23f596304dd8f1e531bb56515a1a","spbuild.py":"63bbc0047fdccd2479c8795c405bed92f2ae83f2e9cda015fc8826697e3b3258","support.hia":"2ce9abf2edf447a5fe6e4beedaeadb13514bc9e706b25fe17bcf4ae560d2ab1b","sources.json":"b64ec02f52d561aabbcebe99032ae811546dc03124211b8ef23fad51e4b1e06f","hia.json":"66740f16b9af0e8f278454633e9e160816b63585c5c2bb0d57c3f036e9ba87b2"}
def main(base,root,out):
    f=Frozen(base)
    w=WorldBank(f)
    for n,h in BOOT.items():bind(Path('support_cut')/n,h)
    engine,ref,examples=reopen(f,w,root,out)
    b,A,r,t,loc,mask,new=costs(f)
    xs=np.frombuffer((root/'cuts.bin').read_bytes(),dtype='<f8').reshape(-1,len(r))
    witnesses=[{int(i):round(float(d[i])*2**54) for i in np.flatnonzero(d>0)} for d in xs]
    for line in (out/'events.jsonl').read_bytes().splitlines():
        mode,seq,x,n=json.loads(line)
        if mode=='cut':witnesses.append({int(i):a for i,a in x.items()})
    assert len(ref)==len(witnesses)==1350
    U=2**128
    assert max(v.denominator for row in f.h for v in row)==1<<74
    assert all(v==F(float(v)) for row in f.h for v in row)
    comparisons=[]
    t=time.process_time_ns()
    for i,c in loc:
        i,c=int(i),int(c)
        k=upp(f,i,c,F(1),F(1),F(1,2**36))[0]
        comparisons.append((i,int(f.A[i]),c,math.ceil(k*U)))
        assert w.kept[i] and -1024<=k<=1024
    rem=1-f.squares[1]
    assert rem>=F(1,256)
    a=Deriver(expected_binary=PIN2)
    p=a.prepare(f.H,comparisons,mask.tolist(),math.ceil(rem*U))
    setup=(time.process_time_ns()-t)/1.e6
    t=time.process_time_ns()
    rows,meta=p.batch(witnesses)
    elapsed=(time.process_time_ns()-t)/1.e6
    assert meta['nonempty']==1350
    counts=Counter()
    for (q,h),(values,rhs) in zip(ref,rows,strict=True):
        assert q==values and 0<=h-rhs<=1
        counts[h-rhs]+=1
    print(meta,counts,elapsed,flush=True)
    # Global coverage after conservative conversion, in a different cyclic grouping.
    t=time.process_time_ns()
    left=None
    blocks=[]
    for i in range(4):
        rec,z=engine.prepare(rows[i::4]).enumerate()
        rec.pop('example')
        blocks.append(rec)
        v=int.from_bytes(z,'little')
        left=v if left is None else left&v
    tm=(time.process_time_ns()-t)/1.e6
    assert left.bit_count()==82 and all((left>>rank(*s))&1 for s in examples)
    assert sha(left.to_bytes(len(z),'little'))==MASK2
    info=dict(lib=PIN2,mask=MASK2,meta=meta,covered=math.comb(101,4)-82,remaining=82,
      comparisons=len(comparisons),states=len(f.h),scalar_words=len(f.h)*49,
      coefficient_matches=len(rows)*101,threshold_drop=counts,blocks=blocks,
      setup_ms=setup,derive_ms=elapsed,quad_ms=tm,source=sha(Path(__file__).read_bytes()),
      rounding=rounding(f),active=False)
    print(dump(out/'cuts_bridge.json',info))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
