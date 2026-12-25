"""Compare full-row answers to deterministic shrinkage and random aligned controls."""
from full import order,issue,Path,HERE,Circuit,inspect,Engine,law,np,json,sys,hashlib
from prompts import norm
from tempfile import TemporaryDirectory
from program import quality

def choose(c,name,reply):
    assert type(reply) is list and len(reply)==7
    assert all(len(t)==2 and all(type(x) is int for x in t) and 0<=t[0]<768 and abs(t[1])<=1000 for t in reply)
    f=order(name)
    s=np.array([f[i] for i,_ in reply])
    assert len(set(s))==7
    a=np.array([i for _,i in reply],float)/1000
    return s[np.argsort(s)],a[np.argsort(s)].astype('<f4')
def study(root,objects):
    engine=Engine(objects)
    c=Circuit(root)
    db=law.load(root/'R13/control/sample.npz')
    with TemporaryDirectory() as td:
        assert issue(root,Path(td))==json.loads((HERE/'fullpins.json').read_text())
    src=json.loads((HERE/'fullreplies.json').read_text())
    assert set(src)=={'full','reordered'}
    w=c.a.w-c.p
    ix=np.sort(np.argsort(-abs(w),kind='stable')[:7])
    normed=lambda t: (-t*np.sqrt(.835)/norm(t)).astype('<f4')
    arms={}
    for name,reply in src.items():
        s,a=choose(c,name,reply)
        arms[name]=(s,a)
        arms[name+'_radial']=(s,normed(w[s]))
    arms['B_only']=(np.array([],dtype=int),np.array([],dtype='<f4'))
    mask=np.all(c.a.Hcur[c.fit]==0,axis=(0,1))
    active=np.flatnonzero(~mask)
    j=active[np.argsort(-abs(w[active]),kind='stable')[:7]]
    j.sort()
    arms['top_W_active']=(j,normed(w[j]))
    h=c.a.Hcur[c.fit]
    amp=np.sqrt(np.mean((h-h.mean(1,keepdims=True))**2,axis=(0,1)))
    for name,vector in [('amp',amp),('diag',np.abs(w)*amp**2)]:
        j=np.sort(np.argsort(-vector,kind='stable')[:7])
        arms[name]=(j,normed(np.sign(w[j])*vector[j]))
    arms['top_W']=(ix,normed(w[ix]))
    iy=np.sort(np.argsort(-abs(c.g),kind='stable')[:7])
    arms['top_G']=(iy,normed(c.g[iy]))
    scores={}
    support=lambda s: hashlib.sha256(s.astype('<i8').tobytes()).hexdigest()
    for name,(s,x) in arms.items():
        scores[name]=dict(zero_all=int(np.all(c.a.Hcur[:,:,s]==0,axis=(0,1)).sum()),support_sha=support(s),overlap_W=len(np.intersect1d(ix,s)),
             overlap_G=len(np.intersect1d(iy,s)),result=inspect(c,db,engine,s,x))
    for tag in ('full','reordered','top_W'):
        a,b=scores[tag],scores['B_only']
        assert a['zero_all']==7 and a['overlap_W']==7 and a['overlap_G']==0
        for key in ('fit','dev','test','control','changed','protected_margin'):
            assert a['result'][key]==b['result'][key]
    assert scores['full']['result']['sha']==scores['reordered']['result']['sha']
    # An unselected distribution on random supports. Score directly from
    # factor math, then compare its first two feasible trials with actual writes.
    rng=np.random.default_rng(329817)
    random=[]
    b=float(np.float32(.05))
    for i in range(512):
        s=np.sort(rng.choice(768,size=7,replace=False))
        x=normed(w[s])
        u=c.A.copy()
        u[s]=x
        row=b*u-c.p
        if norm(row)>.0486 or np.hypot(norm(u-c.A),b-c.B)>1: continue
        z=c.a.Hcur@(c.a.w+row)+c.a.bias
        q=quality(c.a,z,c.tst)
        if len(random)<2:
            check=inspect(c,db,engine,s,x)
            assert check['test']==q
        random.append([q['nll'],q['pair'],int(c.delta+c.D@row<0),int((c.a.z0.argmax(1)!=z.argmax(1)).sum())])
    assert len(random)>1
    assert engine.forwards==engine.inverses
    data=np.asarray(random)
    return dict(scores=scores,random=dict(attempts=512,feasible=len(data),median=np.median(data,0).tolist(),
          min=data.min(0).tolist(),max=data.max(0).tolist(),guard_failure=int(data[:,2].sum()),
          better_pair_than_constant=int((data[:,1]<np.log(2)).sum())),writes=engine.forwards,inverses=engine.inverses)
if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(study(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
