"""Remove multiply-covered tasks and avoid needless constraints before swapping groups."""
from search import *
from smaller import certificate

def dist(B,X):
    p=concat(B,list(range(len(B))))
    offsets=np.r_[0,np.cumsum([len(b[0]) for b in B])[:-1]]
    return np.stack([np.maximum.reduceat(deficit(y,p),offsets) for y in X])

def relabel(B,X,k,seed,limit):
    rng=np.random.default_rng(seed)
    motion={}
    best=len(B)
    prev=None
    for it in range(limit):
        d=dist(B,X)
        ok=d<0.
        missing=np.flatnonzero(np.sum(ok,axis=0)==0)
        primary=[np.flatnonzero(a&(np.sum(ok,axis=0)==1)).tolist() for a in ok]
        if len(missing)<best or it%10==0:
            best=min(best,len(missing))
            print('move',k,it,'open',len(missing),'best',best,'core',list(map(len,primary)),flush=True)
        if len(missing)==0:
            g=d.argmin(axis=0)
            return [np.flatnonzero(g==j).tolist() for j in range(k)],X
        j=int(rng.choice(missing))
        possible=[]
        fixed={a for a,paid in motion.items() if paid>=it}
        for i in rng.permutation(k):
            g=primary[i]
            z,c=feasible(B,g+[j])
            if z is not None:
                possible.append((0,0.,i,z))
                break
            # Rank a displaced task by its current distance to a different group.
            options=[a for a in c if a not in fixed]
            rng.shuffle(options)
            ordered=sorted(options,key=lambda x:sorted(d[:,x])[1])
            for v in ordered[:5]:
                y,_=feasible(B,[a for a in g if a!=v]+[j])
                if y is not None:
                    score=sorted(d[:,v])[1]+.02*float(y@y)+.02*rng.random()
                    possible.append((1,score,i,y))
                    break
        if not possible:
            for i in rng.permutation(k):
                g=primary[i]
                x,rel=insert(B,g,j,fixed,rng,2)
                if x is not None:
                    possible.append((len(rel),rng.random(),i,x))
            if not possible:
                continue
        _,_,u,y=min(possible,key=lambda z:z[:2])
        X[u]=y
        motion[j]=it+k+1
    return None

def solve_development(k,steps):
    tasks,_=data()
    B=[system4(t) for t in tasks]
    sets,X,bad=pack(B,priority(B),k)
    sol=relabel(B,X,k,2192,steps)
    if sol is None:
        return None
    sets,d=sol
    return certificate(tasks,sets,d)

if __name__=='__main__':
    k=int(sys.argv[1])
    now=clock()
    proposal=solve_development(k,int(sys.argv[2]))
    if proposal is not None:
        print('verified',[a['n'] for a in proposal],flush=True)
        print(record('readouts_'+str(k)+'.json',proposal,'run'))
    print('cpu',(clock()-now)*1.e-9,flush=True)
