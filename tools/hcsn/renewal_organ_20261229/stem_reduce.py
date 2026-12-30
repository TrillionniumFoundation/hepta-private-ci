"""First-block reduction with clock and unedited-body controls. CPU inference only."""
import sys,os,json,math,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stem_precise as d
from stem_precise import torch,np,check,N,T,J,grade,field
import torch.nn.functional as F

def zeros(x):
    return not bool(x.count_nonzero())

def extract(m):
    block=m.blocks[0]
    p=m.input_projection
    check(zeros(p.weight[32:]) and zeros(p.bias),'projection')
    check(zeros(block.drive.weight[:2*N,32:]),'drive')
    for head in (block.time,block.gate):
        check(zeros(head.weight[:2*N]) and zeros(head.bias[:2*N]),'time/gate')
    check(zeros(block.out.weight[:N,2*N:]) and zeros(block.out.bias[:N]),'output')
    for after in m.blocks[1:]:
        check(zeros(after.out.weight[:N]) and zeros(after.out.bias[:N]),'protected rows')
    c=m.config
    return dict(P=p.weight[:32].clone(),D=block.drive.weight[:2*N,:32].contiguous().clone(),
        bias=block.drive.bias[:2*N].clone(),O=block.out.weight[:N,:2*N].contiguous().clone(),
        width=c.width,alpha=block.residual_scale,eps=c.rms_eps,t0=c.dt_min,t1=c.dt_max,
        b0=c.initial_boundary,a0=c.initial_ready)

def compact(u,params,affine):
    # p and hidden coordinates after index 31 are zeros before block 0.
    p=params
    check(zeros(u[:,-1]),'blank')
    x=F.linear(u,p['P'])
    z=x*torch.rsqrt(x.square().sum(-1,keepdim=True)/p['width']+p['eps'])
    q=F.linear(z,p['D'],p['bias'])
    f=affine(q,torch.zeros_like(q),p['t0'],p['t1'])
    b=torch.full_like(q[:,0],p['b0'])
    a=torch.full_like(q[:,0],p['a0'])
    for t in range(q.shape[1]):
        b,a=f['db'][:,t]*b+f['g'][:,t]*a+f['rb'][:,t],f['da'][:,t]*a+f['ra'][:,t]
    return p['alpha']*F.linear(3*(b-.375),p['O'])

def page(h,pg):
    w=torch.from_numpy(pg['w'])
    b=torch.from_numpy(pg['b'])
    check(zeros(w[:,N:]) and zeros(w[10:]) and zeros(b[10:]),'page support')
    return torch.cat([F.linear(h,w[i:i+4,:N].contiguous(),b[i:i+4]) for i in (0,4,8)],1)[:,:10].numpy()

def change_clock(u,which):
    v=u.clone()
    if which=='common':
        v[:,:T,J:J+T]=2/math.sqrt(T)
    elif which=='none':
        v[:,:T,J:J+T]=0
        v[:,:T,30]=2
    else:raise ValueError(which)
    check(float((v.square().sum(-1)-u.square().sum(-1)).abs().max())<2e-6,'norm')
    return v

def measure(y,v,full):
    return dict(grade(v.argmax(1),y),flips=d.counts(v,full),unique=len(np.unique(v.argmax(1))),
        max_pair_difference=float(np.ptp(v-full,axis=1).max()))

def readback(folder,name):
    with np.load(folder/(name+'.npz'),allow_pickle=False) as z:
        return {k:z[k] for k in z.files}

@torch.inference_mode()
def run(version,wire,dataset,folder,size):
    start=time.monotonic()
    sys.path.insert(0,str(version))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients as affine
    m,r=consumer.load_direct_stem(version/size)
    origin=d.payload(m,json.loads((version/size/'manifest.json').read_bytes()))
    expected,_,curve=d.body(m,affine)
    patch=readback(folder,'phase_rows')
    check(set(expected)==set(patch) and all(np.array_equal(a,patch[n]) for n,a in expected.items()),'written body')
    del expected
    def full(u):
        return torch.cat([consumer.forward_checked(m,a)['hidden'][:,-1] for a in u.split(64)])
    def inputs():
        for kind in d.KINDS:
            pg=readback(folder,kind+'_hand')
            for split in ('validation','test'):
                x,w,b,_=d.make_content(wire,kind,split)
                target=d.make_page(m,w,b)
                check(set(target)==set(pg) and all(np.array_equal(pg[k],v) for k,v in target.items()),'written head')
                yield kind+'_'+split,pg,d.stream(x,curve)
    original={k:d.use_page(m,full(u),pg) for k,pg,u in inputs()}
    d.write(m,patch)
    p=extract(m)
    scalars=sum(x.numel() for x in p.values() if torch.is_tensor(x))
    nonzero=sum(int(x.count_nonzero()) for x in p.values() if torch.is_tensor(x))
    evidence={}
    for k,pg,u in inputs():
        h=full(u)
        reference=d.use_page(m,h,pg)
        v=compact(u,p,affine)
        diff=(h[:,:N]-v).double().abs()
        vals={'full':reference,'reduced':page(v,pg),'unedited_body':original[k]}
        for c in ('none','common'):
            vals[c]=page(compact(change_clock(u,c),p,affine),pg)
        check(all(np.isfinite(a).all() for a in vals.values()),'finite')
        kind,split=k.split('_')
        y=field(dataset,kind,split,'label')
        scores={name:measure(y,w,reference) for name,w in vals.items()}
        evidence[k]=dict(scores=scores,max_feature_difference=float(diff.max()),
            feature_rmse=float(diff.square().mean().sqrt()),nonidentical_features=int(diff.count_nonzero()),
            passes=float(diff.max())<=1e-4 and not scores['reduced']['flips'])
    return dict(size=size,source_payload=origin,main_parameters=r['assigned_scalars'],
        compact_tensor_scalars=scalars,compact_tensor_nonzeros=nonzero,readout_tensor_scalars=12*(N+1),
        compact_carry_scalars=4*N,full_carry_scalars=2*m.config.layers*m.config.width,groups=evidence,
        seconds=time.monotonic()-start,passes=all(a['passes'] for a in evidence.values()))
if __name__=='__main__':
    torch.set_num_threads(5)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:5]),sys.argv[5]),sort_keys=True,indent=2,allow_nan=False))
