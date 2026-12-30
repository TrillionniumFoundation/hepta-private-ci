"""Independent exact checks of slack sharing on small integer covers."""
from pathlib import Path
import sys,json,random,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard_slack import *

def brute(rows):
    all_terms=set(transpose(rows))
    for k in range(len(rows)+1):
        for subset in combinations(rows,k):
            if {e for i in subset for e in rows[i]}==all_terms:return k
    raise ValueError('failed')

def run():
    rng=random.Random(2601)
    matrices=0;checked=0;improved=0
    for n in range(3,11):
        for _ in range(40):
            rows={i:[e for e in range(n) if rng.randrange(3)==0] for i in range(n)}
            for i in range(n):
                if i not in rows[i]:rows[i].append(i)
            optimum=brute(rows);matrices+=1
            prices={e:rng.randrange(1000001) for e in range(n)}
            base=dual_check(rows,prices)[1]
            proj=clamp(rows,transpose(rows),prices)
            check(base<=sum(proj.values()),'clamp lowered the bound')
            for threshold in (0,100000,500000):
                proof=bound_small(rows,proj,threshold,15,0)
                raised=sum(proj.values())+proof['penalty']
                check((raised+999999)//1000000<=optimum,'invalid lower')
                checked+=1;improved+=proof['penalty']>0
    rows={0:(0,1),1:(1,2),2:(2,0)}
    p={e:500000 for e in range(3)}
    proof=bound_small(rows,p,0)
    check(proof['penalty']==500000,'odd cycle')
    return dict(matrices=matrices,certificates=checked,positive_lifts=improved,triangle=proof)

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
