"""Per-sample contrast edits on a frozen real checkpoint; isolated copies only."""
import gzip,hashlib,io,json,os,sys,time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
from scipy.linalg import svd
from scipy.special import logsumexp
BASE='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
ADAPTER='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
SETTLED='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
RADII=(.129,.4128,2.,8.,32.,128.)
MARGINS=(1.,4.)


def sha(b):return hashlib.sha256(b).hexdigest()


def pinned(path,digest):
    b=Path(path).read_bytes();assert sha(b)==digest;return b


def tensor(data,key):
    n=int.from_bytes(data[:8],'little');q=json.loads(data[8:8+n])[key]
    lo,hi=q['data_offsets'];dt={'F16':'<f2','F32':'<f4'}[q['dtype']]
    return np.frombuffer(data[8+n+lo:8+n+hi],dtype=dt).reshape(q['shape']).copy()


def read_base(path):
    with Path(path).open('rb')as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
        f.seek(0);n=int.from_bytes(f.read(8),'little');meta=json.loads(f.read(n));out={}
        for name in ('scorer.3.weight','scorer.3.bias'):
            q=meta[name];lo,hi=q['data_offsets'];f.seek(8+n+lo)
            out[name]=np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[q['dtype']]).astype('float32')
    return out['scorer.3.weight'],out['scorer.3.bias'][0]


