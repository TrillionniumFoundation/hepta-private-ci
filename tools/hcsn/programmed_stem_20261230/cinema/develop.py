"""Development stage only. Aggregate complete sets and type errors."""
import sys,json
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from scene import Head,raw,load,basic,pack,h
def test(folder):
    rows=load(folder,'kb.txt')
    g=basic(rows,None,None)
    head=Head()
    out=dict(coords=len(g.weights),entities=len(g.v.labels)-1,graph=g.id,lex=g.v.id,
             ambiguous=len(g.movies&g.people),by={})
    for hop in (1,2,3):
        data=raw(folder,f'{hop}_dev.txt').decode().splitlines()
        for name,ann in [('plain',False),('marked',True)]:
            z=Counter()
            misses=Counter()
            trace=[]
            for line in data:
                q,gold=line.split('\t')
                x=g.read(q,head,ann)
                good=set(gold.split('|'))
                a=set(x['value'])
                z.update(count=1,correct=int(a==good),superset=int(a>=good),subset=int(bool(a) and a<=good),
                         empty=int(not a),any_hit=int(bool(good&a)),program=int(bool(x['path'])),
                         anchor=int(x['anchor']),length_ok=int(len(x['path'])==hop),
                         erased=int(set(x['erased'])==good))
                trace.append([x['selected'],x['path'],x['value']])
                if good!=a:misses[x['path']]+=1
            out['by'][name+str(hop)]=dict(summary=z,errors=misses.most_common(16),trace=h(pack(trace)))
    out['pairs']=len(head.cache)
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    test(Path(sys.argv[1]))
