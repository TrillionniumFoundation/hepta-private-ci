"""Independent exhaustive tiny panels; no audio or reference answers."""
from pathlib import Path
from itertools import product
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard598 import constraints,check,file,assignment,weight,Min,N,pick,setup,first,tagof
def atom():
    # Two subjects, one old and two competing new columns.
    # List every old/new integer cost from 0 to 2, and every possible new eligibility.
    rows=0
    points=0
    for c in product(range(3),repeat=6):
        cost=np.array(c).reshape(1,2,3)
        old=min((c[0],0,0),(c[3],1,0))
        prior={'cost':np.array([old[0]]),'who':np.array([old[1]])}
        for a,b in product((1,3,5,7),repeat=2):
            live=np.array([[a,b]])
            beta=constraints(np.zeros((1,2),dtype='i8'),cost,live,np.array([1,2,4]),1,3,prior,np.arange(1))
            for u,v in product(range(5),repeat=2):
                best=min((c[3*r+k]+z,r,k)for r,m in enumerate((a,b))for k,z in enumerate((0,u,v))if m&(1<<k))
                check((old==best)==(u>=beta[0] and v>=beta[1]),'finite cone')
                points+=1
            rows+=1
    return dict(worlds=rows,tested=points)
def panel(elf):
    rng=np.random.default_rng(16582)
    op=Min(elf)
    dims=(81,16)
    tags=1<<rng.integers(0,7,size=N)
    live=rng.integers(1,128,size=dims)
    edge=rng.integers(40,size=dims)
    cost=rng.integers(750,size=dims+(N,))
    warm=np.arange(N)<288
    z=np.zeros(N,dtype='i8')
    old=pick(op,edge,cost,live,weight(tags,z,warm))
    h=np.arange(len(edge))
    b=constraints(edge,cost,live,tags,288,N,old,h)
    # Alter the costs by exactly one below each positive boundary. Use a one-column
    # NumPy comparison for the witness, then confirm a simultaneous edit in HIA.
    counter=0
    for j,v in enumerate(b,288):
        if v<=0:continue
        hit=np.where((tags[j]&live)!=0,edge+cost[:,:,j]+v-1,1<<59)
        proposed=hit.min(1)
        row=hit.argmin(1)
        switched=(proposed<old['cost'])|((proposed==old['cost'])&(row<old['who']))
        check(switched.any(),'mandatory')
        counter+=1
    z[288:]=b
    after=pick(op,edge,cost,live,weight(tags,z,~np.zeros_like(warm)))
    check(all((old[k]==after[k]).all()for k in ('cost','who','role')),'preserve')
    undone=pick(op,edge,cost,live,weight(tags,z,warm))
    check(np.array_equal(undone['rank'],old['rank']),'undo')
    return dict(rows=len(edge),required=counter,largest=int(b.max()),calls=op.calls,candidates=op.rows*N)
if __name__=='__main__':
    print(json.dumps(dict(grid=atom(),panel=panel(Path(sys.argv[1])),source=file(Path(__file__))),
          indent=1,sort_keys=True))
