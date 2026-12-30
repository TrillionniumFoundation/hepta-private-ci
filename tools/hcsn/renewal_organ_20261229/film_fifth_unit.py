"""Randomized HIA equivalence to one 973-column masked argmin; no evaluation rows."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_fifth_fit import combine,K,Min,weight,pick,check,OMIT,INF,N,digest
from film_sixth import gated,ROWS,LIMIT
from film_ear import file
def run(path):
    op=Min(path)
    rng=np.random.default_rng(86412)
    tests=0
    tails=0
    witness=0
    for r in (1,2,7,15,66):
        for low in (2,10000000):
            tags=np.array([1<<(i%49)for i in range(N+K)],dtype='<i8')
            E=rng.integers(0,low,(r,16))
            D=rng.integers(0,low,(r,16,N+K))
            live=rng.integers(0,1<<10,(r,16))
            live[:,:2]=0
            live[:,3]=1
            E[:,0]=1
            E[:,1]=0
            # Zero service on the first row makes the fallback a meaningful case.
            live[0,:]=0
            if r>2:
                D[1,:,:]=0
                E[1,:]=0
                live[1,3:]=7
                D[2,0,0]=OMIT
            W=weight(tags[:N],np.zeros(N,dtype='<i8'),np.ones(N,dtype=bool))
            old=pick(op,E,D[:,:,:N],live,W,True,True)
            score,j=op.score(D[:,:,:N],live,W)
            vacant=(score>=OMIT).all(1)
            ref=(E,old,score,j,vacant)
            unmasked=np.argsort(E+score,axis=1,kind='stable')
            tails+=int(((old['rank']!=unmasked).any(1)&~vacant).sum())
            for k in (0,1,75,150,225,300,375):
                p=combine(op,D[:,:,N:],tags[N:],live,ref,k)
                if k==0:check(digest(p)==digest(old),'zero')
                col=N+k
                for i in range(r):
                    if vacant[i]:
                        check(all(np.array_equal(p[t][i],old[t][i])for t in ('who','rank','cost','role')),'empty')
                    else:
                        allowed=(live[i,:,None]&tags[:col])!=0
                        x=np.where(allowed,D[i,:,:col],INF)
                        m=x.min(1)
                        rank=np.argsort(np.where(m>=OMIT,INF,E[i]+m),kind='stable')
                        z=rank[0]
                        check((rank==p['rank'][i]).all() and z==p['who'][i] and
                             x[z].argmin()==p['role'][i]and m[z]+E[i,z]==p['cost'][i],'combined')
                        witness+=int(p['role'][i]>=N)
                    tests+=1
    check(tails>0 and witness>0,'coverage')
    p=dict(cost=np.full(ROWS,9000),who=np.zeros(ROWS,dtype=int),rank=np.tile(np.arange(16),(ROWS,1)),
           role=np.zeros(ROWS,dtype=int),fallback=0)
    q=dict(p,cost=np.arange(ROWS),who=np.ones(ROWS,dtype=int),role=N+np.arange(ROWS)%K)
    x,stat=gated(p,q,['A']*N+['D']*K)
    chosen=np.flatnonzero(x['who']==1)
    check(len(chosen)==LIMIT and np.array_equal(chosen,np.arange(LIMIT)) and
          stat['best']['affected_upper']==10,'capped')
    return dict(source=file(Path(__file__)),masked_orders=tests,new_winners=witness,
                difference_without_sentinel=tails,capped=stat,rows=op.rows)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
