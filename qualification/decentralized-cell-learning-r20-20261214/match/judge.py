"""External evaluator. Only the candidates selected in fit.py cross into this stage."""
from access import *

GROUPS=('trainold','trainnew','devold','devnew','testold','testnew','otherold')

def winners(args,fits,parents):
    models={}
    keys={}
    for start,row in fits.items():
        initial=parents[start]
        h=canonical(initial)
        keys[start]=dict(baseline=h)
        models[h]=(start,initial,None)
        for scope in ('jump','all'):
            section=row[scope]
            keys[start][scope]={}
            for method,chosen in section['selected'].items():
                phases={}
                saved=section['heads'][method]
                assert set(map(int,saved))==set(chosen.values())-{-1}
                for policy,j in chosen.items():
                    if j==-1:phases[policy]=h;continue
                    q=section['candidates'][method][j]
                    W=decoded(saved[str(j)])
                    child=assign(initial,W)
                    assert canonical(child)==q['model']
                    assert support(initial,child)==q['changed']
                    assert support(parents['raw'],child)==q['total']
                    rp=receipt(initial,child)
                    assert scope=='all' or set(rp['rows'])<={3}
                    assert canonical(replay(rp,replay(rp,initial),True))==h
                    phases[policy]=q['model']
                    models[q['model']]=(start,child,q['dev'])
                keys[start][scope][method]=phases
    return keys,models

def measure(data,start,m,expected,allold,labels):
    rows={}
    times={}
    pred={}
    W=head(m)
    for group in GROUPS:
        H,y=data.data(group,start)
        old=group.endswith('old')
        ref=data.arrays[group].get('oldref')
        if old:
            ix=np.searchsorted(allold,data.arrays[group]['ids'])
            assert np.array_equal(allold[ix],data.arrays[group]['ids'])
            y=labels[ix]
        tick=clock()
        metrics,output=assess(H,y,W,ref)
        times[group]=elapsed(tick)
        pred[group]=output
        if group=='devold' and expected:
            assert metrics['changed']==expected['old']['slots'] and metrics['rows_changed']==1000-expected['old']['correct']
        if group=='devnew' and expected:assert metrics==expected['new']
        rows[group]=metrics
    oldkeys=[k for k in GROUPS if k.endswith('old')]
    allrows={field:sum(rows[k][field] for k in oldkeys) for field in rows['trainold']}
    assert allrows['n']==13203
    changes=[]
    for k in oldkeys:
        ids,j=np.nonzero(pred[k]!=data.arrays[k]['oldref'])
        for r,c in zip(ids,j):
            changes.append((int(data.arrays[k]['ids'][r]),int(c)))
    assert len(changes)==allrows['changed']
    return dict(groups=rows,allold=allrows,changed_examples=sorted(changes)[:10],pred_sha=canonical(pred)),times

def run(args):
    t=clock()
    fits=read_json('fit')['results']
    parents=models(args)
    data=Material(args.work,GROUPS)
    with np.load(args.work/'audit.npz',allow_pickle=False) as fp:
        old={k:fp[k] for k in fp.files}
    assert canonical(old)==read_json('preparation')['audit_sha']
    keys,choices=winners(args,fits,parents)
    timing=dict(load_and_check=elapsed(t),model={})
    records={}
    for i,(h,(start,m,expected)) in enumerate(choices.items()):
        item,billing=measure(data,start,m,expected,old['old'],old['truth'])
        records[h]=item
        timing['model'][h]=billing
        print('scored',i+1,'of',len(choices),file=sys.stderr,flush=True)
    for origin in ['raw','edited']:
        r=records[keys[origin]['baseline']]
        assert r['allold']['changed']==0
        assert r['groups']['testold']['correct']==996
        assert r['groups']['testnew']['correct']==(0 if origin=='raw' else 2563)
    timing['total']=elapsed(t)
    timing['peak_rss_kib']=rss()
    return dict(timing=timing,keys=keys,models=records)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=CLI().parse_args()
    emit('judge',run(args),args.verify,['timing'])
