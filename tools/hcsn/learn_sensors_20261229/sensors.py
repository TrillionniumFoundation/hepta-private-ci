"""Prefix-only UCI HAR vector forecasts. Target scanning lives in a different program."""
import os
for variable in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'

import argparse
from copy import copy
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_sensors_20261229'
sys.path.insert(0,str(HERE.parent/'learn_delay_20261229'))
from delay import cache_model,check,sha,np,PARENT
PLAN='1deb5a060f8bfd4939affb5f890f9df3a77124bb5f0cbc67686b9ddb484c165c'
SOURCES='eb60fb3d95b956bf68277e4f48d9401b1e91953f7a20829eb0f4c42bf74a5c04'
HORIZONS=(1,8,32)
METHODS=('physical','last','damped','mean','var4','joint_soft','nearest','own_soft',
         'equal','own_mix','aux_reverse','feedback_reverse','analytic')
AXES=tuple(x+'_'+k for x in ('total_acc','body_gyro') for k in 'xyz')
BATCH=48


def blob(records,path,name):
    body=(path/name).read_bytes()
    expect,n=records[name]
    check(len(body)==n and sha1(b'blob '+str(n).encode()+b'\0'+body).hexdigest()==expect,'source '+name)
    return body


def catalog(repo):
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN,'scope')
    raw=(repo/'research/hcsn_motion2_20261228/sources.json').read_bytes()
    check(sha(raw)==SOURCES,'pinned source list')
    return json.loads(raw)['blobs']


def selection(records,root,split):
    source=blob(records,root,f'{split}/subject_{split}.txt')
    ids=np.array(list(map(int,source.splitlines())))
    check(len(ids)==dict(train=7352,test=2947)[split] and len(set(ids))==dict(train=21,test=9)[split],
          'participant order')
    selected=sorted(i for owner in sorted(set(ids)) for i in np.flatnonzero(ids==owner)[::3])
    return ids[selected],np.array(selected,dtype='<i8'),len(ids)


def axis_name(split,key):
    return f'{split}/Inertial Signals/{key}_{split}.txt'


def prefix_line(text):
    # Split at most 96 times. Never convert the held suffix to numerical values.
    items=text.split(None,96)
    check(len(items)==97,'prefix only')
    return list(map(float,items[:96]))


def prefixes(records,root,split):
    people,ids,n=selection(records,root,split)
    x=np.empty((len(ids),96,6),dtype='<f8')
    for k,key in enumerate(AXES):
        lines=blob(records,root,axis_name(split,key)).splitlines()
        check(len(lines)==n,'window count')
        x[:,:,k]=[prefix_line(lines[q]) for q in ids]
    check(np.isfinite(x).all(),'finite observations')
    return people,ids,x.reshape(-1,96,2,3)


def var4(x,h,mu,variance):
    n,t=x.shape[:2]
    root=np.sqrt(variance)
    z=(x-mu[:,None])/root[:,None,:,None]
    end=np.arange(4,t-h+1)
    features=z[:,end[:,None]+np.arange(-4,0)]
    a=features.transpose(0,3,1,2,4).reshape(n,2,len(end),12)
    y=z[:,end+h-1].transpose(0,2,1,3)
    at=a.swapaxes(2,3)
    solution=np.linalg.solve(at@a+np.eye(12),at@y)
    present=z[:,-4:].transpose(0,2,1,3).reshape(n,2,1,12)
    return mu+root[:,:,None]*(present@solution)[:,:,0]


def offsets(x,h,var):
    n,t=x.shape[:2]
    lag=np.arange(h,t-11)
    index=t-lag
    check((index>=12).all() and (index+h<=t).all(),'causal segment')
    def distance(a):
        gap=a[:,None,-12:]-a[:,index[:,None]+np.arange(-12,0)]
        return np.mean(gap*gap,axis=(2,4))/var[:,None]
    own=distance(x)
    joint=np.repeat(own.mean(axis=2,keepdims=True),2,axis=2)
    other=(own+distance(x[:,::-1])[:,:,::-1])*.5
    historical=x[:,index+h-1]
    corrected=historical+np.exp(-h/4)*(x[:,None,-1]-x[:,index-1])
    def mix(d):
        u=(d+1/32)**-3
        return ((u/u.sum(1,keepdims=True))[...,None]*corrected).sum(axis=1)
    nearest=historical[np.arange(n),joint[:,:,0].argmin(axis=1)]
    return mix(joint),mix(own),mix(other),nearest


