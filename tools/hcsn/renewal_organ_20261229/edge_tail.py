"""Finite alphabet certificate and local stress for a verified edge_v2 package."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["MKL_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
from pathlib import Path
from contextlib import contextmanager
from hashlib import sha256
from itertools import combinations
import argparse,json,sys,re
import numpy as np

Q,S=1<<24,1<<38
SEED=290662


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def lexical(root,n):
    # Templates come only from this release's own vocabulary. A zero token
    # separates entries and pads both halves to the same width.
    rng=np.random.default_rng(SEED)
    with np.load(root/"intent.npz",allow_pickle=False) as z:
        tokens=[str(w).split() for w in z["tokens"]]
    check(not any("0" in words for words in tokens) and
          all(re.findall("[a-z0-9]+"," ".join(v).lower())==v for v in tokens),"separator or token")
    def line(ix):
        return " ".join([s for i in ix for s in tokens[i]+["0"]])
    templates=[[i] for i in range(len(tokens))]+[list(range(len(tokens)))]
    # An actual lexical bag can include all nested n-grams of a phrase.
    def symbols(templates):
        raw=[]
        for start in range(0,len(templates),128):
            group=templates[start:start+128]
            strings=[line(v) for v in group]
            # Duplicate the event into both temporal halves for extraction.
            text=[v+" "+v for v in strings]
            x,_=tc.features(text,root)
            check(np.array_equal(x[:,0,:14],x[:,1,:14]),"event split")
            raw.extend((x[:,0,:14]*32).astype(int).tolist())
        return raw
    bank={(0,)*14:[]}
    for item,v in zip(templates,symbols(templates)):
        bank.setdefault(tuple(v),item)
    for _ in range(16):
        if len(bank)>=n:
            break
        templates=[rng.choice(len(tokens),size=int(rng.choice([2,3,4,5,8,12,16,24,48,72,144])),
                              replace=False).tolist() for _ in range(256)]
        for item,v in zip(templates,symbols(templates)):
            bank.setdefault(tuple(v),item)
    check(len(bank)>=n,"lexical diversity")
    vectors=np.asarray(list(bank)[:n])
    rows=[line(bank[tuple(v)]).split() for v in vectors]
    width=max(map(len,rows))
    # Fixed width plus an actual feature check makes arbitrary ordered pairs valid.
    events=[" ".join(row+["0"]*(width-len(row))) for row in rows]
    lines=[s+" "+events[(i+1)%n] for i,s in enumerate(events)]
    words,_=tc.features(lines,root)
    check(np.array_equal(32*words[:,0,:14],vectors) and
          np.array_equal(32*words[:,1,:14],np.roll(vectors,-1,axis=0)),"lexical reachability")
    return vectors,events,width


def stress():
    # Cover every level in each coordinate, complementary edges, and radix carries.
    bank={}
    def add(x):
        bank[tuple(int(v) for v in x)]=None
    for k in range(32):
        add([k]*14)
        for j in range(14):
            x=np.zeros(14,int); x[j]=k
            add(x)
    for i,j in combinations(range(14),2):
        x=np.zeros(14,int); x[[i,j]]=31
        add(x); add(31-x)
    for j in range(14):
        x=np.full(14,31); x[j]=0
        add(x)
    for group in cell.GROUPS:
        levels=32**len(group)
        for u in [0,1,30,31,32,33,1022,1023,1024,1025,levels//2-1,levels//2,levels-2,levels-1]:
            if u>=levels:
                continue
            x=np.zeros(14,int)
            for h,j in enumerate(group):
                x[j]=(u//32**(len(group)-1-h))%32
            add(x); add(31-x)
    rng=np.random.default_rng(SEED+1)
    for x in rng.integers(2,size=(128,14))*31:
        add(x)
    return np.array(list(bank))


@contextmanager
def exact_dot(report):
    # A float64 GEMM is used only after checking an integer Cauchy bound.
    orig=ep.contract
    cache={}
    def norm2(z):
        maximum=ep.maxabs(z)
        check(z.dtype==np.int64 and maximum*z.shape[1] < 1<<63,"norm1")
        check(maximum*int(np.abs(z).sum(axis=1).max())<1<<63,"norm2")
        return int(np.einsum("ik,ik->i",z,z,optimize=False).max())
    def run(a,w,shift):
        if w.shape!=(1024,1024):
            return orig(a,w,shift)
        if id(w) not in cache:
            cache[id(w)]=(w,w.astype(float),norm2(w))
        _,wf,n=cache[id(w)]
        check(ep.maxabs(a)*ep.maxabs(w)*1024<1<<62,"dot contract")
        square=norm2(a)*n
        report["max_norm_product_squared"]=max(report["max_norm_product_squared"],square)
        if square>=1<<106:
            report["fallbacks"]+=1
            return orig(a,w,shift)
        report["fast_calls"]+=1
        return (a.astype(float)@wf.T)/(1<<shift)
    try:
        ep.contract=run
        yield
    finally:
        ep.contract=orig


def encode(x,root,p):
    # Substitute only the already split first 14 symbols. Restore the parser immediately.
    orig=tc.features
    try:
        tc.features=lambda *a:(x.reshape(-1,2,14).astype("<f4")/32,np.arange(7))
        co,last,_,raw=cell.encode(range(2*len(x)),root,p)
    finally:
        tc.features=orig
    check(np.array_equal(32*raw,x),"input injection")
    return co,last


def compile_bank(bank,root,p):
    info=dict(fast_calls=0,fallbacks=0,max_norm_product_squared=0)
    parts=[]; hidden=[]
    for start in range(0,len(bank),80):
        x=np.repeat(bank[start:start+80,None,:],4,axis=1)
        with exact_dot(info):
            co,last=encode(x,root,p)
        parts.append(co); hidden.append(last)
    co=np.concatenate(parts,axis=1)
    last=np.vstack(hidden)
    check(co[1].max()==co[1].min()==0 and co.min()>=0 and
          (co[0]+co[2]<=S).all() and (co[3]+co[4]<=S).all(),"convexity")
    off=[]
    for step in range(4):
        inactive=np.arange(21)//7!=step
        off.append(co[:,:,step,:][:,:,inactive].reshape(5,-1))
    off=np.hstack(off)
    check((off==off[:,:1]).all(),"inactive coefficients vary")
    info["max_norm_product_squared"]=str(info["max_norm_product_squared"])
    info.update(inactive=off[:,0].tolist(),coeff_sha256=demo.digest(co),
                state_max=float(np.max(np.abs(last))))
    b=Q//2; r=0
    for j in range(4):
        b,r=np.divmod(co[0,:,j]*b+co[2,:,j]*Q+r,S)
    return b,last,co,info


def pack(x):
    return np.stack([sum(x[...,k]*32**(len(g)-1-i) for i,k in enumerate(g))
                     for g in cell.GROUPS],axis=-1)


def logseries(z):
    # log((1+z)/(1-z)); fixed power series, no library logarithm.
    check(abs(z).max()<.8,"series interval")
    value=np.zeros_like(z)
    u=z*z
    for j in reversed(range(96)):
        value=value*u+2./(2*j+1)
    return z*value


def invert(b):
    r=(b-.1875)/.3125
    check(r.min()>.3 and r.max()<1.1,"log interval")
    prob=(-4/3*logseries((r-1)/(r+1))-.2)/.95
    check(prob.min()>.11 and prob.max()<.89,"probability")
    return logseries(2*prob-1)


def bounds(x,b,last,p,ticks=0):
    # Rank-21 exact orthogonality allows independent enclosures for all suffixes.
    v=p["V"].astype(float)
    d=ep.grid(p["decoder"][:14],24)
    out=ep.grid(p["out"],22)
    gain=(out/v)[0,0]
    check((abs(v)==1/32).all() and np.array_equal(v.T@v,np.eye(21)) and
          (out==gain*v).all() and not (d@v).any(),"orthogonality")
    alpha=24**-.5
    check(np.abs(last).max()<=8 and abs(out).max()<=53 and abs(p["bias"]).max()<1 and
          b.min()>Q/4 and b.max()<Q/2,"latent envelope")
    # y <= 8 + alpha*(21*.375*53+1) < 94. Include grid, binary64 and dot errors.
    gain=3*alpha*gain/1024
    centered=.375+gain*(b/Q-.375)
    left=last+alpha*p["bias"].astype(float)
    leaks=left@v/1024
    slack=2.**-28+gain*ticks/Q
    check(b.min()-ticks>Q/4 and b.max()+ticks<Q/2,"perturbed envelope")
    lo=centered+leaks.min(0)-slack
    hi=centered+leaks.max(0)+slack
    low=invert(hi).reshape(-1,3,7)-1.e-8
    high=invert(lo).reshape(-1,3,7)+1.e-8
    midpoint=(low+high)*.5
    radius=(high-low)*.5
    ref_min=low[:,:,5:6]-high[:,:,6:]
    check(ref_min.min()>.5,"small denominator")
    levels=cell.COUNTS
    a=2*pack(x)[:,None,:]/levels-1
    center=midpoint[:,:,:5]-a*midpoint[:,:,5:6]+(a-1)*midpoint[:,:,6:]
    width=radius[:,:,:5]+abs(a)*radius[:,:,5:6]+(1-a)*radius[:,:,6:]
    error=levels*(abs(center)+width+1e-10)/(2*ref_min)+1e-8
    current=abs(32*(left@d.T)-x)
    current+=32*abs(d).sum(axis=1)*2.**-24+1e-7
    return error,current,leaks


def read(y,p):
    z=.375+cell.project(y,p["V"].T)/1024
    logits=invert(z).reshape(-1,3,7)
    diff=logits[:,:,:6]-logits[:,:,6:]
    before=(.5+diff[:,:,:5]/(2*diff[:,:,5:]))*cell.COUNTS
    now=32*cell.project(y,p["decoder"][:14])
    return before,now


def checkpoint(boundary):
    # Fixed grid and offset, no codebook. Only the 21 terminal boundary values.
    check(len(boundary)==21 and boundary.dtype==np.int64,"boundary dtype")
    j=(boundary+2)//4-(5<<18)
    check(j.min()>=0 and j.max()<1<<19,"terminal range")
    return sum(int(u)<<(19*i) for i,u in enumerate(j)).to_bytes(50,"little")


def replay(data):
    v=int.from_bytes(data,"little")
    check(len(data)==50 and v<1<<399,"terminal format")
    return np.array([4*((5<<18)+((v>>(19*i))&((1<<19)-1))) for i in range(21)],dtype=np.int64)


# Optional role-specific envelope, chosen retrospectively from the tested bank.
# Reject values outside it instead of silently clipping.
ROLES=([(5650000,300000)]*5+[(5650000,30000),(6302500,250)])*3


def role_checkpoint(boundary):
    check(len(boundary)==21 and boundary.dtype==np.int64,"boundary dtype")
    code=0
    for x,(base,count) in zip(boundary,ROLES):
        index=(int(x)-base)//5
        check(0<=index<count,"outside fitted envelope")
        code=count*code+index
    return code.to_bytes(43,"little")


def role_replay(blob):
    check(len(blob)==43,"role size")
    code=int.from_bytes(blob,"little")
    digits=[]
    for base,count in ROLES[::-1]:
        code,i=divmod(code,count)
        digits.append(base+5*i+2)
    check(code==0,"noncanonical role payload")
    return np.array(digits[::-1],dtype=np.int64)


def validate(bank,b,last,co,p,root,subset,templates,native,err):
    # Choose the largest bound in each group. Pick the suffix maximizing
    # that word's predicted error, then recompute without the fast body.
    rng=np.random.default_rng(SEED+2)
    requests=[]
    v=p["V"].astype(float)
    leaks=(last[subset]+24**-.5*p["bias"].astype(float))@v/1024
    gain=3*24**-.5*float(p["out"][0,0])/v[0,0]/1024
    for step in range(3):
        for word in range(5):
            i=err[:,step,word].argmax()
            group=slice(7*step,7*step+7)
            z=.375+gain*(b[subset[i],group]/Q-.375)+leaks[:,group]
            t=invert(z)
            q=(.5+(t[:,word]-t[:,6])/(2*(t[:,5]-t[:,6])))*cell.COUNTS[word]
            ids=rng.integers(len(subset),size=4)
            ids[step]=i
            ids[3]=abs(q-pack(bank[subset[i]])[word]).argmax()
            requests.append(ids)
    requests.extend(rng.integers(len(subset),size=(5,4)))
    local=np.asarray(requests)
    idx=subset[local]
    x=bank[idx]
    if templates is not None:
        lines=[templates[i]+" "+templates[j] for i,j in local.reshape(-1,2)]
        probe,hidden,_,raw=cell.encode(lines,root,p)
        check(np.array_equal(32*raw,x),"actual tokenization")
    else:
        probe,hidden=encode(x,root,p)
    expected=np.stack([co[:,idx[:,k],k] for k in range(4)],axis=2)
    check(np.array_equal(expected,probe) and np.array_equal(last[idx[:,3]],hidden),"exact fast body")
    engines=[cell.h.CarryAssembly()]
    if native:
        engines.append(cell.h.CarryNative(native))
    boundary=np.hstack([b[idx[:,j],7*j:7*j+7] for j in range(3)])
    for eng in engines:
        states=demo.process(eng,probe)
        check(np.array_equal(states[:,-1,:,0],boundary),"HIA independence")
    y=cell.latent(hidden,boundary/Q,p)
    decoded=cell.decode(y,p)
    check(np.array_equal(decoded,x),"counterexample on stock path")
    before,now=read(y,p)
    ae=abs(before-pack(x[:,:3]))
    current=abs(now-x[:,3])
    check(ae.max()<.5 and current.max()<.5 and
          all((ae[:,j]<=err[local[:,j],j]).all() for j in range(3)),"certified decoder")
    stored=np.stack([replay(checkpoint(row)) for row in boundary])
    reread=cell.decode(cell.latent(hidden,stored/Q,p),p)
    check(np.array_equal(reread,x) and abs(stored-boundary).max()<=2,"terminal compression")
    role=np.stack([role_replay(role_checkpoint(row)) for row in boundary])
    check(np.array_equal(cell.decode(cell.latent(hidden,role/Q,p),p),x) and
          abs(role-boundary).max()<=2,"role terminal compression")
    # A perturbation control: modify a single boundary word only after the actual run.
    controls={}
    for delta in (1,2,4,8,16,32,64):
        shifted=boundary.copy()
        shifted[:,0]+=delta
        prev,curr=read(cell.latent(hidden,shifted/Q,p),p)
        controls[str(delta)]=dict(historical_misses=int((np.rint(prev)!=pack(x[:,:3])).any((1,2)).sum()),
                                 now_misses=int((np.rint(curr)!=x[:,3]).any(1).sum()))
    # Perturb the first word, reference and phase, with all eight possible signs.
    adversarial={}
    for delta in (2,3,4,5,6,7,8):
        failed=np.zeros(len(x),bool)
        for bits in range(8):
            shifted=boundary.copy()
            for k,col in enumerate((0,5,6)):
                shifted[:,col]+=delta*(1 if (bits>>k)&1 else -1)
            prev,curr=read(cell.latent(hidden,shifted/Q,p),p)
            failed|=(np.rint(prev)!=pack(x[:,:3])).any((1,2))
        adversarial[str(delta)]=int(failed.sum())
    return dict(orders=len(x),symbols=x.size,real_tokenizer=templates is not None,
                role_exact_symbols=True,role_changed=int(np.sum(role!=boundary)),
                stored_exact_symbols=True,stored_changed=int(np.sum(stored!=boundary)),
                triple_perturbation_orders_missed=adversarial,
                stock_exact=True,peak_observed_code=float(ae.max()),peak_observed_final=float(current.max()),
                hia_calls={e.backend:e.calls for e in engines},control_q24_ticks=controls,
                prediction_sha256=demo.digest(decoded))


def lexical_corners(bank,lex,events,width,root):
    # Include additional {0,31}^14 tests only if we can construct their text.
    with np.load(root/"intent.npz",allow_pickle=False) as data:
        words=[tuple(str(w).split()) for w in data["tokens"]]
        w=data["weights"].astype(int)
    ids={t:i for i,t in enumerate(words)}
    nested=[sorted({ids[t[i:j]] for i in range(len(t)) for j in range(i+1,len(t)+1)
                    if t[i:j] in ids}) for t in words]
    effects=np.stack([w[bag].sum(0)>0 for bag in nested])
    available={tuple(v):s for v,s in zip(lex,events)}
    for v in bank:
        if (v%31).any() or tuple(v) in available:
            continue
        allowed=~effects[:,v==0].any(1)
        active=sorted({x for j in np.flatnonzero(allowed) for x in nested[j]})
        if np.array_equal(np.minimum(31,w[active].sum(0)),v):
            text=[s for j in active for s in (*words[j],"0")]
            check(len(text)<=width,"lexical corner")
            available[tuple(v)]=" ".join(text+["0"]*(width-len(text)))
    vectors=np.asarray(list(available))
    events=list(available.values())
    for start in range(0,len(events),64):
        idx=np.arange(start,min(start+64,len(events)))
        lines=[events[j]+" "+events[(j+1)%len(events)] for j in idx]
        actual,_=tc.features(lines,root)
        check(np.array_equal(actual[:,0,:14]*32,vectors[idx]) and
              np.array_equal(actual[:,1,:14]*32,vectors[(idx+1)%len(events)]),"corner parser")
    return vectors,events


def witness(lex,templates,root,p,native):
    # Selected after inspecting error bounds. All four rows have actual lexical templates.
    target=np.zeros((1,4,14),int)
    target[:,1]=31; target[:,1,[10,11]]=0
    target[:,3]=31; target[:,3,[2,13]]=0
    lut={tuple(v):s for v,s in zip(lex,templates)}
    events=[lut[tuple(row)] for row in target[0]]
    lines=[events[0]+" "+events[1],events[2]+" "+events[3]]
    co,last,_,raw=cell.encode(lines,root,p)
    check(np.array_equal(32*raw,target),"witness reachability")
    tables=[demo.process(cell.h.CarryAssembly(),co)]
    if native:
        tables.append(demo.process(cell.h.CarryNative(native),co))
    check(np.array_equal(tables[0],tables[-1]),"native witness")
    b=tables[0][:,-1,:,0]
    trace=[]
    for k in range(4):
        shifted=b.copy()
        shifted[:,[9,12]]+=k; shifted[:,13]-=k
        y=cell.latent(last,shifted/Q,p)
        got=cell.decode(y,p)
        u,_=read(y,p)
        expected=target.copy()
        if k==3:
            expected[0,1,5]=30
        check(np.array_equal(got,expected) and np.rint(u[0,1,2])==pack(expected)[0,1,2],"radius witness")
        trace.append(dict(ticks=k,code=float(u[0,1,2]),symbol=int(got[0,1,5])))
    return dict(lexical=True,unperturbed_exact=True,rows=target[0].tolist(),
                plus=[9,12],minus=[13],expected_code=1023,trace=trace,
                hia_calls_per_engine=12,engines=len(tables))


def main():
    global demo,ep,tc,cell
    ap=argparse.ArgumentParser()
    ap.add_argument("package",type=Path)
    ap.add_argument("--native",type=Path)
    args=ap.parse_args()
    root=args.package.resolve()
    sys.path.insert(0,str(root))
    import edge_demo as demo,edge_precision as ep,terminal_cpu as tc
    cell=demo.cell
    demo.verify()
    with np.load(root/"stable_clock.npz",allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    lex,templates,width=lexical(root,512)
    bank=np.unique(np.vstack((lex,stress())),axis=0)
    lex,templates=lexical_corners(bank,lex,templates,width,root)
    b,last,co,info=compile_bank(bank,root,p)
    indices={tuple(v):i for i,v in enumerate(bank)}
    ix=np.array([indices[tuple(v)] for v in lex])
    out=dict(seed=SEED,manifest=sha256((root/"SHA256SUMS").read_bytes()).hexdigest(),
             numpy=np.__version__,body=info,lexical_half_width=width)
    for label,idx,strings in (("lexical",ix,templates),("union",np.arange(len(bank)),None)):
        e,c,l=bounds(bank[idx],b[idx],last[idx],p)
        check(e.max()<.5 and c.max()<.5,"not certified")
        result=dict(events=len(idx),orders=len(idx)**4,bank_sha256=demo.digest(bank[idx]),
            peak_code_bound=float(e.max()),phase_peaks=e.max((0,2)).tolist(),peak_final_bound=float(c.max()),
            peak_leak=float(abs(l).max()))
        result["all_b_perturbed"]={str(t):float(bounds(bank[idx],b[idx],last[idx],p,t)[0].max())
                                    for t in (1,2,3,4,8)}
        quant=np.stack([replay(checkpoint(row)) for row in b[idx]])
        check(abs(quant-b[idx]).max()<=2,"quantization radius")
        check(result["all_b_perturbed"]["2"]<.5,"no 2-tick certificate")
        result["terminal_50bytes"]=dict(changed=int(np.sum(quant!=b[idx])),
             peak_perturbation=int(abs(quant-b[idx]).max()),bits=399)
        tight=np.stack([role_replay(role_checkpoint(row)) for row in b[idx]])
        check(abs(tight-b[idx]).max()<=2,"role quantization radius")
        result["terminal_43bytes"]=dict(changed=int(np.sum(tight!=b[idx])),
             peak_perturbation=int(abs(tight-b[idx]).max()),bits=((300000**5*30000*250)**3-1).bit_length())
        result["sample"]=validate(bank,b,last,co,p,root,idx,strings,args.native,e)
        out[label]=result
    out["witness"]=witness(lex,templates,root,p,args.native)
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
