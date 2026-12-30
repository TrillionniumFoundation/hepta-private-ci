"""Analytic second-layer gate population. All coefficients fixed without data."""
import os,sys,json,time,itertools
from pathlib import Path
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stem_precise as d
from stem_precise import check,np,torch,N,design,im,save_load

K=81
C=10
M=C*K
A=64.
OFFSET=N+1
# Older stem rows 0..119, normalization anchor 120, class reads 121..130.
def hand_image():
    outlines=design.silhouettes().reshape(C,28,28)
    y,x=np.indices((28,28),dtype=float)
    pad=outlines.min((1,2))[:,None,None]
    def moved(sx,sy,dx,dy):
        u=(x-13.5-dx)/sx+13.5
        v=(y-13.5-dy)/sy+13.5
        x0=np.floor(u).astype(int)
        y0=np.floor(v).astype(int)
        def at(i,j):
            return np.where((i>=0)&(i<28)&(j>=0)&(j<28),
                outlines[:,i.clip(0,27),j.clip(0,27)],pad)
        p=u-x0
        q=v-y0
        a=(1-p)*at(y0,x0)+p*at(y0,x0+1)
        b=(1-p)*at(y0+1,x0)+p*at(y0+1,x0+1)
        t=((1-q)*a+q*b).reshape(C,-1)@im.A.T
        t[:,0]=0
        return design.unit(t)
    lattice=itertools.product((.84,1.,1.16),(.84,1.,1.16),(-1.5,0.,1.5),(-2.,0.,2.))
    q=np.stack([moved(*spec) for spec in lattice],axis=1)
    w=np.zeros((C,K,N))
    w[:,:,:64]=32*q
    return w,np.full((C,K),-35.)

def hand_speech():
    # Length, frication, brightness and loudness gains vary independently.
    def voice(length,noise,tone,energy):
        s=np.array([length,noise,noise,tone,tone,energy])
        upper=np.array([64.,1.,1.,1.,1.,1.])
        return np.minimum(design.PHONES*s,upper)*design.PRECISION
    lattice=itertools.product((.70,1.,1.30),(.36,1.,1.64),(.55,1.,1.45),(.68,1.,1.22))
    q=np.stack([voice(*spec) for spec in lattice],axis=1)
    mu=np.array([42,.18,.12,.15,.12,.67])*design.PRECISION
    z=q-mu
    w=np.zeros((C,K,N))
    beta=.60
    w[:,:,110:116]=beta*16*z
    b=-beta*((z*z).sum(-1)+2*(z*mu).sum(-1))-24.
    return w,b

def bank(kind):
    w,b=hand_image() if kind=='image' else hand_speech()
    check(w.shape==(C,K,N) and b.shape==(C,K),'bank')
    return w.reshape(M,N),b.reshape(M)

def direct(x,w,b):
    v=x@w.T+b
    scale=A/np.sqrt(A*A+(x*x).sum(1))
    raw=v*scale[:,None]
    y=1/(1+np.exp(-raw))
    return y.reshape(-1,C,K).mean(2),v.reshape(-1,C,K).mean(2)

def write_body(m,items):
    # Fully overwrite first output rows after original projection. Keep six-step timing.
    h=m.blocks[0]
    width=m.config.width
    check(width>=M and OFFSET+C<width,'width')
    for attr in ('weight','bias'):
        key='blocks.0.out.'+attr
        z=np.zeros_like(getattr(h.out,attr).numpy())
        z[:N]=items[key]
        items[key]=z
    items['blocks.0.out.bias'][N]=A/h.residual_scale
    for j in range(1,len(m.blocks)):
        for attr in ('weight','bias'):
            key='blocks.%d.out.%s'%(j,attr)
            p=getattr(m.blocks[j].out,attr)
            items[key]=np.zeros_like(p[:OFFSET+C].numpy())
    for name in ('drive','time','gate'):
        for attr in ('weight','bias'):
            key='blocks.1.'+name+'.'+attr
            items[key]=np.zeros_like(getattr(getattr(m.blocks[1],name),attr)[:M].numpy())
    items['blocks.1.drive.bias'][:]=.825

