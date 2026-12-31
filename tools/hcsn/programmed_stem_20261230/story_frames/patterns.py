"""No new source examples. Test schedule dependence and filtered re-use."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import develop as d,controller as c,old,refined,composition as f
from collections import Counter,defaultdict
def compare(data,s):
    r=old.Roles()
    parent=old.load_parent(s)
    ids=c.labels(f.finalrule)
    result={}
    for key,arr in data.items():
        count=Counter();types=defaultdict(Counter);events=Counter()
        for prompt,y in arr:
            x=old.old(prompt,r);p=f.shared(prompt,r)
            a=d.process(x,parent)
            if a!=None and a.denominator!=1:a=None
            u=d.process(p,ids)
            if u!=None and u.denominator!=1 and not f.screen(*p.events[-1][:2],'0.1'):u=None
            t='-' if a==None else 'Y' if a==y else 'X'
            m='-' if u==None else 'Y' if u==y else 'X'
            count[t+m]+=1;types[p.name][m]+=1;events[m]+=1
        result[key]=dict(total=d.report(events),transition=count,roles={k:d.report(v) for k,v in types.items()})
    return result
if __name__=='__main__':
    root=Path(sys.argv[1])
    print(json.dumps(compare(d.data(root),root/'tiers/S10.f32'),indent=1,sort_keys=True))