def options(x,h):
    check(x.shape[2:]==(2,3) and 48<=len(x[0])<=96 and h in HORIZONS,'input')
    mu=x.mean(axis=1)
    v=np.mean((x-mu[:,None])**2,axis=(1,3))+1.e-8
    last=x[:,-1]
    motion=last+np.exp(-h/2)*(last-x[:,-2])
    ar=var4(x,h,mu,v)
    shared,own,reverse,nearest=offsets(x,h,v)
    experts=np.stack((last,motion,mu,ar,shared),axis=2)
    variants=np.repeat(experts[None],3,axis=0)
    variants[1,:,:,4]=own
    variants[2,:,:,4]=reverse
    return variants,v,nearest


def fit_weights(previous,v,targets):
    # All horizons in each calibration segment end within the prefix.
    normalized=np.mean((previous-targets[:,:,:,None,:])**2,axis=-1)/v[:,:,:,None]
    loss=normalized.clip(0.,4.).mean(0)
    weights=(loss+1/64)**-2
    return weights/weights.sum(2,keepdims=True)


def candidates(prefix,h):
    origins=np.arange(48,97-h,4)
    history=[options(prefix[:,:t],h)[:2] for t in origins]
    x=np.stack([row[0] for row in history])
    var=np.stack([row[1] for row in history])
    y=prefix[:,origins+h-1].transpose(1,0,2,3)
    values,_,nearest=options(prefix,h)
    fitted=[fit_weights(x[:,i],var,y) for i in range(3)]
    aligned=values[0]
    wrong=fit_weights(x[:,0],var,y[::-1])
    def combine(a,w):
        return (a*w[:,:,:,None]).sum(axis=2)
    guesses=np.stack([np.zeros_like(nearest),*(aligned[:,:,k] for k in range(5)),
        nearest,values[1,:,:,4],aligned.mean(axis=2),combine(values[1],fitted[1]),
        combine(values[2],fitted[2]),combine(aligned,wrong),combine(aligned,fitted[0])],axis=2)
    check(guesses.shape==(len(prefix),2,len(METHODS),3),'forecast count')
    return guesses,aligned,fitted[0]


def samples(prefix):
    packs=[candidates(prefix,h) for h in HORIZONS]
    guesses,expert,w=[np.stack(items,axis=1) for items in zip(*packs)]
    means=np.broadcast_to(prefix.mean(1)[:,None],expert.shape[:3]+(3,))
    return guesses,expert.reshape(-1,5,3),w.reshape(-1,5),means.reshape(-1,3)


def prepare(expert,w,center,u):
    from tools.hcsn.standalone_20261228.hcsn import encode
    s=np.maximum(abs(expert-center[:,None]).max(axis=1),1.e-6)
    features=np.zeros((len(expert),16),dtype='<f4')
    features[:,:15]=((expert-center[:,None])/s[:,None]).reshape(-1,15)
    check(np.isfinite(features).all() and abs(features).max()<=1.,'normalized event')
    x=encode(features)[:,None]
    row=np.einsum('ne,wec->ncw',w,u[:,:15].reshape(1024,5,3).astype(float)/16.)
    physical=np.concatenate((row*s[:,:,None],center[:,:,None]),axis=-1).astype('<f4')
    check(np.isfinite(physical).all() and physical.shape==(len(expert),3,1025),'bounded PRED')
    return x,physical


def full_first(model,x,rows,h,terminal,issued):
    # The cache is read only. The child replaces copies of exactly two tensors.
    child=copy(model)
    child.cache=dict(model.cache)
    child.used=set()
    child.modified=set()
    child.expected=None
    for name,values in [('heads.PRED.weight',rows[0,:,:-1]),('heads.PRED.bias',rows[0,:,-1])]:
        replacement=child.cache[name].copy()
        replacement[:3]=values
        replacement.flags.writeable=False
        child.cache[name]=replacement
    u,a,v=child.forward(x)
    check(len(child.used)==208 and np.array_equal(u,h) and np.array_equal(v,terminal),'child')
    diff=float(abs(a['PRED'][0,0,:3]-issued[0]).max())
    check(diff<1e-4 and child.last_digest!=model.last_digest,'child output')
    return dict(full_child=child.last_digest,peak_first_readout=diff,unchanged_hidden=True)


