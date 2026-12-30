from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_expand as wide
import mq_temporal as tm
from mq_runner import facts,requests,baseline,check,norm
def read(p):
    wide.supplement(p)
    return json.loads(p.read_bytes())
def clean(c):
    return tuple(map(tuple,c["orig"]["triples"]))
def req(c):
    return tuple(sorted(requests(c)[0].items()))
def inspect(a,b,t):
    full=read(a);v2=facts.load(b);tem=tm.load(t)
    def basic(cases):
        return dict(n=len(cases),keys=sorted(cases[0]),orig=sorted(cases[0]['orig']),
           qns=dict(Counter(len(c.get('questions',[])) for c in cases)),
           edits=dict(Counter(len(c.get('requested_rewrite',[])) for c in cases)),
           chains=len({clean(c) for c in cases}))
    m=dict(full=basic(full),v2=basic(v2),time=basic(tem))
    past=v2+tem
    old={label:{f(c) for c in past} for label,f in [('chain',clean),('path',baseline),('rewrite',req)]}
    english={norm(q) for c in past for q in c['questions']}
    seen=set()
    counts=Counter()
    for c in full:
        kw=['q'] if any(norm(q) in english for q in c.get('questions',())) else []
        kw.extend(x for x,f in [('chain',clean),('path',baseline),('rewrite',req)] if f(c) in old[x])
        counts[','.join(sorted(kw)) or 'distinct']+=1
    m['overlap']=counts
    return m
if __name__=='__main__':print(json.dumps(inspect(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
