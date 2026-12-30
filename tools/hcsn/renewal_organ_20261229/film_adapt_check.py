"""Finite tests for path thresholds, contradiction, withdrawal and neighboring slots."""
import sys,json
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_adapt as f

def test():
    model=SimpleNamespace(exact={'oldA':'A','oldD':'D'})
    e=f.Edits(model,f.mm.CarryNative())
    a=Counter({('oldA','actor []'):1})
    b=Counter({('oldD','actor []'):1})
    c=Counter({('oldD','direct []'):3})
    def pred(s='actor []',allowed='AD',limit=3):
        return e.select(s,allowed,'D',limit)
    e.apply(a)
    f.check(pred()=='D','singleton')
    e.apply(a)
    first=e.bank.fingerprint()
    f.check(pred()=='A' and pred('oldD')=='D' and pred(allowed='D')=='D','route')
    f.check(pred('actress []')=='A' and pred('actress []',limit=1)=='D','transfer')
    e.apply(c)
    base=e.bank.fingerprint()
    old=e.stats()
    try:e.apply(a,True)
    except ValueError:pass
    else:raise ValueError('stale undo')
    f.check(old==e.stats(),'partial')
    e.apply(b)
    f.check(pred()=='D' and pred('actress []')=='D','conflict')
    e.apply(b,True)
    f.check(pred()=='A' and e.bank.fingerprint()==base,'recover')
    e.apply(c,True)
    f.check(e.bank.fingerprint()==first,'neighbor')
    e.apply(a,True)
    e.apply(a,True)
    f.check(not e.keys and not e.stack and not e.bank.pages and e.bank.fingerprint()==e.empty,'retire')
    return dict(retired_index=True,stale_blocked=True,rollback=True,conflict=True,protected=True,singleton=True,coarse=True,hia=e.bank.engine.calls)
if __name__=='__main__':print(json.dumps(test(),sort_keys=True))
