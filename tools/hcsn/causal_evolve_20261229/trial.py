"""Fixed actor/editor factorial comparison. D and A may influence later tables."""
import argparse,time,tempfile
from editor import *


def gains_before_scoring(dev,panels):
    prior=data(ROOT/'prior.json')
    td=feedback(dev)
    check(prior['source']==sha(ROOT/'development.json') and
          np.array_equal(td,np.array(prior['feedback_D'])) and
          choose(td)==prior['E1'] and choose(td*0)==prior['E0'],'D changes')
    first={k:prior[k] for k in ('E0','E1')}
    # A is passed only after A's bank is fixed. No access to B labels in feedback.
    ta=feedback(panels['A'])
    second=dict(**first,E2=choose(.5*td+ta),pooled=choose(td+ta),reset=choose(ta))
    return dict(A=first,B=second),ta


def report(rows,yhat):
    m=measure(rows,yhat)
    return dict(correct=m['correct'],n=m['n'],micro=m['accuracy'],primary=m['primary'],
                confusion=m['confusion'],source_macro={k:v['macro_recall'] for k,v in m['by_repo'].items()})


def evaluate(rows,stage,z,bank,baseline=None):
    pred={'parent':z.argmax(1)}
    for version,table in bank.items():
        for route in ROUTES:
            pred[route+'/'+version]=apply(z,rows,table,route)
    if baseline is not None:
        pred['votes']=baseline
    info={k:report(rows,v) for k,v in pred.items()}
    y=np.array([LABELS.index(r['label']) for r in rows])
    chosen,previous=('M1/E1','M1/E0') if stage=='A' else ('M1/E2','M1/E1')
    def paired(i,j):
        u,v=pred[i],pred[j]
        return dict(against=j,corrected=int(((u==y)&(v!=y)).sum()),
               lost=int(((u!=y)&(v==y)).sum()),changed=int((u!=v).sum()),
               delta=info[i]['primary']-info[j]['primary'],
               source_deltas={s:mac-info[j]['source_macro'][s] for s,mac in info[i]['source_macro'].items()})
    def effect(a,b):
        return info[a]['primary']-info[b]['primary']
    interaction=effect(chosen,previous)-effect('M0'+chosen[2:],'M0'+previous[2:])
    return dict(scores=info,primary=paired(chosen,previous),selected=chosen,interaction=interaction,
            references={k:paired(chosen,k) for k in pred if k!=chosen},
            decisions={k:v.tolist() for k,v in pred.items()})


def dense(rows,m,w,op):
    # Stable ordering by length only, no dependence on outcome, repository or marker.
    z=np.zeros((len(rows),4))
    ids=sorted(range(len(rows)),key=lambda i:len(rows[i]['events']))
    forward=0
    # At most four short length bands, each bounded in memory.
    for lo,hi in [(1,1),(2,3),(4,6),(7,12)]:
        band=[i for i in ids if lo<=len(rows[i]['events'])<=hi]
        for k in range(0,len(band),320):
            idx=band[k:k+320]
            x,lens=inputs([rows[i]['events'] for i in idx])
            hidden,_=m.run(x,native=op)
            z[idx]=readout(hidden,w,lens,op)
            forward+=x.shape[0]*x.shape[1]
            del hidden
    return z,forward


def bank_storage(name,keys,gains,folder,op,w):
    info={}
    physical={}
    store={}
    for k,g in gains.items():
        matrix,meta=compile_projection(keys,g)
        store[k]=matrix
        info[k]=dict(changed=meta['changed_coefficients'],norm=meta['stored_norm'],
             max_error=meta['fp32_replay']['batch']['target_max_abs'],sha256=digest(matrix))
    path=folder/(name+'.npz')
    with path.open('xb') as f:
        np.savez_compressed(f,**store)
    with np.load(path,allow_pickle=False) as restored:
        for k,matrix in store.items():
            check(np.array_equal(restored[k],matrix),'storage')
            physical[k]=corrections(keys,restored[k])
            check(np.max(abs(physical[k]-target(gains[k])))<=2e-5,'target')
    return physical,dict(edits=info,artifact=sha(path),keys=digest(keys),route=digest(w),
                         primitive_count=33,projection_bank_size=sum(v.size for v in store.values()))


