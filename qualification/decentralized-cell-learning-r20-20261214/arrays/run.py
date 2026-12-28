"""Offline, deterministic retail array experiment, only totals are written."""
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[var]='1'
from reader import *
from baseline import baseline
MODES=('full','fixed','preserve','flat','mute')
METRICS=('proposed','order','pay','length','members','member_order','new_members','exact','bags','pairs')
def audit(tau,folds,old):
    mask,tefold,pred=folds
    snapshots=[];labels=[];guard=Counter()
    for messages,frames in events(tau):
        guard.update(episodes=1,checks=len(frames))
        snapshots.extend(frames[:-1])
        for row in calls(messages)[:-1]:
            assert TOOLS[d.y[len(labels)]]==(row[0] if row else '')
            labels.append(answer(row))
    assert len(labels)==len(snapshots)==N
    print('prefixes passed',file=sys.stderr,flush=True)
    trained=np.isin(d.y,IDS)&mask.any(0)
    required=np.flatnonzero(trained|np.isin(pred,IDS))
    # Memoize features only for rows needed for at least one training or inference pass.
    graphs={i:graph(snapshots[i])for i in required}
    mutes={i:graph(snapshots[i],mute=True)for i in required}
    print('graphs ready',file=sys.stderr,flush=True)
    results=[];new=old.copy()
    for f in range(20):
        tr=np.flatnonzero(mask[f]);te=np.flatnonzero(tefold==f)
        assert not np.intersect1d(d.owner[tr],d.owner[te]).size
        assert not np.intersect1d(d.source[tr],d.source[te]).size
        summaries={};out={};known={};card={}
        for cls in IDS:
            rows=tr[d.y[tr]==cls]
            model=fit(rows,graphs,labels);quiet=fit(rows,mutes,labels)
            assert model and quiet
            known[cls]={tuple(leaves(labels[j])) for j in rows}
            card[cls]={len(labels[j]['item_ids'])for j in rows}
            for i in te[pred[te]==cls]:
                out[i]={name:propose(quiet if name=='mute' else model,
                     mutes[i] if name=='mute' else graph(snapshots[i],unlinked=True) if name=='flat' else graphs[i],
                     name) for name in MODES}
        for i in te:
            if i in out:new[i]=False
            t=d.y[i]
            if t not in IDS:continue
            y=labels[i];hit=bool(t==pred[i])
            multiple=len(y['item_ids'])>1
            bands=['all','paired' if 'new_item_ids'in y else 'one','multiple' if multiple else 'single']
            fresh=tuple(leaves(y)) not in known[t]
            unusual=len(y['item_ids'])not in card[t]
            possible=bool(hit and covered(graphs[i],y))
            m=Counter(count=1,matched=int(hit),old=int(old[i]),cover=int(possible),
                      unseen=int(fresh),new_length=int(unusual))
            for name in MODES:
                row=out[i][name]if hit else None
                stats=measures(y,row)
                exact=bool(stats['exact'])
                if name!='flat':assert not exact or possible
                if name=='full':
                    new[i]=exact
                    m.update(unseen_hits=int(exact and fresh),new_len_hits=int(exact and unusual))
                    m.update({k:stats[k] for k in METRICS})
                else:m[name]=int(exact)
            for k in bands:summaries.setdefault(k,Counter()).update(m)
        emitted={i for i in out if out[i]['full'] is not None}
        summaries['route']=Counter(named=len(out),proposed=len(emitted),wait=sum(int(not d.y[i])for i in emitted),
                            wrong=sum(int(pred[i]!=d.y[i]) for i in emitted))
        results.append(summaries)
        print(f,file=sys.stderr,flush=True)
    totals=aggregate(results)
    x=totals['all']
    assert new.sum()==old.sum()+x['exact']-x['old']
    assert x['proposed']+totals['route']['wrong']==totals['route']['proposed']
    pins=[D/p for p in ('run.py','baseline.py','reader.py','relations.py','design.md')]
    pins.extend(A/p for p in ('experiment.py','guard.py','folds.py','spans.py','results.json'))
    return dict(guard=guard,totals=totals,folds=results,source=[aggregate(results[i:i+5]) for i in range(0,20,5)],
       paired=paired(old,new),updated=int(new.sum()),pins={p.name:sha(p.read_bytes()) for p in pins})
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    root=Path(sys.argv[1])
    folds=split(root)
    print(json.dumps(audit(root,folds,baseline(root,folds)),sort_keys=True,indent=2))
