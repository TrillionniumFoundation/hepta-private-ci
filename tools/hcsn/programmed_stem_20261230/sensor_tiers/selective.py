"""Selective F64 replay of stored F32 keys, with an explicit refusal band."""
from pathlib import Path
import json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from sensor_tiers import scan as F,bank as B
from digit_pipeline.pipeline import check,tag

E32=2.**-14
E64=2.**-33


def certify_norm(x):
    n=np.sum(x.astype('f8')**2,axis=1)
    check(np.isfinite(n).all() and n.max()<1.001)


def statuses(scores,bound):
    gaps=np.diff(np.sort(scores,axis=2),axis=2)
    return gaps.min(2)>2*bound,gaps[:,:,-1]>2*bound


def hybrid(data,weights):
    c=(HERE/'BANK.json').read_bytes()
    check(tag(c)=='dfdffc15c1cecb07df6a7a4e93cc2619d9b28aa49b892cdb43c03555322cdf6c')
    config=json.loads(c)
    reference=json.loads((HERE/'RESULTS.json').read_bytes())['versions']
    audit=json.loads((HERE/'AUDIT.json').read_bytes())['versions']
    panels,_=F.data_panels(data)
    samples=[r for block,_ in panels for r in block]
    y=np.array([x[0] for _,meta in panels for x in meta])
    q=[B.kernel(v) for v in (B.pen_features(np.stack([r.pen for r in samples])/50.-1),
        B.D.optical(np.stack([r.optical for r in samples])),B.D.voice([r.voice for r in samples]))]
    for x in q:
        certify_norm(x)
    offsets=np.r_[0,np.cumsum(np.array(B.ROWS)*B.GROUP)]
    def block(i,check_norm):
        b=(weights/B.name(i)).read_bytes()
        check(tag(b)==config['shards'][i]['sha256'])
        w=np.frombuffer(b,'<f4').reshape(B.SHAPE)
        if check_norm:
            certify_norm(w)
        return w
    def update(x,w,m,z,idx,i,double):
        s,e=offsets[m:m+2]
        values=x@w[s:e].astype('f8').T if double else x@w[s:e].T
        F.inspect_table(values,z,np.array(config['classes'][m])*B.GROUP,i*B.SHAPE[0]+s,idx)
    results={}
    shape=(3,len(samples),10)
    top=np.full(shape,-np.inf,dtype='<f4')
    ids=np.full(shape,-1,dtype='i8')
    for i in range(190):
        w=block(i,True)
        for m,x in enumerate(q):
            update(x,w,m,top[m],ids[m],i,False)
        if i+1 not in B.SIZES:
            continue
        tier=B.SIZES[i+1]
        check(tag(top.tobytes())==reference[tier]['score_digest'])
        check(tag(ids.tobytes())==reference[tier]['key_digest'])
        ranks,leaders=statuses(top.astype('f8'),E32)
        subset=[np.flatnonzero(~r) for r in ranks]
        data64=[x[k].astype('f8') for k,x in zip(subset,q,strict=True)]
        refine=[np.full((len(k),10),-np.inf) for k in subset]
        index=[np.full((len(k),10),-1,dtype='i8') for k in subset]
        used=0
        for j in range(i+1):
            a=block(j,False)
            for m,x in enumerate(data64):
                if len(x):
                    update(x,a,m,refine[m],index[m],j,True)
                    used+=len(x)*B.ROWS[m]*B.GROUP
        mixed=top.astype('f8')
        for m,k in enumerate(subset):
            mixed[m,k]=refine[m]
        valid,leader_valid=statuses(mixed,E64)
        # Fail closed for the entire evaluation if any retained row is ambiguous.
        check(valid.all() and leader_valid.all())
        outcomes,_=F.score(mixed,panels,y,F.S.PulseGate())
        base=audit[tier]['decisions']['f64']
        check(all(p['rank_digest']==r['rank'] and
                  {k:v['sha256'] for k,v in p['controls'].items()}==r['outcomes']
                  for p,r in zip(outcomes,base,strict=True)))
        results[tier]=dict(candidates_for_ranks=[len(k) for k in subset],
            candidates_for_leaders=(~leaders).sum(axis=1).tolist(),
            per_mode_changed_leader=(mixed.argmax(2)!=top.argmax(2)).sum(1).tolist(),
            additional_dot_products=used,total_parent=reference[tier]['dot_products'],
            relative=used/reference[tier]['dot_products'],extra_bytes_read=(i+1)*4*int(np.prod(B.SHAPE)),
            rank_digests=[p['rank_digest'] for p in outcomes],matches_full_f64=True,
            ambiguous=int(np.sum(~valid)))
    return dict(versions=results,eps32=E32,eps64=E64,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(hybrid(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