def inputs(cfg):
    source=pinned(cfg['adapter'],ADAPTER)
    with np.load(io.BytesIO(pinned(Path(cfg['workspace'])/'private.npz',SETTLED)),allow_pickle=False)as a:
        labels={k:a[k].copy()for k in ('ix','y','part','day')}
    cache=Path(cfg['cache']);rows=[];hashes=[]
    for root,digest in ((cache,'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
                        (cache/'merged','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')):
        meta=json.loads(gzip.decompress(pinned(root/'panel1248.gz',digest)))
        assert meta['meta']['adapter']==ADAPTER and meta['inputs']==sha((root/'inputs.json').read_bytes())
        records={r['slot']:r for r in meta['rows']}
        for name,dig in meta['blocks']:
            raw=pinned(root/name,dig);hashes.append(dig)
            with np.load(io.BytesIO(raw),allow_pickle=False)as b:
                for ix,h in zip(b['ix'],b['H'],strict=True):
                    r=records.pop(int(ix));rows.append((int(ix),h.copy(),r['z'][:7]))
        assert not records
    rows.sort(key=lambda r:r[0]);ix,h,z=[np.asarray(v)for v in zip(*rows,strict=True)]
    assert np.array_equal(ix,labels['ix'])and h.shape==(935,7,768)
    return source,h.astype('float32'),z.astype('float32'),labels,hashes


def lanes(h,w):
    a=np.cumsum(h.reshape(-1,96,8)*np.asarray(w,dtype='float32').reshape(1,96,8),axis=1,dtype='float32')[:,-1]
    return ((a[:,0]+a[:,1])+(a[:,2]+a[:,3]))+((a[:,4]+a[:,5])+(a[:,6]+a[:,7]))


def quality(z,y,mask,day):
    valid=mask&(y>=0);q=z[valid].astype(float);label=y[valid]
    loss=logsumexp(q,axis=1)-q[np.arange(len(q)),label]
    prob=np.exp(q-logsumexp(q,axis=1)[:,None]);d=day[valid]
    return dict(n=len(q),hits=int((q.argmax(1)==label).sum()),nll_row=float(loss.mean()),
                nll_day=float(np.mean([loss[d==v].mean()for v in np.unique(d)])),
                brier=float(((prob-np.eye(7)[label])**2).sum(1).mean()))


def main():
    tic=time.monotonic();cfg=json.load(sys.stdin);dest=Path(cfg['output']);dest.mkdir(parents=True,exist_ok=True)
    source,h,cached,labels,blocks=inputs(cfg);w,bias=read_base(cfg['base'])
    olda=tensor(source,'model.scorer.3.A').reshape(-1).astype(float)
    scalar=float(tensor(source,'model.scorer.3.B')[0,0]);assert abs(scalar)>1e-12
    n=int.from_bytes(source[:8],'little');offset=8+n+json.loads(source[8:8+n])['model.scorer.3.A']['data_offsets'][0]
    fixed=(lanes(h,w)+bias).astype('float32')
    forward=lambda a:(fixed+lanes(h,a)*np.float32(scalar)).reshape(935,7)
    original=forward(olda);parity=float(np.abs(original.astype(float)-cached).max());assert parity<5e-5,parity
    y=labels['y'][:,0].astype(int);part=labels['part'];day=labels['day']
    B=(part=='B')&(y>=0);C=part=='C';F=part=='F';assert B.sum()==200
    bh=h[B].astype(float);centered=bh-bh.mean(1,keepdims=True);design=centered.reshape(-1,768)
    energy=float(np.linalg.norm(centered-centered.mean(0))/np.linalg.norm(centered))
    begin=time.monotonic();u,s,vt=svd(design,full_matrices=False,check_finite=True,lapack_driver='gesdd')
    svd_seconds=time.monotonic()-begin
    rank=int((s>np.finfo(float).eps*max(design.shape)*s[0]).sum());u,s,vt=u[:,:rank],s[:rank],vt[:rank]
    result=dict(schema='hepta.wsp.state-conditioned-readout.v1',base_sha256=BASE,adapter_sha256=ADAPTER,
        settlement_sha256=SETTLED,block_sha256=blocks,production_eligible=False,
        scope='isolated final-row edits, cached hidden states, reused historical F',
        radius_definition='effective row Frobenius norm, not raw A factor norm',
        protocol={'radii':list(RADII),'target_margins':list(MARGINS),'selection':'C day-mean NLL including original',
                  'gradient_steps':4096,'F_is_reused_history':True,'source_modified':False},
        cached_vs_eight_lane_max_abs=parity,cached_prediction_changes=int((cached.argmax(1)!=original.argmax(1)).sum()),
        fit_rows=200,design_shape=list(design.shape),design_rank=rank,svd_seconds=svd_seconds,
        singular_values=s.tolist(),state_centered_energy_fraction=energy,
        baseline={name:quality(original,y,mask,day)for name,mask in [('B',B),('C',C)]})
    records=[];candidates={}
    for margin in MARGINS:
        target=(margin*(np.eye(7)[y[B]]-1/7)-(original[B]-original[B].mean(1,keepdims=True))).ravel()
        coef=s*(u.T@target)
        for radius in RADII:
            begin=time.monotonic();budget=radius*(1-1e-5)
            solution=lambda lam:coef/(s*s+lam)
            if np.linalg.norm(solution(0))<=budget:lam=0.
            else:
                lo=0.;hi=max(1.,float(s[0]**2))
                while np.linalg.norm(solution(hi))>budget:hi*=2
                for _ in range(90):
                    mid=(lo+hi)/2
                    if np.linalg.norm(solution(mid))>budget:lo=mid
                    else:hi=mid
                lam=hi
            coordinate=solution(lam);step=vt.T@coordinate
            a32=(olda+step/scalar).astype('<f4');actual=scalar*(a32.astype(float)-olda)
            assert np.linalg.norm(actual)<=radius
            image=bytearray(source);image[offset:offset+3072]=a32.tobytes();key=f'm{margin:g}_r{radius:g}'
            path=dest/(key+'.safetensors');assert path.resolve()!=Path(cfg['adapter']).resolve()
            path.write_bytes(image);written=path.read_bytes();assert bytes(image)==written
            z=forward(tensor(written,'model.scorer.3.A').reshape(-1));written_sha=sha(written)
            restore=bytearray(written);restore[offset:offset+3072]=source[offset:offset+3072]
            path.write_bytes(restore);assert path.read_bytes()==source
            residual=design@step-target;g=design.T@residual
            r=dict(id=key,margin=margin,radius=radius,ridge=lam,effective_norm=float(np.linalg.norm(actual)),
                raw_A_change_norm=float(np.linalg.norm(a32.astype(float)-olda)),changed=int((a32.astype(float)!=olda).sum()),
                candidate_sha256=written_sha,restored_sha256=sha(path.read_bytes()),
                fit_loss=float(residual@residual/len(residual)),kkt_residual=float(np.linalg.norm(g+lam*step)),
                seconds_after_shared_svd=time.monotonic()-begin,B=quality(z,y,B,day),C=quality(z,y,C,day))
            records.append(r);candidates[key]=(z,a32,step,coordinate,coef,target,margin,radius)
    baseline={'id':'original','C':result['baseline']['C'],'radius':0.,'margin':0.}
    chosen=min([baseline]+records,key=lambda r:(r['C']['nll_day'],r['radius'],r['margin']))
    result.update(C_selected=chosen['id'],selection_frozen_before_F=True,candidates=records,gradient={})
    evaluate_ids=sorted(set([chosen['id'],'m1_r2','m4_r2'])-{'original'})
    # SVD changes coordinates orthogonally; it is shared setup for both solvers.
    for key in evaluate_ids:
        z,a32,step,opt,coef,target,margin,radius=candidates[key]
        begin=time.monotonic();v=np.zeros_like(coef);alpha=1.;momentum=v.copy();L=s[0]**2
        for _ in range(4096):
            nv=momentum-(s*s*momentum-coef)/L
            nv*=min(1.,radius*(1-1e-5)/max(float(np.linalg.norm(nv)),1e-300))
            na=(1+np.sqrt(1+4*alpha*alpha))/2;momentum=nv+(alpha-1)/na*(nv-v);v=nv;alpha=na
        gradstep=vt.T@v;ga=(olda+gradstep/scalar).astype('<f4');gz=forward(ga);residual=design@gradstep-target
        result['gradient'][key]=dict(method='accelerated projected gradient, 4096 steps',seconds=time.monotonic()-begin,
            fit_loss=float(residual@residual/len(residual)),coordinate_difference=float(np.linalg.norm(v-opt)),
            C=quality(gz,y,C,day),F=quality(gz,y,F,day),effective_norm=float(np.linalg.norm(scalar*(ga.astype(float)-olda))))
    result['test']={'original':quality(original,y,F,day)}
    for key in evaluate_ids:result['test'][key]=quality(candidates[key][0],y,F,day)
    if chosen['id']!='original':
        image=bytearray(source);image[offset:offset+3072]=candidates[chosen['id']][1].tobytes()
        (dest/'selected_classification_only.safetensors').write_bytes(image);result['selected_adapter_sha256']=sha(image)
    assert sha(Path(cfg['adapter']).read_bytes())==ADAPTER
    result.update(seconds=time.monotonic()-tic,complete=True)
    (dest/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,allow_nan=False),flush=True)


if __name__=='__main__':main()
