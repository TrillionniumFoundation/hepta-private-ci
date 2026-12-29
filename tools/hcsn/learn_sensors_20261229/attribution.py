"""Post-score attribution of the locked experiment. All windows remain in place."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import sys
from sensors import (BATCH, OUT, PARENT, METHODS, HORIZONS, catalog, cache_model, check,
                     fit_weights, np, options, prepare, prefixes, samples, sha)
from judge import SPLITS, ISSUED, frozen, load
DIAGNOSTIC='8d3705749f058eae3c103e1c8aa8cf7713c2c80f9eb86e2857f5b79c4be88e4e'
NAMES=('trunk','f32_rows','f32_arithmetic')


def calibration(p,h):
    origins=np.arange(48,97-h,4)
    x,v=zip(*[(a[0],var) for a,var,_ in (options(p[:,:t],h) for t in origins)])
    x=np.stack(x)
    v=np.stack(v)
    truth=p[:,origins+h-1].transpose(1,0,2,3)
    raw=np.mean((x-truth[:,:,:,None])**2,axis=-1)/v[:,:,:,None]
    return fit_weights(x,v,truth),dict(origins=len(origins),clips=np.sum(raw>4,axis=(0,1)),
                                      total=len(p)*len(origins))


def row_and_scale(expert,w,center,u):
    span=abs(expert-center[:,None]).max(axis=1)
    heads=np.einsum('ne,wec->ncw',w,u[:,:15].reshape(1024,5,3).astype(float)/16.)
    rows=np.concatenate([heads*np.maximum(span,1e-6)[:,:,None],center[:,:,None]],axis=-1)
    return rows,int(np.sum(span<1e-6))


def corners(s0,s1,ideal,actual):
    out=[]
    for mask in range(8):
        h=s1 if mask&1 else s0
        rows=actual if mask&2 else ideal
        product=h[:,None,:].astype(float)*rows[:,:,:-1].astype(float)
        bias=rows[:,:,-1]
        if mask&4:
            value=(np.sum(product.astype('<f4'),axis=-1,dtype='<f4')+bias).astype('<f4')
        else:
            value=np.sum(product,axis=-1)+bias.astype(float)
        out.append(value)
    return np.stack(out,axis=-2).reshape(-1,3,2,8,3)


def stage(model,source,records,name,issued,forecast,path):
    group,ids,data=prefixes(records,source,name)
    record=issued['parts'][name]
    check(sha(ids.tobytes())==record['indices'] and sha(data.tobytes())==record['prefix'],'data')
    u=model.tensor('input_projection.weight')
    b=model.tensor('input_projection.bias')
    digest={key:sha256() for key in record['anchor']}
    alls=[]
    coeff=[]
    diagnostics=[dict(origins=0,clips=np.zeros((2,5),dtype='i8'),total=0) for _ in HORIZONS]
    floor=0
    for j in range(0,len(ids),BATCH):
        p=data[j:j+BATCH]
        guesses,expert,w,center=samples(p)
        z=forecast[j:j+BATCH]
        check(np.array_equal(guesses[:,:,:,1:],z[:,:,:,1:]),'candidate order')
        tensor,artifact=prepare(expert,w,center,u)
        ideal,small=row_and_scale(expert,w,center,u)
        check(np.array_equal(ideal.astype('<f4').view('<u4'),artifact.view('<u4')),'row quantization')
        with path.open('wb') as f:
            f.write(artifact.tobytes())
            f.flush()
            os.fsync(f.fileno())
        loaded=np.fromfile(path,dtype='<f4').reshape(artifact.shape)
        check(np.array_equal(loaded.view('<u4'),artifact.view('<u4')),'byte identity')
        s0=tensor[:,0]@u.T+b
        hx,heads,_=model.forward(tensor)
        check(len(model.used)==208 and model.last_digest==PARENT,'forward')
        allvals=corners(s0,hx[:,0],ideal,loaded)
        check(np.array_equal(allvals[:,:,:,7],z[:,:,:,0]),'replayed issued')
        floor+=small
        for key,value in [('inputs',tensor),('patches',loaded),('hidden',hx),
                          ('heads',np.concatenate(list(heads.values()),axis=-1)),('mixing',w)]:
            digest[key].update(value.tobytes())
        W=w.reshape(-1,3,2,5)
        for k,h in enumerate(HORIZONS):
            source_w,entry=calibration(p,h)
            check(np.array_equal(W[:,k],source_w),'calibration loss')
            current=diagnostics[k]
            current['origins']=entry['origins']
            current['clips']+=entry['clips']
            current['total']+=entry['total']
        alls.append(allvals)
        coeff.append(W)
    check({k:v.hexdigest() for k,v in digest.items()}==record['anchor'],'activation binding')
    return np.concatenate(alls),np.concatenate(coeff),dict(
        retained=len(group),skipped_after_selection=0,fallback=0,
        scale_floor_axes=floor,calibration=[dict(t,clips=t['clips'].tolist()) for t in diagnostics])


def summarize(report,name):
    # W x horizon x sensor x method, normalized per participant.
    x=report.mean(axis=0)
    return dict(name=name,mean=float(x.mean()),by_task=x.tolist())


def losses(y,z,corners,w,group):
    candidates=z[:,:,:,1:6]
    direct=np.concatenate((z,corners),axis=-2)
    error=((direct-y[:,:,:,None])**2).sum(axis=-1)
    refs=error[:,:,:,3]
    costs=[]
    attributes=[]
    residual=[]
    for method,weights,j in [('equal',np.full_like(w,.2),8),('history',w,12)]:
        cost=weights*error[:,:,:,1:6]
        credit=weights*((candidates-z[:,:,:,j:j+1])**2).sum(axis=-1)
        terms=cost-credit
        residual.append(np.max(abs(terms.sum(axis=3)-error[:,:,:,j])))
        attributes.append(np.concatenate([cost,credit],axis=3))
    check(max(residual)<1e-10,'weighted square identity')
    errors=np.concatenate([error,*attributes],axis=3)
    for owner in sorted(set(group)):
        subset=group==owner
        divisors=np.maximum(1e-12,refs[subset].sum(axis=0))
        costs.append(errors[subset].sum(axis=0)/divisors[:,:,None])
    return np.stack(costs),float(max(residual))

def shapley(c):
    effect=np.zeros(c.shape[:-1]+(3,))
    for order in permutations((0,1,2)):
        mask=0
        for i in order:
            new=mask|(1<<i)
            effect[...,i]+=(c[...,new]-c[...,mask])/6
            mask=new
    check(np.max(abs(effect.sum(axis=-1)-(c[...,7]-c[...,0])))<1e-12,'efficiency')
    return effect


def report(repo,weights,paths,private):
    check(sha((OUT/'DIAGNOSTIC.md').read_bytes())==DIAGNOSTIC,'scope')
    source=(OUT/'RESULT.json').read_bytes()
    old=json.loads(source)
    check(old['issued']==ISSUED,'prior scores')
    records=catalog(repo)
    locked,forecasts=frozen(private)
    sys.path.insert(0,str(repo.resolve()))
    model=cache_model(weights)
    parts={}
    credit=[]
    terms=[]
    with TemporaryDirectory() as folder:
        for name,root in zip(SPLITS,paths,strict=True):
            z=forecasts[name]
            branches,w,summary=stage(model,root,records,name,locked,z,Path(folder)/'rows.f32')
            group,x=load(records,root,name,locked['parts'][name])
            y=x[:,[96,103,127]]
            check(sha(y.tobytes())==old['parts'][name]['target_sha256'],'targets')
            table,res=losses(y,z,branches,w,group)
            parts[name]=dict(summary,largest_point_identity_residual=res)
            credit.extend([w[group==i].mean(axis=0) for i in sorted(set(group))])
            terms.append(table)
    full=np.concatenate(terms)
    check(full.shape==(30,3,2,41),'all rows')
    for j,k in enumerate(METHODS):
        check(abs(full[...,j].mean()-old['score']['methods'][k]['loss'])<1e-12,k)
    mixed={}
    for k,idx,offset in [('equal',8,21),('history',12,31)]:
        penalties=full[...,offset:offset+5]
        discount=full[...,offset+5:offset+10]
        gap=np.max(abs((penalties-discount).sum(axis=-1)-full[...,idx]))
        check(gap<1e-12,'dispersion')
        mixed[k]=dict(candidate_cost=penalties.mean((0,1,2)).tolist(),
                      dispersion=discount.mean((0,1,2)).tolist(),weighted_cost=float(penalties.sum(-1).mean()),
                      total_dispersion=float(discount.sum(-1).mean()),residual=float(gap))
    vertices=full[...,13:21]
    delta=shapley(vertices)
    labels=('joint_soft','equal','analytic','project','trunk','f32_rows','f32_arithmetic')
    sequence=[]
    previous=None
    for index,name in zip((5,8,12,13,14,16,20),labels):
        current=full[...,index]
        info=summarize(current,name)
        if previous is not None:
            info['change']=float((current-previous).mean())
        sequence.append(info)
        previous=current
    weights_by_subject=np.stack(credit)
    return dict(result=sha(source),diagnostic=DIAGNOSTIC,parts=parts,
                candidate_names=METHODS[1:6],average_weight=weights_by_subject.mean((0,1,2)).tolist(),
                average_weight_by_task=weights_by_subject.mean(axis=0).tolist(),mixtures=mixed,
                sequence=sequence,order_averaged=[summarize(delta[...,j],k) for j,k in enumerate(NAMES)],
                bit_order=NAMES,corners=vertices.mean((0,1,2)).tolist(),
                physical_vs_joint=float((full[...,0]-full[...,5]).mean()),
                physical_vs_analytic=float((full[...,0]-full[...,12]).mean()),
                posthoc=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','weights','train','test','private'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    print(json.dumps(report(a.repo,a.weights,[a.train,a.test],a.private),indent=2,sort_keys=True,allow_nan=False))
