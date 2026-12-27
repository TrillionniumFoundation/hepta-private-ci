"""Unblinded analysis of the only complete rollback in the wider panel."""
from study import (HERE,panels,record,json,versions,tag,worker,np,F,verify,certify,WIDE)
from joint import direct_bound,Game,retime,singleton
from actual import ExactHead


def diagnostic():
    assert tag(versions())==tag(json.loads((HERE/'frozen.json').read_text()))
    root=json.loads((HERE/'results.json').read_text())
    assert root['results']['iid']['training']['direct']['rolled_back']==1
    meter=json.loads((HERE/'meter_iid.json').read_text())
    table=json.loads((HERE/'pricing.json').read_text())['pricing']['iid']
    assert table['meter']==tag(meter)
    ns=table['rates']['direct']['rejected_s']*1e9
    shared=(meter['shared_anchor_ns']+511)//512
    index,=[i for i,v in enumerate(meter['samples']) if abs(v[0]+v[1]+v[5]+shared-ns)<.5]
    p=panels(False)['iid'][index]
    t=worker((index,p))
    assert all(not ok for ok in t['ok'].values())
    old=t['plans']['e6'][0][1]
    g=Game(p,retime(p,old))
    batch=t['plans']['chosen']
    assert all(tree!=old for w,tree in batch)
    rows=[]
    for (w,tree),info in zip(batch,t['receipts'],strict=True):
        h=ExactHead(p,tree)
        fixed=dict(weight=str(w),original=info['receipt']['direct']['ok'],
            unprojected=info['training']['direct']['raw_norm'],
            prior={k:q.get('reason','passed') for k,q in info['receipt'].items()},
            alone=str(direct_bound(g,old,singleton(tree),WIDE)))
        for name in ('secant','nonlinear'):
            d,log=getattr(h,name)()
            if d is not None:
                ok,r=verify(p,tree,d)
                ok2,gz=certify(p,tree,d)
                assert ok==ok2 and r.get('gap')==gz.get('gap') and r['l2']==gz['l2']
                fixed[name]=dict(ok=ok,training=log,validation=r)
            else:
                fixed[name]=dict(ok=False,training=log)
        rows.append(fixed)
        print(len(rows)-1,*(fixed[k]['ok'] for k in ('secant','nonlinear')),
              fixed['secant']['training']['best'],fixed['nonlinear']['training']['best'],flush=True)
    return dict(plan=root['plan'],i=index,required=t['exact']['chosen'],components=rows)


if __name__=='__main__':
    report=diagnostic()
    mode='verify' if (HERE/'incident.json').exists() else 'run'
    print(record('incident.json',report,mode))
