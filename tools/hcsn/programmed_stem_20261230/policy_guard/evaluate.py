"""Held-out source. Load locked weights once. Expose fixed-slot transfer and query-dependent fault risks."""
from protocol import *
from teach import load
def challenge(programs,xs):
    base=programs['old']
    ref=[feature_fault(base,x,t) for x,t in xs]
    report={}
    for k in ('s5','best_compatible','uniform','greedy'):
        seq=[feature_fault(programs[k],x,t) for x,t in xs]
        stats=score(seq,ref)
        witness=None
        for (x,t),a,b in zip(xs,ref,seq,strict=True):
            if a['pred']!=None and b['pred']==None:
                witness=dict(x=x,t=t,old=a,new=b)
                break
        report[k]=dict(summary=stats,witness=witness)
    return report
def evaluate(path,out):
    locked()
    for k,h in read(out/'FROZEN.json').items():
        assert digest(((ROOT if k=='LOCK.json' else out)/k).read_bytes())==h
    programs=read(out/'PROGRAMS.json')
    for i,b in enumerate(read(out/'BANKS.json')):
        k=('s%d'%i if i else 'old')
        words=load(b)
        assert words==programs[k]
        programs[k]=words
    sets,commit=months(path)
    pairs=list(shifted(sets))
    data=sum(pairs,[])
    totals=compare(data,programs)
    weekly=[]
    for x in sets:
        weekly.extend(x)
    out_of_model=challenge(programs,[(x,min(14,x)) for x in weekly])
    entire=challenge(programs,[(x,t) for x in range(16) for t in range(15)])
    sweeps={str(j):compare([(x,j) for x in weekly],programs) for j in range(7)}
    result=dict(source=commit,sample_n=[len(v) for v in sets],overall=totals,
                by_period=[compare(v,programs) for v in pairs],by_fixed_slot=sweeps,
                first_matching_threshold=out_of_model,all_thresholds=entire)
    dump(out/'TRANSFER.json',result)
    return result
if __name__=='__main__':evaluate(sys.argv[1],ROOT)
