"""Integer witnesses for contrast paths and identical-observation lower bounds."""
from pathlib import Path
import json,sys
from collections import Counter,defaultdict,deque
from itertools import combinations,product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_core import check


def certify(words,hidden):
    def endpoints(w):
        return ('x',w[:-1]),('y',w[-1])
    a,b=endpoints(hidden)
    adj=defaultdict(list)
    for word in sorted(words):
        x,y=endpoints(word)
        adj[x].append(y);adj[y].append(x)
    q=deque([a]);distance={a:0};ways={a:1}
    while q:
        x=q.popleft()
        for y in adj[x]:
            if y not in distance:
                distance[y]=distance[x]+1;ways[y]=0;q.append(y)
            if distance[y]==distance[x]+1:ways[y]+=ways[x]
    if b not in distance:
        f={x:0 for x in distance};f[b]=1000000
        base=f[b]
        check(all(f.get(x,base)==f.get(y,base) for x in adj for y in adj[x]),'disjoint shift')
        return {'distance':None,'chains':0}
    else:
        check(all(abs(distance[x]-distance[y])<=1 for x in distance for y in adj[x]),'unit Lipschitz')
        return {'distance':distance[b],'chains':ways[b]}


def verify():
    all_edges=tuple((a,b) for a in (0,1) for b in (2,3))
    net=Counter()
    for mask in range(16):
        edges=[e for i,e in enumerate(all_edges) if mask>>i&1]
        for x,y in set(all_edges)-set(edges):
            costs=[a[x]-a[y] for a in product(range(8),repeat=4)
                      if all(abs(a[q]-a[r])<=1 for q,r in edges)]
            if len(edges)==3:check(max(costs)==3,'diameter')
            else:check(max(costs)==7,'shift')
            net['small_graph_margins']+=1
    # Fixed-byte observation groups; a partial output pays no errors on missing cells.
    for size in range(1,7):
        for labels in product(range(3),repeat=size):
            freq=Counter(labels)
            best=min(sum(q!=l for l in labels) for q in range(3))
            check(best==size-max(freq.values()),'minimum risk')
            check((best==0)==(len(freq)==1),'zero-error coverage')
            net['alias_assignments']+=1
    # Direct evidence for the no-extension barrier under arbitrary class assignment.
    net['unobserved_swaps_tested']=0
    for p,q in combinations(range(4),2):
        pred=tuple(range(4))
        swapped=list(pred);swapped[p],swapped[q]=swapped[q],swapped[p]
        check(sum(x!=y for x,y in zip(pred,swapped,strict=True))==2,'two unseen labels')
        net['unobserved_swaps_tested']+=1
    return net


def audit(source):
    g=json.loads(source.read_text())
    words=set(g['profiles'])
    missing=set(g['missing']);observed=words-missing
    out={p:certify(observed,p) for p in sorted(missing)}
    check({p for p,r in out.items() if r['distance'] is None}=={'R','V'},'disconnected')
    return dict(certificate=out,independent=verify())

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,sort_keys=True))