def pooling(m,affine):
    z=torch.zeros((),dtype=torch.float32)
    c=m.config
    one=affine(z+.825,z,c.dt_min,c.dt_max)
    b,a=c.initial_boundary,c.initial_ready
    for _ in range(6):
        b,a=one['db']*b+one['g']*a+one['rb'],one['da']*a+one['ra']
    boundary=float(6*(b-.375))
    check(abs(boundary)>.2,'constant response')
    out=np.zeros_like(m.blocks[1].out.weight[:OFFSET+C].numpy())
    for i in range(C):
        out[OFFSET+i,i*K:(i+1)*K]=1./(K*boundary*m.blocks[1].residual_scale)
    return out,boundary

def gate_rows(m,w,b):
    out=np.zeros_like(m.blocks[1].gate.weight[:M].numpy())
    amp=A/np.sqrt(m.config.width)
    out[:,:N]=amp*w
    out[:,N]=amp*b/A
    return out

def tally_model(m,call,u):
    return torch.cat([call(m,x)['hidden'][:,-1].clone() for x in u.split(64)])

def new_page(m):
    pg=d.make_page(m,np.zeros((C,N)),np.zeros(C))
    pg['w'][:C,OFFSET:OFFSET+C]=np.eye(C)
    return pg

def sha(p):
    return sha256(p.read_bytes()).hexdigest()
SPLITS=('validation','test')
@torch.inference_mode()
def capture(version,wire,folder,size):
    t0=time.monotonic()
    folder.mkdir(mode=0o700)
    sys.path.insert(0,str(version))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients as affine
    m,r=consumer.load_direct_stem(version/size)
    manifest=json.loads((version/size/'manifest.json').read_bytes())
    ident=d.payload(m,manifest)
    call=consumer.forward_checked
    items,_,curve=d.body(m,affine)
    write_body(m,items)
    out,boundary=pooling(m,affine)
    items['blocks.1.out.weight']=out
    params=dict(m.named_parameters())
    old={k:params[k][:len(v)].numpy().copy() for k,v in items.items()}
    for k in ('heads.PERC.weight','heads.PERC.bias'):old[k]=params[k].numpy().copy()
    u=d.stream(d.make_content(wire,'speech','validation')[0][:3],curve)
    parent=call(m,u)
    old=save_load(folder,'restore',**old)
    count=d.write(m,save_load(folder,'shared',**items))
    page=save_load(folder,'page',**new_page(m))
    votes={}
    results={}
    costs={}
    for kind in d.KINDS:
        w,b=bank(kind)
        gate=save_load(folder,kind,**{'blocks.1.gate.weight':gate_rows(m,w,b)})
        data={}
        for split in SPLITS:
            x,v,a,baseline=d.make_content(wire,kind,split)
            seq=d.stream(x,curve)
            cold=tally_model(m,call,seq)
            data[split]=(x,v,a,baseline,seq,d.use_page(m,cold,page))
        changes=d.write(m,gate)
        costs[kind]=dict(changed=changes,nonzero=int(np.count_nonzero(gate['blocks.1.gate.weight'])))
        for split,(x,v,a,baseline,seq,blank) in data.items():
            key=kind+'_'+split
            begin=time.monotonic()
            scores,averaged=direct(x,w,b)
            small=time.monotonic()-begin
            begin=time.monotonic()
            h=tally_model(m,call,seq)
            live=d.use_page(m,h,page)
            elapsed=time.monotonic()-begin
            ref=d.use_page(m,h,d.make_page(m,v,a))
            anchor=float(h[0,N])
            check(bool((h[:,N]==anchor).all()) and abs(anchor-A)<=float(np.spacing(np.float32(A))),'anchor')
            drift=float(np.max(np.abs(live-scores)))
            g={'old':ref,'ideal_old':baseline,'new':live,'ungated':blank,'direct':scores,'average':averaged}
            check(all(np.isfinite(z).all() for z in g.values()),'finite')
            for tag,z in g.items():votes[key+'_'+tag]=z.argmax(1)
            results[key]=dict(physical_flips=d.counts(live,scores),old_flips=d.counts(ref,baseline),
                observed_anchor=anchor,absolute_error=drift,relative_to_peak=float(drift/abs(scores).max()),
                live_min=float(live.min()),live_max=float(live.max()),
                direct_seconds=small,full_seconds=elapsed,
                ungated_unique=len(np.unique(blank.argmax(1))),items=len(x))
        d.write(m,{'blocks.1.gate.weight':items['blocks.1.gate.weight']})
    save_load(folder,'votes',**votes)
    d.write(m,old)
    check(d.payload(m,manifest)==ident and d.same(parent,call(m,u)),'revert')
    seal=dict(weights_and_votes={p.name:sha(p) for p in sorted(folder.glob('*.npz'))},
        original_payload=ident,source=sha(Path(__file__)),size=size,body_edits_before_gates=count,
        gate_edits=costs,constant_boundary=boundary,rollback=True,training_steps=0,labels_used=0,
        evidence=results,elapsed=time.monotonic()-t0)
    with (folder/'seal.json').open('x') as f:json.dump(seal,f,sort_keys=True,allow_nan=False,indent=2)
    return dict(seal=seal,pin=sha(folder/'seal.json'))

