"""After-the-fact observability bound, all fixed 6 x 8192 old positions. No parameter selection."""
from collections import Counter,defaultdict
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import material as m


def summarize(panel):
    keys=defaultdict(list)
    for raw in panel:
        k,n,label,choice,y=raw
        keys[k,n].append((label,choice,y))
    error=lambda z:len(z)-max(Counter(z).values())
    def count(g,i):
        return error([r[i] for r in g])
    uncertain=[g for g in keys.values() if count(g,0)]
    different=[g for g in uncertain if count(g,1)]
    oracle=sum(count(g,2) for g in keys.values())
    by_source=sum(count([r for r in g if r[0]==s],2) for g in keys.values() for s in {r[0] for r in g})
    # Optimal replay of the assigned model's winner or of its true source on this panel.
    return dict(n=len(panel),keys=len(keys),shared_keys=len(uncertain),shared_rows=sum(map(len,uncertain)),
        min_forced_source_errors=sum(count(g,0) for g in uncertain),
        conflict_keys=len(different),conflict_rows=sum(map(len,different)),
        min_forced_winner_errors=sum(count(g,1) for g in different),
        min_forced_next_byte_errors=oracle,min_given_source_next_byte_errors=by_source)


def replay(work,folder):
    ref,k,c,seal,prior=m.setup(work,folder)
    a=m.a
    sys.path.insert(0,str(m.A))
    from audit import Wide
    wide=Wide(work,folder,k)
    assert wide.identity==json.loads((m.A/'AUDIT.json').read_bytes())['program']
    base=a.parent(work,m.SEED,ref)
    records=[]
    for source in m.ROUTES:
        observed=m.a.shift_weights(a.select(work,source,'observe'))
        model=a.Model(a.raw_join(base,observed),c)
        assert model.identity==seal['models'][m.SEED]['books'][source]['image']
        data=a.batch(c,a.select(work,source,'blind'))[0]
        x,y,n,hist=data
        page=wide.frame(model)
        proof=a.sha256()
        for i in range(0,len(y),448):
            s=slice(i,i+448)
            buf=wide.predict(page,n[s],x[s])
            proof.update(buf.tobytes())
            for t,r in enumerate(buf,i):
                key=int(r[258])
                width=min(8,int(n[t]))
                assert key==int(hist[width-1,t])
                records.append((key,width,source,int(r[256]),int(y[t])))
        assert proof.hexdigest()==prior['models'][m.SEED]['books'][source]['native']['after']['digest']
    all_rows=summarize(records)
    complete=summarize([r for r in records if r[1]==8])
    assert min(v['min_forced_winner_errors'] for v in (all_rows,complete))>0
    return dict(all_rows=all_rows,with_eight=complete)


if __name__=='__main__':
    stage=Path(sys.argv[2]).resolve()
    assert stage.is_relative_to(m.D)
    stage.mkdir()
    print(m.blob(replay(Path(sys.argv[1]).resolve(),stage)).decode())