def run(folder,op):
    dev=data(ROOT/'development.json')
    check_rows(dev,SEM/'data'/'sources.json')
    rows=data(ROOT/'events.json')
    check_rows(rows,ROOT/'data2'/'sources.json')
    check(not {r['repo'] for r in dev}&{r['repo'] for r in rows},'source overlap')
    panels=split(rows)
    start=time.perf_counter()
    choices,ta=gains_before_scoring(dev,panels)
    feedback_seconds=time.perf_counter()-start
    save(folder/'editor.json',dict(choices=choices,feedback_A=ta.tolist(),
        labels_used={'D':len(dev),'A':len(panels['A']),'B':0},
        counterfactual_title_route_gain_pairs=(len(dev)+len(panels['A']))*len(GAINS)*len(ROUTES),
        feedback_seconds=feedback_seconds,events=sha(ROOT/'events.json'),
        sources={k:sorted({r['repo'] for r in rs}) for k,rs in panels.items()}))
    primary={}
    for name in ['direct',*SIZES]:
        start=time.perf_counter()
        if name!='direct':
            m,w=load_model(name)
            head=digest(m.head)
            keys=primitive_keys(m,op)
            corr,info=bank_storage(name,keys,choices['B'],folder,op,w)
        else:
            corr={k:target(g) for k,g in choices['B'].items()}
            info={}
        for stage,panel in panels.items():
            if name=='direct':
                z=base_scores(panel)
                cost=0
            else:
                z,cost=dense(panel,m,w,op)
            votes=np.array([WEIGHT[r['events']].sum(axis=0).argmax() for r in panel])
            out=evaluate(panel,stage,z,{k:corr[k] for k in choices[stage]},votes)
            out.update(body_steps_padded=cost,valid_steps=sum(len(r['events']) for r in panel),
                       base_scores=z.tolist(),base_score_sha256=digest(z))
            save(folder/(name+'_'+stage+'.json'),out)
            if name=='direct':
                primary[stage]=out['decisions'][out['selected']]
            print(name,stage,len(panel),out['primary']['delta'],
                out['scores'][out['selected']]['primary'],flush=True)
        if name!='direct':
            check(head==digest(m.head),'mutated head')
            info.update(hia_cumulative=dict(op.report),head=head)
        info['elapsed']=time.perf_counter()-start
        save(folder/(name+'_work.json'),info)
    # Require both transfers and all strong controls, including matched arithmetic.
    summary={}
    for stage in panels:
        panel=panels[stage]
        direct_result=data(folder/('direct_'+stage+'.json'))
        actual=data(folder/('0.1B_'+stage+'.json'))
        chosen=actual['selected']
        best_direct=max(v['primary'] for v in direct_result['scores'].values())
        best_other=max(v['primary'] for k,v in actual['scores'].items() if k!=chosen)
        score=actual['scores'][chosen]['primary']
        summary[stage]=dict(arm=chosen,metric=score,best_direct=best_direct,other_best=best_other,
            against_previous=actual['primary']['delta'],same_procedure_disagreements=sum(
                i!=j for i,j in zip(primary[stage],actual['decisions'][chosen],strict=True)),
            passed=bool(actual['primary']['delta']>1e-12 and score>max(best_other,best_direct)+1e-12))
    save(folder/'decision.json',dict(transfers=summary,approved_for_research_iteration=
         all(n['passed'] for n in summary.values()),authority='DENY_ALL',external_actions=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--encode-local',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.encode_local:
        save(ROOT/'events.json',encode_local(ROOT/'data2'))
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        run(args.out,Native(tmp))
