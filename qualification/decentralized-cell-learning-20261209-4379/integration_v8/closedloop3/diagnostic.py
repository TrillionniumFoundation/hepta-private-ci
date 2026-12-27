"""Training-only audit of same-day versus unrestricted connection evidence."""
from collections import Counter
from world import Action,View,Environment,load,require
from reference import Relational
import json

def diagnostic(data,parts,methods):
    ref=Relational(data)
    out={}
    for overnight,corrected in ((True,False),(False,False),(True,True)):
        c=Counter(rows=0,hits=0,claimed_without_any=0,missed_entirely=0,invalid_witness=0,
                  correct_witness=0,nonminimal=0)
        for uid in parts['train']:
            env=Environment(data,methods,uid,corrected)
            v=View('all')
            a=Action('U')
            v.accept(a,env.read(v,a))
            for i in range(v.n):
                a=Action('B',i)
                v.accept(a,env.read(v,a))
            truth=ref.solve(uid,'all',overnight)
            for i,opts in truth.offers.items():
                for (k,t),valid in opts.items():
                    a=Action(k,i,t)
                    w=env.read(v,a,overnight)
                    c['rows']+=1
                    c['hits']+=int(w is not None)
                    c['claimed_without_any']+=int(w is not None and not valid)
                    c['missed_entirely']+=int(w is None and bool(valid))
                    if w:
                        ok=(w.legs,w.price) in valid
                        c['correct_witness' if ok else 'invalid_witness']+=1
                        c['nonminimal']+=int(ok and w.price!=min(x[1] for x in valid))
            c['eligible']+=len(truth.offers)
            c['positive']+=truth.positives
        if corrected or not overnight:
            require(c['missed_entirely']==c['invalid_witness']==c['nonminimal']==0,'evidence')
        out['corrected' if corrected else ('unrestricted' if overnight else 'same_transfer_day')]=dict(c)
    return out
if __name__=='__main__':
    print(json.dumps(diagnostic(*load()),sort_keys=True,indent=2))
