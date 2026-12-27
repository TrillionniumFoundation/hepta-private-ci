"""Reconstruct just the historical path plan, then check every component."""
from prior import (addition,F,retime,singleton,baseline,pins,serial,tag,matrices,
                   certify,np,ProcessPoolExecutor,HERE,json,check)
from bp import propose
from capsule import verify,parent_unchanged
from collections import Counter


def reconstruct(p):
    b=baseline(p)[0]
    game=addition.Game(p,retime(p,b))
    best=singleton(game.base)
    num=F(0)
    for g in (game,addition.Expanded(game,True)):
        a,bound,upper,meta=g.solve(g.box)
        if bound>num:
            num=bound
            best=g.mixture(a,addition.M)
    return b,best


def old_train(task):
    i,p=task
    b,plan=reconstruct(p)
    logs=[]
    for w,tree in plan:
        if tree==b:
            continue
        item=dict(tree=tag(serial(singleton(tree))),weight=str(w))
        for method in ('carry','first'):
            d,info=propose(p,tree,method)
            assert d is not None and info['calls']<=2048
            ok,gzip=certify(p,tree,d)
            valid,packet=verify(p,tree,d)
            assert ok==valid
            assert (gzip.get('gap'),gzip['l2'])==(packet.get('gap'),packet['l2'])
            item[method]=dict(training=info,gzip=gzip,packet=packet,ok=ok)
        logs.append(item)
    return dict(index=i,plan=serial(plan),logs=logs)


def old_run():
    out={}
    locks=pins()
    parent_unchanged()
    with ProcessPoolExecutor(2) as pool:
        for name,src in addition.source(False).items():
            assert tag(src)==locks['panels'][name]
            tasks=list(pool.map(old_train,enumerate(src),chunksize=4))
            sig=tag([t['plan'] for t in tasks])
            assert sig==locks['actions'][name]['path']
            logs=[v for t in tasks for v in t['logs']]
            info=dict(plan=sig,evidence=tag(logs),targets=len(logs))
            for m in ('carry','first'):
                results=[v[m] for v in logs]
                calls=[s['training']['calls'] for s in results]
                info[m]=dict(total=sum(calls),max_calls=max(calls),
                         median_calls=float(np.median(calls)),passed=sum(s['ok'] for s in results),
                         early=sum(s['training'].get('first') is not None for s in results),
                         max_norm=max(s['packet']['l2'] for s in results),
                         min_gap=min(s['packet']['gap'] for s in results if s['ok']),
                         rejected=[v['tree'] for v in logs if not v[m]['ok']])
            print(name,info,flush=True)
            out[name]=info
    parent_unchanged()
    return out


if __name__=='__main__':
    results=old_run()
    path=HERE/'recovery.json'
    if path.exists():
        assert json.loads(path.read_text())==results
    else:
        with path.open('x') as f:
            json.dump(results,f,sort_keys=True,indent=2)
            f.write('\n')
