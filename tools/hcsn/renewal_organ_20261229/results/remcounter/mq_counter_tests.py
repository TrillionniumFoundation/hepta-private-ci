"""Exhaustive controls: independent enumeration, synthetic identifiers only."""
from pathlib import Path
import sys,json,random,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_counter as m
def check():
    rng=random.Random(6042025)
    cases=0
    for trial in range(180):
        graphs=[];pool=[0,1,2];props=[1,2]
        for j in range(rng.randint(1,14)):
            first=rng.choice(pool)
            si=first
            path=[]
            for k in range(rng.randint(1,4)):
                p=rng.choice(props)
                t=rng.choice(pool)
                if rng.randrange(13)==0:si=rng.choice(pool)
                path.append((si,p,t));si=t
            q=(first,tuple(x[1]for x in path))
            graphs.append(dict(path=tuple(path),q=q))
        forced={(x,p):rng.choice(pool)for x,p in itertools.product(pool,props)if rng.randrange(5)==0}
        free=[(x,p)for x,p in itertools.product(pool,props)if(x,p)not in forced]
        best=0
        for assignment in itertools.product(pool,repeat=len(free)):
            g=forced|dict(zip(free,assignment))
            n=0
            for z in graphs:
                cur=z['q'][0]
                for s,p,o in z['path']:
                    if s!=cur or g[cur,p]!=o:break
                    cur=o
                else:n+=1
            best=max(best,n)
        result=m.edge_constraints(graphs,forced)
        m.require(result['maximum_exact_paths']==best)
        cases+=1
    # Pairwise overlap does not imply a common acceptable answer.
    strata=[dict(i=i,group='synthetic',path=((0,1,i),),a=str(i),accept={str(i),str((i+1)%3)})for i in range(3)]
    a=m.collisions(strata,lambda z:(0,))
    m.require(a.get('disjoint_distinct_case_pairs',0)==0 and a['accepted_necessary_errors']==1)
    # Correct terminal without proper intermediate references.
    g={(0,1):1,(1,2):3};q=(0,(1,2));target=((0,1,2),(2,2,3))
    p=m.follow(g,q)
    m.require(p!=target and m.end(p,q)==target[-1][2])
    return dict(exhaustive_graph_cases=cases,pairwise_overlap_not_sufficient=True,
                terminal_without_reference_path=True,external_data=False)
if __name__=='__main__':print(json.dumps(check(),sort_keys=True))