def grade(data,folder,pin):
    from sem_frozen import paired
    p=folder/'seal.json'
    check(sha(p)==pin,'pin')
    r=json.loads(p.read_bytes())
    check(sha(Path(__file__))==r['source'],'source')
    expected={'restore','shared','page','image','speech','votes'}
    check(set(r['weights_and_votes'])=={n+'.npz' for n in expected},'file set')
    for k,v in r['weights_and_votes'].items():check(sha(folder/k)==v,'artifact')
    with np.load(folder/'votes.npz',allow_pickle=False) as z:votes={k:z[k] for k in z.files}
    grades={}
    for kind in d.KINDS:
        groups={}
        ok=True
        for split in SPLITS:
            key=kind+'_'+split
            y=d.field(data,kind,split,'label')
            v={k[len(key)+1:]:u for k,u in votes.items() if k.startswith(key+'_')}
            check(set(v)=={'old','ideal_old','new','ungated','direct','average'},'arms')
            check(all(a.shape==y.shape and a.min()>=0 and a.max()<10 for a in v.values()),'shape')
            scores={k:d.grade(a,y) for k,a in v.items()}
            pairs={k:paired(v['new'],v[k],y) for k in ['average','old','ungated']}
            gate=bool(np.array_equal(v['new'],v['direct']) and np.array_equal(v['old'],v['ideal_old']))
            passes=gate and all(scores['new']['correct']>scores[k]['correct'] for k in ('old','average'))
            ok=ok and passes
            groups[split]=dict(scores=scores,paired=pairs,count=np.bincount(y,minlength=10).tolist(),
                transport=gate,improved=passes,no_old_losses=not pairs['old']['losses'])
        grades[kind]=dict(groups=groups,passes=ok)
    return dict(pin=pin,grades=grades,passes=all(g['passes'] for g in grades.values()))

if __name__=='__main__':
    torch.set_num_threads(5)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    if sys.argv[1]=='capture':
        res=capture(*(Path(s).resolve() for s in sys.argv[2:5]),sys.argv[5])
    elif sys.argv[1]=='grade':
        res=grade(*(Path(s).resolve() for s in sys.argv[2:4]),sys.argv[4])
    else:raise ValueError('mode')
    print(json.dumps(res,sort_keys=True,indent=2,allow_nan=False))
