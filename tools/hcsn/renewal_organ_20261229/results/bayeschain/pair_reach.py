"""Forward reachable packed states from every Q24 prior, no observation assumptions."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paired_emit import prove,SLACK
from chain_table import Q,check,compile_table

def reach(m):
    W=np.array(prove(m)['q24_matrices'],dtype='<i8')
    cuts=np.array(m['prior_cuts'],dtype='<i8')
    table=np.array(m['transition'],dtype='<i8')
    def image(r,s):
        new=set()
        for o in range(2):
            A,B,C,D=W[2*(s>=41)+o].T
            f=((Q-r)*A+r*C+Q//2)//Q
            g=((Q-r)*B+r*D+Q//2)//Q
            q=(g*Q+(g+f)//2)//(g+f)
            d=table[s,o]
            alt=(np.searchsorted(cuts,q,side='right')!=d)
            for x,y in zip(q[alt],d[alt]):new.add((int(x),int(y)))
        return new
    pending=set()
    for a in range(0,Q+1,131072):
        r=np.arange(a,min(a+131072,Q+1),dtype='<i8')
        pending.update(image(r,np.searchsorted(cuts,r,side='right')))
    done=set()
    stages=[]
    while pending:
        stages.append(len(pending))
        r,s=np.array(sorted(pending),dtype='<i8').T
        lo=np.searchsorted(cuts,r-SLACK,side='right')
        hi=np.searchsorted(cuts,r+SLACK,side='right')
        check(np.all((lo<=s)&(s<=hi)))
        done.update(pending)
        pending=image(r,s)-done
    check(len(set(q for q,s in done))==len(done))
    return dict(stages=stages,extras=sorted(done),total=Q+1+len(done))

if __name__=='__main__':print(json.dumps(reach(compile_table()),indent=1,sort_keys=True))
