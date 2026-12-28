"""Read archived predictions back onto the original grouped rows and account for cost."""
from model import *
from replay import BASELINE,MEMORY
from support import METHODS
import argparse,json

def load(name):
    return json.loads((HERE/(name+'.json')).read_text())

def decode(z,n):
    a=np.frombuffer(bytes.fromhex(z),dtype='u1')
    assert len(a)==n
    return a

def describe(panel,y,group,p,base):
    assert p.shape==base.shape==y.shape and p.min()>=0 and p.max()<=y.max()
    ix=np.unique(group,return_inverse=True)[1]
    delta=(p==y).astype(int)-(base==y)
    num=np.bincount(ix,weights=delta)
    den=np.bincount(ix)
    idx=np.random.default_rng(45673).integers(len(num),size=(5000,len(num)))
    boot=num[idx].sum(1)/den[idx].sum(1)
    row=dict(hits=int(sum(p==y)),gain=int(sum(delta)),positive=int(sum(delta>0)),
             negative=int(sum(delta<0)),change=int(sum(p!=base)),
             cluster_mean=round(float(np.mean(num/den)),7),
             paired_range=[round(float(z),7) for z in np.quantile(boot,[.025,.975])])
    if panel=='digits':
        row['novel_hits']=int(sum((p==y)&(y>=8)))
        row['initial_hits']=int(sum((p==y)&(y<8)))
    else:
        row['false_sends']=int(sum((p!=0)&(y==0)))
        row['missed_sends']=int(sum((p==0)&(y!=0)))
        row['action_hits']=int(sum((p==y)&(y!=0)))
        row['source_gain']=[int(delta[d.source==j].sum()) for j in range(4)]
    return row

def first(panel):
    x,y,folds,group=cases(panel)
    raw=load(panel)
    assert len(raw)==len(folds)
    assert np.array_equal(np.sort(np.concatenate([te for _,_,te in folds])),np.arange(len(y)))
    pred={name:np.full(len(x),-1) for name in BASELINE+MEMORY}
    upper={}
    for (f,parts,te),ref in zip(folds,raw):
        assert ref['old']==len(parts[0]) and ref['new']==sum(map(len,parts[1:]))
        assert ref['test']==len(te) and ref['fold']==f and ref['panel']==panel
        for k,v in ref['upper'].items():upper[k]=upper.get(k,0)+v
        for name,col in pred.items():
            z=ref['models'][name]
            col[te]=decode(z['held_pred'],len(te))
            assert z['hits']==(col[te]==y[te]).sum()
            assert len(z['weights'])==5
            if name in MEMORY:
                assert z['old_changes']==0 and z['withdrawals'][-1]==ref['base'] and len(z['withdrawals'])==5
                assert z['retained']<=ref['upper']['upper']
                if name=='point':assert z['retained']==ref['upper']['upper'] and z['reached']==0
    summary={k:sum(r[k] for r in raw) for k in ('old','new','test','old_q_diff','base_cpu_ns')}
    assert upper.get('shared_rows',0)+upper['novel_rows']==summary['new']
    summary.update(groups=len(np.unique(group)),upper=upper,
                   max_packed_train_payload=9*max(r['old']+r['new'] for r in raw),
                   raw_sha=sha([x.astype('u1'),y.astype('u1')]),
                   cohort_size=int((y==0).sum()) if panel=='agent' else int((y>=8).sum()))
    rows={}
    for name,p in pred.items():
        entries=[r['models'][name] for r in raw]
        z=describe(panel,y,group,p,pred['frozen'])
        for k in ['pre','post','retained','old_changes','old_hits','fit_ns','query_ns','withdraw_ns','reached','q_changed','q_hits']:
            if k in entries[0]:z[k]=sum(a[k] for a in entries)
        z['max_bytes']=max(a['bytes'] for a in entries)
        z['max_width']=max(a['width'] for a in entries)
        z['min_width']=min(a['width'] for a in entries)
        rows[name]=z
    return dict(summary=summary,models=rows)

def second(panel):
    x,y,folds,group=cases(panel)
    raw=load('support_'+panel)
    assert len(raw)==len(folds)
    pred={name:np.full(len(x),-1) for name in METHODS}
    rows={}
    for (f,parts,te),ref in zip(folds,raw):
        assert f==ref['fold']
        assert len(ref['order'])==3 and all(sorted(r)==sorted(METHODS) for r in ref['order'])
        for name,col in pred.items():
            v=ref['tasks'][name]
            z=v['report']
            assert z['accept']==(z['gap']>0 and (panel=='digits' or z['alarm']<=0))
            col[te]=decode(z['held'],len(te))
            if not z['accept']:assert np.array_equal(col[te],pred['frozen'][te])
            else:assert v['proposed']==sum(col[te]==y[te])
            assert z['bytes']==4*(62*(z['width'] if z['accept'] else 48)+(62+(z['width'] if z['accept'] else 48))*(y.max()+1))
    for name,p in pred.items():
        entries=[r['tasks'][name] for r in raw]
        z=describe(panel,y,group,p,pred['frozen'])
        t=np.array([v['times'] for v in entries],dtype='i8')
        assert t.shape==(len(folds),3,6) and np.all(t[:,:,:4].sum(2)==t[:,:,4])
        assert (t>=0).all()
        z['sum_repeat_ns']=t.sum(0).tolist()
        z['sum_of_fold_medians_ns']=np.median(t,axis=1).sum(0).astype('i8').tolist()
        z['accepted']=sum(v['report']['accept'] for v in entries)
        z['proposed']=sum(v['proposed'] for v in entries)
        z['train']=sum(v['train'] for v in entries)
        z['max_bytes']=max(v['report']['bytes'] for v in entries)
        z['inside_val_gain']=sum(v['report']['gap'] for v in entries)
        rows[name]=z
    summary=dict(test=len(y),validation=sum(len(parts[5]) for _,parts,_ in folds),
                 update=sum(sum(map(len,parts[1:5])) for _,parts,_ in folds),
                 base_cpu_ns=sum(i['base_cpu'] for i in raw))
    return dict(summary=summary,models=rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    data={panel:dict(first=first(panel),second=second(panel)) for panel in ('agent','digits')}
    if args.verify:
        assert data==load('results')
        print('Verified both panels')
    else:print(json.dumps(data,indent=2,sort_keys=True))
