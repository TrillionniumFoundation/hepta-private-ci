"""Additional TRAIN-only audit of leave-out selection bias and dictionary action families."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from train_ceiling import TRAIN,build,digest,tally,merge,pick,compare,route,K

def selection(rows):
    delta=defaultdict(Counter)
    for r,y in rows:delta[r.addr][r.group]+=(r.long==y)-(r.short==y)
    result=[]
    for key,v in sorted(delta.items()):
        net=sum(v.values())
        loo=sum(d for d in v.values()if net-d>0)
        if net==0:assert loo==sum(min(d,0)for d in v.values())
        regret=max(0,net)-loo
        assert regret>=0
        if any(v.values()):
            result.append(dict(address=key,net=net,lopo=loo,gap=regret,
                               positive=sum(max(0,d)for d in v.values()),
                               negative=sum(min(0,d)for d in v.values())))
    return dict(by_address=result,training_net=sum(max(0,r['net'])for r in result),
                heldout_net=sum(r['lopo']for r in result),gap=sum(r['gap']for r in result))
def ablations(rows):
    summaries={}
    groups=[[p for p in rows if p[0].fold==f]for f in range(K)]
    ascounts=[tally(part,True)for part in groups]
    total=merge(ascounts)
    fits=[merge([v for k,v in enumerate(ascounts)if k!=i])for i in range(K)]
    for label,allowed in [('two','L'),('states','LAB'),('ranks','LABR'),('literal','LABX'),('all','LABRX')]:
        def fit(train,safe):
            out={}
            for k,c in train.items():
                counts=Counter({(a,s):v for (a,s),v in c.items()if a[0]in allowed})
                out[k]=pick(counts,safe)
            return out
        record={}
        for name,safe in [('net',False),('zero',True)]:
            trained=fit(total,safe)
            oof=[fit(v,safe)for v in fits]
            record[name]=dict(apparent=compare(rows,lambda r:route(r,trained,True)),
                  heldout=compare(rows,lambda r:route(r,oof[r.fold],True)),
                  selected_types=Counter(a[0]for a in trained.values()if a!='S'))
        summaries[label]=record
    return summaries
def run(root,data):
    rows,_,_=build(root,data)
    out=dict(training=TRAIN,script=digest(Path(__file__).read_bytes()))
    for i,name in enumerate(('causal','retro')):
        part=rows[i]
        selection_summary=selection(part)
        actions=ablations(part)
        net=actions['two']['net']['apparent']['correct']
        short=sum(r.short==y for r,y in part)
        assert net-short==selection_summary['training_net']
        out[name]=dict(gap=selection_summary,actions=actions)
    return out
if __name__=='__main__':print(json.dumps(run(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,separators=(',',':')))
