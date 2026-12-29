"""Open held frames only after both complete prediction sets pass the blind seal."""
import argparse
import json
from pathlib import Path
from sensors import AXES, BATCH, HERE, HORIZONS, METHODS, OUT, PLAN, SOURCES
from sensors import axis_name, blob, catalog, check, np, selection, sha

ISSUED='ef2585195e794a8e8a1a77fbe37f51396a46f71590b5ab2bb92d1f44afac845c'
SPLITS=('train','test')
EPS=1e-10
H=3
S=2
M=len(METHODS)
SEED=960128


def frozen(private):
    snap=(OUT/'ISSUED.json').read_bytes()
    check(sha(snap)==ISSUED,'blind prediction pin')
    lock=json.loads(snap)
    check(lock['plan']==PLAN and lock['source_sha256']==SOURCES and lock['batch']==BATCH and
          not lock['target_read'] and not lock['activity_labels'],'issue scope')
    check(tuple(lock['methods'])==METHODS and tuple(lock['horizons'])==HORIZONS,'method order')
    forecast={}
    for name in SPLITS:
        record=lock['parts'][name]
        raw=(private/(name+'.f64')).read_bytes()
        check(sha(raw)==record['predictions'] and len(raw)==record['bytes'],'prediction seal '+name)
        vector=np.frombuffer(raw,dtype='<f8').reshape(record['windows'],H,S,M,3)
        check(np.isfinite(vector).all(),'not finite')
        for i,k in enumerate(METHODS):
            check(sha(vector[:,:,:,i].tobytes())==record['per_method'][k],'method pin '+k)
        forecast[name]=vector
    return lock,forecast


def load(records,root,name,lock):
    people,ids,n=selection(records,root,name)
    check(sha(ids.tobytes())==lock['indices'] and len(ids)==lock['windows'],'row selection')
    x=np.empty((len(ids),128,6),dtype='<f8')
    for k,axis in enumerate(AXES):
        lines=blob(records,root,axis_name(name,axis)).splitlines()
        check(len(lines)==n,'source count')
        x[:,:,k]=[list(map(float,lines[i].split())) for i in ids]
    check(np.isfinite(x).all() and sha(x[:,:96].tobytes())==lock['prefix'],'source prefix')
    return people,x.reshape(-1,128,S,3)


def overlap(blocks):
    head=set()
    tail=set()
    whole=[]
    for block in blocks:
        check(block.shape[1:]==(128,S,3),'shape')
        clean=np.where(block==0.,0.,block).astype('<f8')
        head.update(sha(win[:64].tobytes()) for win in clean)
        tail.update(sha(win[-64:].tobytes()) for win in clean)
        whole.append(set(sha(win.tobytes()) for win in clean))
    return dict(matched_head_tail=len(head&tail),cross_split_duplicates=len(whole[0]&whole[1]),
                passed=not (head&tail or whole[0]&whole[1]))


def loss_by_person(error,group):
    denominator=METHODS.index('mean')
    summary=[]
    for i in sorted(set(group)):
        sq=(error[group==i]**2).sum(axis=(0,-1))
        divisor=np.maximum(sq[:,:,denominator],1e-12)
        check(sq.shape==(H,S,M) and np.isfinite(sq).all(),'error totals')
        summary.append(sq/divisor[:,:,None])
    return np.stack(summary)


def compare(a,b,sample):
    gain=b-a
    remaining=(gain.sum()-gain)/(len(gain)-1)
    win=int((gain>EPS).sum())
    lose=int((gain< -EPS).sum())
    lower,upper=np.quantile(gain[sample].mean(axis=1),[.025,.975])
    return dict(wins=win,losses=lose,ties=len(gain)-win-lose,mean_improvement=float(gain.mean()),
                min_excluding_one=float(remaining.min()),bootstrap95=[float(lower),float(upper)],
                passes=bool(win>=16 and gain.mean()>EPS and remaining.min()>EPS),
                participant_differences=gain.tolist())


def report(errors,people,isolated):
    check(set(people)==set(SPLITS) and set(people['train']).isdisjoint(people['test']),'groups')
    by_split={s:loss_by_person(errors[s],people[s]) for s in SPLITS}
    table=np.concatenate([by_split[s] for s in SPLITS])
    check(table.shape==(30,3,2,M),'participants')
    per_person=table.mean(axis=(1,2))
    per_sensor=table.mean(axis=(0,1))
    per_horizon=table.mean(axis=(0,2))
    per_task=table.mean(axis=0)
    split_mean=np.stack([by_split[s].mean(axis=(0,1,2)) for s in SPLITS])
    rmse=np.sqrt(np.mean(np.concatenate([errors[s] for s in SPLITS])**2,axis=(0,-1)))
    rng=np.random.Generator(np.random.PCG64(SEED))
    sample=rng.integers(0,len(table),size=(20_000,len(table)))
    methods={}
    for j,name in enumerate(METHODS):
        methods[name]=dict(loss=float(per_person[:,j].mean()),by_split=split_mean[:,j].tolist(),
            by_sensor=per_sensor[:,j].tolist(),by_horizon=per_horizon[:,j].tolist(),
            by_task=per_task[:,:,j].tolist(),rmse=rmse[:,:,j].tolist())
        if j:
            methods[name]['comparison']=compare(per_person[:,0],per_person[:,j],sample)
    timing=all(methods[k]['comparison']['passes'] for k in ('own_mix','aux_reverse','feedback_reverse'))
    extra=all(methods[k]['comparison']['passes'] for k in METHODS[1:])
    margins={k:float((v[:,1:]-v[:,0:1]).min()) for k,v in
             [('split',split_mean),('sensor',per_sensor),('horizon',per_horizon)]}
    return dict(methods=methods,splits=list(SPLITS),sensors=['total_acc','body_gyro'],
                horizons=list(HORIZONS),participant_order='train ascending then test ascending',
                subgroup_worst_improvements=margins,all_methods=extra,timing=timing,
                cross_task=bool(isolated and timing and extra and min(margins.values())>EPS))


def evaluate(repo,paths,private):
    records=catalog(repo)
    lock,forecasts=frozen(private)
    obs={}
    people={}
    errors={}
    receipts={}
    for s,source in zip(SPLITS,paths,strict=True):
        people[s],x=load(records,source,s,lock['parts'][s])
        obs[s]=x
        last=x[:,95]
        mean=x[:,:96].mean(axis=1)
        expected=forecasts[s]
        check(np.array_equal(expected[:,:,:,1],np.broadcast_to(last[:,None],expected[:,:,:,1].shape)),'baseline last')
        check(np.allclose(expected[:,:,:,3],mean[:,None],atol=1e-12,rtol=0.),'baseline mean')
        targets=x[:,np.array(HORIZONS)+95]
        errors[s]=expected-targets[:,:,:,None]
        receipts[s]=dict(target_sha256=sha(targets.tobytes()),windows=len(x),
                         subjects=len(set(people[s])),predictions=sha(expected.tobytes()))
    audit=overlap([obs[s] for s in SPLITS])
    result=report(errors,people,audit['passed'])
    return dict(plan=PLAN,issued=ISSUED,parts=receipts,overlap=audit,score=result,
                deployment=False,raw_sensor_causality_established=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','train','test','private'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(evaluate(a.repo,[a.train,a.test],a.private),indent=2,sort_keys=True,allow_nan=False))
