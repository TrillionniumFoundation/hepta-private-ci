"""Numerical full-body replay. Only decoded packet components enter the staged path."""
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from simulate import parser
from carrier import (Q24,FULL,PLAN,modules,cases,codec,generator,sha,scripts,require,
                     basis,dig,original,LEX)
from weights import Model,Bank
from tools.hcsn.renewal_evidence_20261228.runtime import scan

GAP=1.e-4


def peak(a,b):
    return float(np.max(abs(a.astype(float)-b.astype(float))))


def transfer(coder,x,q,alternate=False):
    components=generator(x,q,len(x),alternate)
    stream=sha256()
    mixed=[]
    terms=[]
    ctrl=[]
    for i in range(0,len(x),192):
        packet=coder.synthesize(*(u[i:i+192] for u in components))
        stream.update(packet.tobytes())
        fields,h=coder.unpack_packet(packet)
        mask,first,second,idx,keys,events=fields
        mixed.append(h)
        terms.append(np.column_stack((np.ones(len(h)),mask,np.sqrt(74.-mask.sum(axis=1)))))
        ctrl.append(events)
    decoded=np.vstack(terms)
    require(np.array_equal(x,decoded),'recovered mask')
    return decoded,np.vstack(ctrl),np.vstack(mixed),stream.hexdigest()


def run_body(model,c,data,compressed):
    t=perf_counter_ns()
    model.used.clear()
    if compressed:
        u,rev=np.unique(data,axis=0,return_inverse=True)
        h=(np.sqrt(1024/75.)*(u@c[:,773:848].T)).astype('<f4')
    else:
        h=data.copy()
        rev=np.arange(len(data))
    layers=[]
    for j in range(24):
        def affine(x,k):
            w,b=model.pair(f'blocks.{j}.{k}')
            return x@w.T+b
        z=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
        d,tau,g=[affine(z,k) for k in ['drive','time','gate']]
        p=scan(d[:,None],tau[:,None])[0][:,0]
        h=h+model.cfg.effective_residual_scale*affine(p/(1+np.exp(-g)),'out')
        layers.append(dig(h))
    require(len(model.used)==192 and np.isfinite(h).all(),'body')
    scores=(h@c[:,922:999])[rev.ravel()]
    return scores,dict(scores=dig(scores),layers=layers,distinct=len(h),
                       selections=dig(np.argmax(scores,axis=1).astype('u1')),
                       elapsed_ns=perf_counter_ns()-t)


def compare(a,b):
    rank=np.argsort(-a,axis=1,kind='stable')
    i=np.arange(len(a))
    gaps=a[i,rank[:,0]]-a[i,rank[:,1]]
    changed=rank[:,0]!=np.argmax(b,axis=1)
    return dict(choices=int(changed.sum()),away=int((changed&(gaps>GAP)).sum()),
                scores_changed=int(np.count_nonzero(a!=b)),max_error=peak(a,b),
                passed=bool(not changed.any() and peak(a,b)<=GAP))


def event(model,q,legal):
    t=perf_counter_ns()
    model.used.clear()
    h,heads,states=model.forward(q.astype('<f4')/np.float32(Q24))
    require(len(model.used)==208,'control coverage')
    acts=original.proposals(heads,legal)
    end=np.asarray(states)
    return (h,heads,end,acts),dict(hidden=dig(h),heads={k:dig(v) for k,v in heads.items()},
           terminal=dig(end),actions=dig(acts.astype('u1')),input=dig(q),elapsed_ns=perf_counter_ns()-t)


def comparison(a,b):
    h,r,states,acts=a
    x,new,next_state,other=b
    diff={k:peak(r[k],new[k]) for k in r}
    changes=int(np.count_nonzero(acts!=other))
    return dict(heads=diff,state=peak(states,next_state),hidden=peak(h,x),
                changed=changes,passed=bool(changes==0 and max(diff.values())<=GAP))


def run(args):
    start=perf_counter_ns()
    j,ctr=modules(args)
    c=basis(1024)
    coder=codec(j,c)
    x=cases(args.data)
    q,legal=ctr.events()
    saved=json.loads((args.report/'MEMORY.json').read_bytes())
    before=json.loads((args.interior/'TRAJECTORY.json').read_bytes())
    require(saved['program']==scripts('carrier','weights','simulate') and saved['protocol']==PLAN,
            'memory record')
    checked={item['revision']:item for item in saved['checks']}
    reports={}
    with Model(args) as model:
        require(model.full_hash()==saved['base'],'base')
        reference,ref_info=run_body(model,c,x,True)
        require(ref_info['scores']==before['score_sha256']['full'] and
                ref_info['layers']==before['details']['full']['trace'],'interior parent replay')
        old,ref_control=event(model,q,legal)
        bank=Bank(model,c,None)
        for v in FULL:
            item=checked[v]
            bank.restore_readonly(args.work/f'{v}.bin',item)
            require(model.full_hash()==item['model'],'active weights')
            t=perf_counter_ns()
            decoded,events,mixed,frame=transfer(coder,x,q)
            require(frame==item['observation']['carrier'],'same carrier')
            info=dict(version=v,model=item['model'],packets=len(x),carrier=frame,
                      decoded=dig(decoded),carrier_ns=perf_counter_ns()-t)
            actual,info['intent']=run_body(model,c,decoded,True)
            info['delta']=compare(reference,actual)
            recovered=events[:32].reshape(q.shape)
            require(np.array_equal(q,recovered),'control')
            now,info['events']=event(model,recovered,legal)
            info['control_delta']=comparison(old,now)
            if v==240:
                other,_,_,identity=transfer(coder,x,q,True)
                require(identity==item['alternate']['carrier'] and
                        np.array_equal(decoded,other),'changed nuisance')
                info['other_carrier']=identity
                repeat,info['other_intent']=run_body(model,c,other,True)
                require(np.array_equal(repeat,actual),'same masks')
                failure,info['raw_intent']=run_body(model,c,mixed,False)
                info['raw_delta']=compare(actual,failure)
            reports[v]=info
    return dict(parent=ref_info,control=ref_control,checks=reports,samples=len(x),gap=GAP,
                elapsed_ns=perf_counter_ns()-start,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                scripts=scripts('phase'),memory=sha(args.report/'MEMORY.json'))


if __name__=='__main__':
    print(json.dumps(run(parser().parse_args()),indent=2,allow_nan=False,sort_keys=True))
