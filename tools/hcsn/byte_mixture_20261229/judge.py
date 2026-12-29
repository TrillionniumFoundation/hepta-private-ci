"""Compare all widths only after the independent receipts and every sealed block are available."""
import base64,json
from pathlib import Path
import sys
import numpy as np
from .issue import load,lock,need,fingerprint,dump,METHODS,softmax,bayes
from .apply import PINS,LANES

def read(f):return json.loads(f.read_bytes())

def physical(folder,x,p,key):
    d=folder/key
    m=read(d/'RUN.json')
    n,layers,pin=PINS[key]
    row=(d/'prediction.f32').read_bytes()
    need(len(row)==m['bytes']==16*(n+1) and fingerprint(row)==m['patch'] and
         not np.any(np.frombuffer(row,dtype='<f4')[-4:]),'bias or size')
    preds=[]
    checked=[]
    blocks=m['blocks']
    need(len(blocks)==len(x)//LANES and len({r['edited'] for r in blocks})==1,'blocks')
    for i,r in enumerate(blocks):
        begin=LANES*i
        f=d/f'block_{begin}.npy'
        need(r==read(f.with_suffix('.json')) and fingerprint(f.read_bytes())==r['output']
           and r['patch']==m['patch'] and r['source']==pin!=r['edited'],'record')
        need(r['tensors']==8*layers+16 and len(r['untouched'])==6 and max(r['dot_max'])<5.e-5,
             'model check')
        need(r['start']==begin and fingerprint(x[begin:begin+LANES].tobytes())==r['inputs'],'alignment')
        v=np.load(f,allow_pickle=False)
        need(v.shape==(3,LANES,384,4) and v.dtype==np.dtype('<f4') and np.isfinite(v).all(),'shape')
        preds.append(v.astype(float))
        checked.append(r['tensors'])
    theta=np.concatenate(preds,axis=1)
    weights=softmax(theta)
    prob=(weights*p[None,:,:,:4]).sum(-1)
    need(np.max(abs(weights.sum(-1)-1))<1.e-13 and prob.min()>0 and prob.max()<=1,'simplex')
    # Independently evaluate log-sums, including the probability normalizer.
    loss=np.logaddexp.reduce(theta,axis=-1)-np.logaddexp.reduce(theta+np.log(p[None,:,:,:4]),axis=-1)
    err=float(np.max(abs(loss+np.log(prob))))
    need(err<2.e-13,'log probability')
    evidence=dict(width=n,parameters=blocks[0]['parameters'],tensors=checked[0],batches=len(checked),
        patch_sha=m['patch'],bytes=len(row),edited_scalars=sum(m['edits'].values()),stream=blocks[0]['edited'],
        dot=max(max(r['dot_max']) for r in blocks),log_cross=err,seconds=m['seconds'],maxrss_kib=m['maxrss_kib'],
        directions_effect_max=float(abs(theta[2]-theta[0]).max()),
        state_weight_delta_mean=float(abs(weights[2]-weights[0]).mean()),
        posterior_effect_max=float(abs(theta[0]-8*x[:,:,4:8]).max()))
    return loss,evidence,base64.b64encode(row).decode('ascii')

def summarize(values,labels):
    avg=values.mean((2,3)) if values.ndim==4 else values
    return {k:float(v) for k,v in zip(labels,avg.mean(1),strict=True)}

def contrast(test,other):
    a=other-test
    need(a.shape==(15,) and np.isfinite(a).all(),'group count')
    margin=float(a.mean())
    wins=int((a>0).sum())
    dropped=float(np.sort(a)[:-1].mean())
    return dict(gain=margin,wins=wins,drop_best=dropped,
                passed=bool(margin>=1.e-4 and wins>=11 and dropped>0))

def judge(folder):
    meta=lock()
    x,p=load(folder)
    q=read(folder/'SEAL.json')
    need(q['exact_matches']==0 and q['cuts']==60 and q['strategies']==165 and q['max_excess']<q['limit']+8.e-10,'history')
    need(p.shape==(60,384,12) and np.isfinite(p).all() and 0<p.min()<=p.max()<=1,'likelihoods')
    rows=list(-np.log(p).transpose(2,0,1))
    labels=list(METHODS)
    sizes,patches,cover={},{},{}
    for key in PINS:
        v,sizes[key],patches[key]=physical(folder,x,p,key)
        labels.extend(['credit_'+key,'old_'+key,key,'cover_'+key])
        rows.extend(v)
        z=[]
        proofs=[]
        for i,y in enumerate(v[2]):
            observed=np.column_stack([np.exp(-y),*(p[i,:,METHODS.index(k)] for k in ('grid','equal','native'))])
            pred,_,proof=bayes(observed)
            z.append(-np.log(pred))
            proofs.append(proof)
        rows.append(np.stack(z))
        cover[key]=dict(max_error=max(t['max_error'] for t in proofs),
             max_excess=max(t['max_excess'] for t in proofs),limit=proofs[0]['limit'],
             prefixes=sum(t['prefixes'] for t in proofs))
    per=np.stack(rows).mean(-1)
    need(np.isfinite(per).all() and per.min()>0,'losses')
    ids=[r['group'] for r in meta['panel']]
    groups=sorted(set(ids))
    need(len(groups)==15 and all(ids.count(g)==4 for g in groups),'group sizes')
    bygroup=np.stack([per[:,np.array(ids)==k].mean(1) for k in groups],axis=1)
    def test(k,v):
        return contrast(bygroup[labels.index(k)],bygroup[labels.index(v)])
    quality={}
    width={}
    for i,k in enumerate(PINS):
        controls={v:test(k,v) for v in (*METHODS,'credit_'+k,'old_'+k)}
        scale={v:test(k,v) for v in list(PINS)[:i]}
        quality[k]=dict(controls=controls,passed=all(q['passed'] for q in controls.values()))
        width[k]=dict(comparisons=scale,passed=all(q['passed'] for q in scale.values()) if scale else None)
    f=folder/'PATCHES.json'
    if not f.exists():dump(f,patches)
    need(read(f)==patches,'serialization')
    result=dict(seal=fingerprint((folder/'SEAL.json').read_bytes()),samples=23040,architectures=sizes,
        labels=labels,entries=[r['entry'] for r in meta['panel']],groups=groups,cover=cover,
        group_average=summarize(bygroup,labels),group_losses=bygroup.tolist(),segment_losses=per.tolist(),
        quality=quality,scale=width,grid={m:test('grid',m) for m in ('equal','share')},
        all_widths_passed=all(q['passed'] for q in quality.values()),
        all_scale_passed=all(q['passed'] for q in width.values() if q['comparisons']),
        physical_scalars=sum(v['parameters'] for v in sizes.values()),tensors=sum(v['tensors'] for v in sizes.values()))
    return result

if __name__=='__main__':
    d=Path(sys.argv[1])
    r=judge(d)
    if not (d/'SCORES.json').exists():dump(d/'SCORES.json',r)
    need(read(d/'SCORES.json')==r,'score drift')
    print(json.dumps({k:r[k] for k in ['group_average','cover','grid','scale','all_widths_passed']},indent=2))
