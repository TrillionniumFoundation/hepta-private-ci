"""Read the entire on-disk V2 child before forwarding. Does not require labels or other models."""
from pathlib import Path
import json,tempfile,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assemble import D,ROLES,bank,bits,h,pack,K,N,M,L,W,C,S,ETA,BETA,sources,inputs

def sigmoid(z):
    exp=np.exp(-np.abs(z))
    return np.where(z>=0,1.,exp)/(1.+exp)
def read(store,path,manifest):
    assert h((path/'manifest.json').read_bytes())==manifest['manifest']
    with store.CheckpointReader(path,cache_chunks=1) as r:
        assert r.manifest['metadata']==manifest['metadata'] and r.manifest['counts']==manifest['counts']
        assert h(pack([[t['name'],t['payload_sha256']] for t in r.manifest['tensors']]))==manifest['payloads']
        table={}
        for k,t in r.tensors.items():
            v=r.read_slice(k,0,t['numel']).reshape(t['shape'])
            assert h(v.tobytes())==t['payload_sha256'] and np.isfinite(v).all()
            v.flags.writeable=False
            table[k]=v
    assert len(table)==manifest['tensors']
    return table

def stream(table,ids,drop=None):
    z=inputs(ids);n=len(ids)
    used=set()
    def linear(x,k):
        assert k not in used
        used.add(k)
        value=x@table[k+'.weight'].T
        value+=table[k+'.bias']
        return value
    residual=np.float32(1/np.sqrt(L))
    u=linear(z,'input_projection')
    assert u.dtype==np.float32 and np.array_equal(u[:,:32],z)
    off=np.empty(L);on=np.empty(L);bg=np.empty(L);peak=np.empty(L)
    for i in range(L):
        tag=ids//K==i
        y=u/np.sqrt(np.mean(u*u,axis=1,keepdims=True)+1e-6)
        key=f'blocks.{i}.'
        drive=linear(y,key+'drive')
        dt=.05+.95*sigmoid(linear(y,key+'time'))
        mix=sigmoid(linear(y,key+'gate'))
        bg[i]=np.max(mix[n:][~tag],initial=0)
        assert mix.dtype==np.float32 and mix.min()>=0 and mix.max()<=1
        b=np.full((n,W),.5,dtype='<f4')
        a=b.copy()
        for j in range(2):
            r=slice(j*n,(j+1)*n)
            b,a=bank.step(drive[r],dt[r],b,a)
            assert b.min()>=0 and a.min()>=0 and b.max()<=1 and a.max()<=1
            mix[r]*=6*(b-.375)
        del drive,dt,y,b,a
        val=linear(mix,key+'out')
        del mix
        val*=residual
        if drop is not None:
            mask=drop==i
            val[:n][mask]=0
            val[n:][mask]=0
        peak[i]=np.max(abs(val[n:,32+C:]))
        off[i]=np.max(abs(val[n:,S][~tag]),initial=0)/ETA
        on[i]=np.max(abs(val[n:,S][tag]),initial=0)/ETA
        u+=val
        assert np.array_equal(z,u[:,:32]) and np.isfinite(u).all()
        del val
    tmp=np.hstack([linear(u,'heads.'+k) for k in ROLES])
    assert len(used)*2==len(table) and np.isfinite(tmp).all()
    return tmp[n:],np.array([off,on,bg,peak])
def main(store,parent,out):
    m=json.loads((D/'BUILT.json').read_bytes())
    t=read(store,parent,m)
    records=[];values=[];B=1024
    for start in range(0,32*K,B):
        ids=np.arange(start,start+B)
        result,measure=stream(t,ids)
        records.append(measure);values.append(result)
        print(start//B,float(abs(result).min()),float(abs(result).max()),file=sys.stderr,flush=True)
    y=np.vstack(values).reshape(32,K,C)
    decoded=(y[:L]>0).astype('u1');raw=decoded.tobytes()
    cut=np.arange(L)
    probes=np.array([0,1,63,128,515,1023])
    batch=np.concatenate([i*K+probes for i in cut])
    ablated,_=stream(t,batch,np.repeat(cut,len(probes)))
    plain,_=stream(t,batch)
    other,_=stream(t,batch,(np.repeat(cut,len(probes))+1)%L)
    report=dict(manifest=m['manifest'],tensors=len(t),total=len(y)*K,legal=L*K,bits=decoded.size,batch=B,
        score=h(y.tobytes()),decoded=h(raw),tag_maxima=np.max(records,axis=0).tolist(),
        min_margin=abs(y[:L]).min((1,2)).tolist(),illegal_max=float(abs(y[L:]).max()),
        above_threshold=int((abs(y[:L])>=.90).sum()),
        probe_columns=probes.tolist(),removed_max=abs(ablated.reshape(L,-1)).max(1).tolist(),
        present_min=float(abs(plain).min()),other_min=float(abs(other).min()),
        other_changes=int(((plain>0)!=(other>0)).sum()),
        reproducibility=float(abs(plain-y[:L].reshape(-1,C)[batch]).max()))
    assert report['decoded']==m['metadata']['target'] and report['above_threshold']==L*K*C
    assert report['illegal_max']<.01 and max(report['removed_max'])<.01 and report['other_changes']==0
    with (out/'logits.f32').open('xb') as f:f.write(y.tobytes())
    with (out/'decoded.u8').open('xb') as f:f.write(raw)
    print(json.dumps(report,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,folder=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(repo,Path(td))
        main(store,folder/'parent',folder)
