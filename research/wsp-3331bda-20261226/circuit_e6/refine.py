from active import *
from collections import Counter

def fit_mixed(q,x,teacher,mode,rand):
    if mode=='all32':
        proposal,n=quantized.solve(q,x,teacher(x,np.float32))
        return proposal,n,32,0
    low=teacher(x,np.float16)
    extra=[]
    order=list(rand if mode=='random' else range(len(x)))
    for _ in range(2 if mode!='none' else 0):
        _,boxes,number=quantized.candidates(q,x,low,extra)
        if number<=1:
            break
        i=0 if mode=='random' else choose(q,x[order],boxes,np.float32)
        ix=order.pop(i)
        extra.append((ix,teacher(x[ix:ix+1],np.float32)[0]))
    proposal,n=quantized.solve(q,x,low,extra)
    return proposal,n,len(extra),len(low)

def experiment(index):
    i,kind=index
    seed=42835173+4867*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    tr,roots,later,_=data(seed+19)
    x=tr[0]
    hold=np.vstack((roots[0][:32],later[0][:32]))
    assert len(hold)==64 and not set(map(tuple,x)) & set(map(tuple,hold))
    rand=rng.permutation(32).tolist()
    records=[]
    for mode in ('none','random','active','all32'):
        meter=Counter()
        def teacher(input_rows,dtype):
            meter[dtype.__name__]+=len(input_rows)
            return net(p,input_rows).astype(dtype)
        start=time.process_time_ns()
        proposal,n,expensive,cheap=fit_mixed(q,x,teacher,mode,rand)
        t=(time.process_time_ns()-start)/1.e6
        assert meter['float16']==cheap and meter['float32']==expensive
        assert mode=='all32' or expensive<=2
        repaired,key=apply(q,proposal)
        approval=(key is not None and np.array_equal(net(repaired,hold).astype(np.float16),net(p,hold).astype(np.float16)))
        right=max(float(abs(p[k]-repaired[k]).max()) for k in KEYS)<=1.e-9
        records.append((kind if kind not in KEYS else 'single',mode,dict(
            n=1,fp16=cheap,fp32=expensive,bytes=8*cheap+16*expensive,generated=int(key is not None),
            approved=int(approval),recovered=int(approval and right),bad=int(approval and not right),
            ambiguous=int(n>1),no_candidate=int(n==0),cpu_ms=t,checked=int(key is not None)*64)))
    return records
if __name__=='__main__':
    import multiprocessing as mp
    out={}
    with mp.get_context('fork').Pool(3) as pool:
        for records in pool.imap(experiment,[(i,k) for i in range(16) for k in CLASSES]):
            for group,mode,row in records:
                out.setdefault(group,{}).setdefault(mode,Counter()).update(row)
    print(json.dumps(dict(seed=42835173,results=out),indent=2))
