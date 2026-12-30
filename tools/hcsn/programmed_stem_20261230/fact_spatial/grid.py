"""Every subgraph of the 2 x 3 grid, all ordered distinct endpoints."""
import sys
from pathlib import Path
from collections import Counter,defaultdict
import json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *


def ask(fn,*args):
    try:return fn(*args),'ok'
    except Domain as exc:return None,str(exc)


def check_grid():
    points=[(i%3,i//3) for i in range(6)]
    all_edges=[(i,d,points.index((x+a,y+b))) for i,(x,y) in enumerate(points)
               for d,(a,b) in enumerate(V[:2]) if (x+a,y+b) in points]
    require(len(all_edges)==7)
    counts=Counter()
    groups=[defaultdict(Counter),defaultdict(Counter)]
    connected=[defaultdict(Counter),defaultdict(Counter)]
    for mask in range(1<<len(all_edges)):
        chosen=[e for j,e in enumerate(all_edges) if (mask>>j)&1]
        graph=Graph.make(6,chosen)
        # The query is recomputed against the new support set, never a stale answer.
        n_pass=0
        box=[]
        for s,t in itertools.permutations(range(6),2):
            paths,shortest=reference(6,chosen,s,t)
            predicted=ask(graph.shortest,s,t)
            counts['pairs']+=1
            if not paths:
                counts['disconnected']+=1
                require(predicted==(None,'disconnected'))
                continue
            n_pass+=1
            if len(paths)>1:
                counts['multi_simple']+=1
            if len(shortest)>1:
                require(predicted==(None,'multiple'))
                counts['multi_shortest']+=1
                continue
            word=shortest[0]
            require(predicted==(','.join(word),'ok'))
            counts['unique']+=1
            dx=points[t][0]-points[s][0]
            dy=points[t][1]-points[s][1]
            counts['detours']+=len(word)>abs(dx)+abs(dy)
            for k,key in enumerate(((dx,dy),(s,t))):
                groups[k][key][word]+=1
                box.append((k,key,word))
        if n_pass==30:
            counts['connected_graphs']+=1
            for k,key,word in box:
                connected[k][key][word]+=1
        for j,(a,d,b) in enumerate(all_edges):
            if mask>>j&1:
                continue
            saved=graph.count.copy()
            before={q:ask(graph.shortest,*q) for q in itertools.permutations(range(6),2)}
            graph.insert(99,a,d,b)
            graph.insert(100,b,(d+2)%4,a)
            graph.withdraw(99)
            for q,prior in before.items():
                resp=ask(graph.shortest,*q)
                require(resp==ask(ref_read,6,chosen+[(a,d,b)],*q))
                counts['inserted_pairs']+=1
                counts['changed']+=prior!=resp
                counts['shorter']+=prior[1]==resp[1]=='ok' and len(prior[0])>len(resp[0])
            graph.withdraw(100)
            require(np.array_equal(saved,graph.count))
            for q,prior in before.items():
                require(ask(graph.shortest,*q)==prior)
                counts['restored_pairs']+=1
            counts['double_support_cycles']+=1
    for fn,args in [(graph.withdraw,(424242,)),(graph.insert,(1,0,0,1)),
         (graph.insert,(8,0,9,1)),(graph.insert,(8,0,0,0)),
         (graph.insert,(8,False,0,1)),(graph.shortest,(1,-1))]:
        snapshot=graph.count.copy(),graph.events.copy()
        require(ask(fn,*args)==(None,'bounds'))
        require(np.array_equal(graph.count,snapshot[0]) and graph.events==snapshot[1])
        counts['invalid_rejected']+=1
    def limit(arrays):
        return {kind:dict(groups=len(d),n=sum(sum(c.values()) for c in d.values()),
               max_correct=sum(max(c.values()) for c in d.values()),
               forced_errors=sum(sum(c.values())-max(c.values()) for c in d.values()))
               for kind,d in zip(('delta','endpoints'),arrays,strict=True)}
    return dict(counts=counts,all_unique=limit(groups),connected_unique=limit(connected))


if __name__=='__main__':
    record=check_grid()
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(record,indent=1,sort_keys=True)+'\n')
    print(record)
