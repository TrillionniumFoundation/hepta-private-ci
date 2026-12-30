"""Compute counterfactual updates only from statement-level weights and the sealed physical heads."""
import sys,json
import numpy as np
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_decision'))
from edit import sha,pack,save,raw,infer,Bank,request,events
def heads():
    base=D.parent/'fact_decision'
    reference=(base/'WEIGHTS.json').read_bytes()
    assert sha(reference)==json.loads((base/'SEAL.json').read_bytes())['weights']
    pieces=json.loads(reference)['heads']
    allheads={k:raw(pieces[k]) for k in ('agree','either','cover','chain','main','outer','span')}
    fb=D.parent/'fact_feedback'
    report=json.loads((fb/'RESULTS.json').read_bytes())
    for k in ('confirmed','live','value'):
        b=raw(json.loads((fb/('all_'+k+'.json')).read_bytes()))
        assert sha(b)==report['both'][k]['forward']['head']
        allheads[k]=b
    return allheads
def deploy(src):
    sources=heads()
    tables={k:infer(Bank(0,0,b)) for k,b in sources.items()}
    w=np.frombuffer(sources['confirmed'],'<f4').reshape(16,128)
    x,y=events(16)
    info=(src/'PROPOSALS.json').read_bytes()
    report=dict(heads={k:sha(b) for k,b in sources.items()},upstream=sha(info),stream={})
    for tag,m in json.loads(info)['parts'].items():
        b=(src/(tag+'_events.json')).read_bytes()
        assert sha(b)==m['events']
        rows=json.loads(b)
        occupied={tuple(s) for s in rows if s is not None}
        signals={(i,j):request(2048,30,16,w,x[i],y[j])>0 for i,j in sorted(occupied)}
        assert all(signals[t]==tables['confirmed'][t] for t in occupied)
        result={k:[int((signals if k=='confirmed' else v)[tuple(s)]) if s is not None else 0
                 for s in rows] for k,v in tables.items()}
        rawb=pack(result)
        save(src/(tag+'_action.json'),rawb)
        report['stream'][tag]=dict(outputs=sha(rawb),occupied=len(occupied),issued={k:sum(v) for k,v in result.items()})
    save(src/'DECISIONS.json',pack(report))
    print(pack(report).decode(),end='')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    deploy(Path(sys.argv[1]))
