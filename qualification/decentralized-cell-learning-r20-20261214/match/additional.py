"""Replay and score additional scalar or CE models only after each family has chosen its winners."""
from judge import *
from fit import choose
from scalar import slopes

def scalar_models(fits,parents):
    models={}
    keys={}
    for origin,row in fits.items():
        initial=parents[origin]
        h=canonical(initial)
        keys[origin]=dict(baseline=h)
        models[h]=(origin,initial,None)
        for prior in slopes(origin):
            keys[origin][prior]={}
            for family,run in row[prior].items():
                series=run['candidates']
                policies=run['selected']
                assert policies==choose(series,row['baseline'])
                group={}
                for key,j in policies.items():
                    if j==-1:
                        group[key]=h
                        continue
                    q=series[j]
                    W=head(initial)
                    if prior=='mean':W[3,:128]=W[:3,:128].mean(0).astype('f4')
                    W[3,128]=q['bias']
                    child=assign(initial,W)
                    assert support(initial,child)==q['changed']
                    assert support(parents['raw'],child)==q['total']
                    assert canonical(child)==q['model']
                    patch=receipt(initial,child)
                    assert set(patch['rows'])<={3}
                    assert canonical(replay(patch,replay(patch,initial),True))==h
                    group[key]=q['model']
                    models[q['model']]=(origin,child,q['dev'])
                keys[origin][prior][family]=group
    return keys,models

def run_extra(args):
    t=clock()
    parents=models(args)
    data=Material(args.work,GROUPS)
    with np.load(args.work/'audit.npz',allow_pickle=False) as fp:
        old={k:fp[k] for k in fp.files}
    assert canonical(old)==read_json('preparation')['audit_sha']
    path=args.family
    fits=read_json(path)['results']
    keys,choices=scalar_models(fits,parents) if path=='scalar' else winners(args,fits,parents)
    timing=dict(load_and_check=elapsed(t),model={})
    analysis={}
    for i,(digest,(start,child,reading)) in enumerate(choices.items()):
        item,charge=measure(data,start,child,reading,old['old'],old['truth'])
        analysis[digest]=item
        timing['model'][digest]=charge
        print('scored',i+1,'of',len(choices),file=sys.stderr,flush=True)
    for origin in ['raw','edited']:
        row=analysis[keys[origin]['baseline']]
        assert row['allold']['changed']==0 and row['groups']['testold']['correct']==996
        assert row['groups']['testnew']['correct']==(0 if origin=='raw' else 2563)
    if path=='scalar':
        for origin,row in fits.items():
            for prior in slopes(origin):
                g=row[prior]['interval']
                for policy,k in g['selected'].items():
                    if k==-1:continue
                    q=g['candidates'][k]
                    result=analysis[keys[origin][prior]['interval'][policy]]['groups']
                    assert q['diagnosis']['hits']==result['trainnew']['correct']+1000-result['trainold']['rows_changed']
    timing.update(total=elapsed(t),peak_rss_kib=rss())
    return dict(timing=timing,keys=keys,models=analysis)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=CLI()
    parser.add_argument('--family',choices=('scalar','adam'),required=True)
    args=parser.parse_args()
    emit(args.family+'_judge',run_extra(args),args.verify,['timing'])
