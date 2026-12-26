"""Check ambiguity of the 32 higher-precision probes. No new output used to select a model."""
from refine import *

def verify(kind,i):
    seed=42835173+4867*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    tr,roots,later,_=data(seed+19)
    x=tr[0]
    ref=net(p,x).astype(np.float32)
    _,boxes,count=quantized.candidates(q,x,ref)
    if count==1:
        return
    candidates=[]
    k,ix=loc[0]
    delta=int(np.rint((p[k][ix]-q[k][ix])*quantized.S))
    assert any(name==k and idx==ix and lo<=delta<=hi for name,idx,lo,hi in boxes)
    for name,idx,lo,hi in boxes:
        for step in (lo,hi,(lo+hi)//2):
            if name==k and idx==ix and step==delta:
                continue
            alt,_=apply(q,(name,idx,float(q[name][idx]+step/quantized.S)))
            if np.array_equal(net(alt,x).astype(np.float32),ref):
                candidates.append(alt)
    pool=np.vstack((roots[0][32:],later[0][32:]))
    witnessed=bool(candidates)
    disjoint=np.max(np.abs(net(p,pool)-net(candidates[0],pool))) if witnessed else 0.
    alternative=candidates[0]
    original_gap=np.max(np.abs(net(p,x)-net(alternative,x)))
    extra=int(choose(q,pool,boxes,np.float32))
    # Separate diagnostic with a new state, not an upgrade of a previously measured row.
    extended=np.vstack([x,pool[extra]])
    y=net(p,extended).astype(np.float32)
    new,n=quantized.solve(q,extended,y)
    solved,key=apply(q,new)
    alias=False
    for name,idx,lo,hi in boxes:
        if k=='b1' and name=='w1' and idx[0]==ix[0] and lo==hi:
            alias=bool(np.all(x[:,idx[1]]*lo==delta))
    return dict(kind=kind,trial=i,witness=witnessed,candidate_count=count,
          first_layer_constant_alias=alias,old_inputs_FP64_gap=float(original_gap),
          additional_state_max_diff=float(disjoint),active_extra_index=extra,
          new_candidate_count=n,extra_state_recovered=bool(key in loc and
          max(float(abs(solved[m]-p[m]).max()) for m in KEYS)<=1.e-9))
def one_case(arg):
    return verify(*arg)
if __name__=='__main__':
    import multiprocessing as mp
    with mp.get_context('fork').Pool(3) as pool:
        rows=[r for r in pool.map(one_case,[(k,i) for k in KEYS for i in range(16)]) if r]
    print(json.dumps(rows,indent=2))
