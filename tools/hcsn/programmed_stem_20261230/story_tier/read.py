"""Read every matrix from disk, run batches of independent 2-event streams on CPU."""
import sys,tempfile,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from write import N,F,P,R,S,ETA,bank,sources,digest,require,pack,SIZES
from head import target

def oracle():
    expected=np.zeros((N,F,P),dtype='i1')
    expected[:,:,:5]=target('guard').transpose(1,2,0)
    for i in range(10):
        for j in range(100):
            c,y=divmod(j,10)
            for start,n,z in [(5,5,i+y+c),(10,5,i-y-c),(15,8,i*y+c)]:
                if n==5 and c>1:continue
                hi,lo=divmod(z,10)
                word=(abs(hi)<<4)|lo
                for k in range(n):
                    expected[i,j,start+k]=1 if word>>k&1 else -1
    return expected
def check(data):
    labels=oracle()
    report={}
    for name,part in [('role',slice(0,5)),('add',slice(5,10)),('sub',slice(10,15)),('mul',slice(15,23))]:
        goal=labels[:,:,part]
        actual=data[:,:,part]
        used=goal!=0
        signed=actual[used]*goal[used]
        active=used.any(2)
        report[name]=dict(events=int(active.sum()),bits=int(used.sum()),wrong=int((signed<=0).sum()),
                below=int((signed<.90).sum()),min=float(signed.min()),
                error=float(abs(signed-1).max()),bad_events=int(((goal*actual<.90)&used).any(2).sum()))
    report['role_not_one']=int(np.count_nonzero((data[:,:,:5]>0).sum(2)!=1))
    report['pass']=report['role_not_one']==0 and all(report[k]['below']==0 for k in ('role','add','sub','mul'))
    return report

def forward(prog,store,path,receipt):
    size=receipt['size']
    assert size in SIZES
    core=prog.DirectProgram(size)
    cfg=core.config
    d,L=cfg.width,cfg.layers
    batch=N*F
    start,ask=bank.events(N)
    x=np.vstack((np.repeat(start,F,0),np.tile(ask,(N,1)))).astype('<f4')
    assert digest((path/'manifest.json').read_bytes())==receipt['manifest']
    used=[];peak=[];update=[];drift=[];unmask=None;cut=None
    with store.CheckpointReader(path,cache_chunks=2) as reader:
        assert reader.manifest['metadata']['order']==list(prog.FAMILIES)
        assert reader.manifest['metadata']['weights']==receipt['planes']
        assert reader.manifest['counts']==receipt['counts']
        assert digest(pack([[t['name'],t['payload_sha256']] for t in reader.manifest['tensors']]))==receipt['payloads']
        def get(key):
            t=reader.tensors[key]
            a=reader.read_slice(key,0,t['numel']).reshape(t['shape'])
            require(digest(a.tobytes())==t['payload_sha256'] and key not in used)
            used.append(key)
            return a
        def linear(z,key):
            y=z@get(key+'.weight').T
            y+=get(key+'.bias')
            return y
        h=linear(x,'input_projection')
        assert np.array_equal(h[:,:32],x) and not h[:,32:].any()
        s=np.float32(cfg.effective_residual_scale)
        nblocks=1+int(d<batch)
        for i in range(L):
            key=f'blocks.{i}.'
            u=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+cfg.rms_eps)
            if i<nblocks:
                norm=np.sqrt((x*x).sum(1)/d+cfg.rms_eps)
                drift.append(float(abs(u[:,:32]-x/norm[:,None]).max()))
            drive=linear(u,key+'drive')
            tau=linear(u,key+'time')
            dt=cfg.dt_min+(cfg.dt_max-cfg.dt_min)/(1+np.exp(-tau))
            del tau
            mix=np.empty_like(drive)
            b=np.full((batch,d),cfg.initial_boundary,dtype='<f4')
            a=np.full_like(b,cfg.initial_ready)
            for t in range(2):
                sec=slice(t*batch,(t+1)*batch)
                b,a=bank.step(drive[sec],dt[sec],b,a)
                assert b.min()>=0 and b.max()<=1 and a.min()>=0 and a.max()<=1
                mix[sec]=6*(b-.375)
            del b,a,dt,drive
            mix*=1/(1+np.exp(-linear(u,key+'gate')))
            del u
            if i==L-1:
                spec=next(v for v in core.specs if v.name==key+'out.weight')
                original=core.fill(spec,R*d,P*d).reshape(P,d)
                unmask=(h[batch:,S]+s*(mix[batch:]@original.T))/ETA
            delta=linear(mix,key+'out')
            del mix
            delta*=s
            if i>=nblocks:assert not delta[:,S].any()
            h+=delta
            require(np.isfinite(h).all() and h.dtype==np.float32)
            update.append(float(np.max(abs(delta[:,S]))))
            peak.append(float(np.max(abs(delta[:,R+P:]))))
            if i==nblocks-1:cut=h[batch:,S].copy()/ETA
            del delta
        y=np.hstack([linear(h,'heads.'+k) for k in prog.FAMILIES])
        require(np.isfinite(y).all() and len(used)==receipt['tensors']==len(reader.tensors))
        out=np.ascontiguousarray(y[batch:,:P]).reshape(N,F,P)
        assert out.dtype==np.float32 and cut is not None and unmask is not None
        match=out.tobytes()==cut.tobytes()
        control=unmask.reshape(N,F,P)
        return out,dict(size=size,manifest=receipt['manifest'],read=len(used),streams=batch,
                scores=digest(out.tobytes()),full=digest(y.tobytes()),order=list(prog.FAMILIES),
                active_blocks=nblocks,cut_exact=match,cut_error=float(abs(out-cut.reshape(N,F,P)).max()),
                normalization_drift=drift,protected_max=update,other_max=peak,live=check(out),
                restored_last=check(control),restored_max=float(abs(out-control).max()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,checkpoint,receipt,scores=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        a,r=forward(prog,store,checkpoint,json.loads(receipt.read_bytes()))
        with scores.open('xb') as f:f.write(a.tobytes())
        print(json.dumps(r,sort_keys=True,indent=1))