def measure(repo,weights,sources,private):
    sys.path.insert(0,str(repo.resolve()))
    records=catalog(repo)
    model=cache_model(weights)
    check(model.expected==PARENT and model.width==1024,'first-drive 0.1B')
    u=model.tensor('input_projection.weight')
    bias=model.tensor('input_projection.bias')
    gram=u.astype(float).T@u.astype(float)
    check(np.max(abs(gram-16*np.eye(32)))<1.e-5 and not np.any(bias),'projection')
    parent=np.column_stack((model.tensor('heads.PRED.weight'),model.tensor('heads.PRED.bias')))[:3]
    subjects=set()
    reports={}
    passes=0
    first=None
    with TemporaryDirectory() as scratch:
        scratch=Path(scratch)
        private.mkdir(parents=True,exist_ok=True)
        for split,source in zip(('train','test'),sources):
            people,ids,data=prefixes(records,source,split)
            check(subjects.isdisjoint(people),'participant overlap')
            subjects.update(people)
            out=[]
            dig={key:sha256() for key in ('inputs','patches','hidden','heads','mixing')}
            written=changed=0
            for begin in range(0,len(ids),BATCH):
                prefix=data[begin:begin+BATCH]
                predictions,experts,coefficients,center=samples(prefix)
                inputs,artifact=prepare(experts,coefficients,center,u)
                path=scratch/'pred.f32'
                with path.open('wb') as f:
                    f.write(artifact.tobytes())
                    f.flush()
                    os.fsync(f.fileno())
                rows=np.fromfile(path,dtype='<f4').reshape(artifact.shape)
                check(np.array_equal(rows.view('<u4'),artifact.view('<u4')),'row round trip')
                written+=rows.nbytes
                changed+=int((rows.view('<u4')!=parent.view('<u4')).sum())
                hidden,heads,terminal=model.forward(inputs)
                check(model.last_digest==PARENT and len(model.used)==208,'complete forward')
                passes+=1
                issued=np.sum(rows[:,:,:-1]*hidden[:,0,None,:],axis=-1,dtype='<f4')+rows[:,:,-1]
                check(np.isfinite(issued).all(),'readout')
                if first is None:
                    first=full_first(model,inputs,rows,hidden,terminal,issued)
                predictions[:,:,:,0,:]=issued.reshape(len(prefix),3,2,3)
                out.append(predictions)
                for key,value in [('inputs',inputs),('patches',rows),('hidden',hidden),
                                  ('heads',np.concatenate(list(heads.values()),axis=-1)),
                                  ('mixing',coefficients)]:
                    dig[key].update(value.tobytes())
            values=np.concatenate(out)
            check(values.shape==(len(ids),3,2,len(METHODS),3),'store')
            with (private/(split+'.f64')).open('xb') as f:
                f.write(values.tobytes())
            reports[split]=dict(persons=len(set(people)),windows=len(ids),indices=sha(ids.tobytes()),
                bytes=values.nbytes,predictions=sha(values.tobytes()),prefix=sha(data.tobytes()),
                per_method={k:sha(values[:,:,:,i].tobytes()) for i,k in enumerate(METHODS)},
                absolute_gap_to_analytic=float(abs(values[:,:,:,0]-values[:,:,:,-1]).max()),
                anchor={k:v.hexdigest() for k,v in dig.items()},changed_scalars=changed,physical_bytes=written)
    check(len(subjects)==30,'subject total')
    return dict(plan=PLAN,source_sha256=SOURCES,methods=METHODS,parts=reports,parent=model.receipt(),
                horizons=HORIZONS,batch=BATCH,base_passes=passes,child=first,
                target_read=False,activity_labels=False,online=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','train','test','private'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(measure(a.repo,a.weights,[a.train,a.test],a.private),sort_keys=True,indent=2))
