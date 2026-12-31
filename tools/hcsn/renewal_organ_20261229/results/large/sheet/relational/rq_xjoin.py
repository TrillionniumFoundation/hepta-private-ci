"""Join forecast correctness and Calc replay after the replay has terminated."""
import json,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from rq_frame import frame,parse,db
from rq_sql import execute
from rq_judge import exact
from sheet_split import check,sha,canonical
def join(data,session,receipt,pin):
    raw=(receipt/'recalc.json').read_bytes()
    check(sha(raw)==pin,'Calc receipt')
    replay=json.loads(raw)
    b=(receipt/'private_flags.json').read_bytes()
    check(sha(b)==replay['flags'],'private flags')
    tags=json.loads(b)
    h=hashlib.sha256()
    for r in tags:h.update(canonical(r))
    check(h.hexdigest()==replay['agreement_bits'],'stream')
    flags={d[0]:d[1:]for d in tags}
    check(len(flags)==len(tags),'distinct')
    lock=(session/'rq_seal.json').read_bytes()
    check(sha(lock)==replay['source'],'forecast seal')
    spec=json.loads(lock)
    raw=(session/'private_predictions.json').read_bytes()
    check(sha(raw)==spec['predictions'],'forecasts')
    forecasts=json.loads(raw)
    split=replay['fold']
    t,q,fr,meta=frame(data,split)
    check(meta==spec['data'],'projection')
    conn,digest=db(data,split)
    check(digest==replay['database'],'reference')
    t1,q1,refs=parse(data,split,True)
    check(t==t1 and q==q1,'inputs')
    stats=defaultdict(Counter);seen=0
    for i,((k,text),pred,(_,clean),z)in enumerate(zip(q,forecasts,fr,refs,strict=True)):
        if not clean:continue
        a=pred['clock'];g=[z['sel'],z['agg'],z['conds']]
        typed=t[k]['types'];gold=execute(conn,k,typed,g);selected=execute(conn,k,typed,a)
        ok=bool(a is not None and exact(a)==exact(g) and selected is not None and selected==gold)
        used=i in flags
        seen+=used
        accurate,useful,undo,zero,initial=flags.get(i,[False,False,False,False,0])
        for name in ['clock']+(['strict']if pred['strict']is not None else[]):
            if name=='strict':check(pred['strict']==a,'policy')
            stats[name].update(proposed=1,semantic=int(ok),replayed=int(used),numeric=int(useful),
                numeric_joint=int(ok and useful and undo and zero),exact_joint=int(ok and accurate and undo and zero),
                changed_and_restored=int(bool(initial)and undo and zero),semantic_bad_realized=int(not ok and accurate))
    check(seen==len(flags),'rows')
    return dict(replay=pin,forecast=replay['source'],joined=dict(stats))
