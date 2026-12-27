"""Partition tasks by readout demand. Every triple lies in a union of three cells."""
from access import *
from hashlib import sha256
from itertools import combinations_with_replacement

def cluster(B,radius):
    groups=[]
    X=[]
    for i in priority(B):
        scores=[]
        for j,x in enumerate(X):
            s=float(np.max(deficit(x,B[i])))
            scores.append((s,j))
        choices=[]
        for v,j in sorted(scores)[:7]:
            if v<0.:
                choices=[(0,j,X[j])]
                break
            y,d=solve4(concat(B,groups[j]+[i]))
            if y is not None and np.linalg.norm(y)<=radius:
                choices.append((y@y-X[j]@X[j],j,y))
        if choices:
            cost,j,x=min(choices,key=lambda t:t[:2])
            groups[j].append(i)
            X[j]=x
        else:
            q,d=solve4(B[i])
            assert q is not None
            groups.append([i])
            X.append(q)
    return groups

def source_parts(tasks):
    # Split each of the five certified assignments by descending individual norm.
    groups=[row['ids'] for row in read('readouts_5.json')]
    return groups

def parts(B,ids):
    if len(ids)==1:
        raise ValueError('singleton')
    return ids[::2],ids[1::2]

class Boxes:
    def __init__(self,tasks,B,limit,validate):
        self.tasks=tasks
        self.B=B
        self.limit=limit
        self.validate=validate
        self.tried=Counter()
        self.passed=[]
        self.invalid=[]
        self.fingerprints=sha256()
        self.verified=0
        self.worst=1.
        self.maxnorm=0.
        self.maxsize=0
        self.before=clock()
    def search(self,groups,depth):
        groups=list(map(tuple,groups))
        distinct=list(dict.fromkeys(groups))
        ids=[j for g in distinct for j in g]
        q,_=solve4(concat(self.B,ids))
        if q is not None:
            self.tried['pass']+=1
            self.passed.append(sum(1<<j for j in ids))
            self.maxsize=max(self.maxsize,len(ids))
            self.tried['jobs']+=len(ids)
            self.maxnorm=max(self.maxnorm,float(np.linalg.norm(q)))
            if self.validate:
                a,meta=reload_actor(q.reshape(4,49))
                self.fingerprints.update(bytes.fromhex(meta['archive']))
                for j in ids:
                    t=self.tasks[j]
                    fp=physical(t.p,a,t.tree)
                    x=check_gap(t,a)
                    assert fp is not None and x>=F(GAP)
                    self.worst=min(self.worst,float(x),fp)
                    self.verified+=1
            if len(self.passed)%500==0:
                print('ok',len(self.passed),self.tried,(clock()-self.before)*1.e-9,flush=True)
            return
        self.tried['split']+=1
        i=max(range(len(groups)),key=lambda j:len(groups[j]))
        if len(groups[i])==1:
            self.invalid.append(ids)
            return
        if self.limit and depth>=self.limit:
            self.tried['cap']+=1
            return
        left,right=map(tuple,parts(self.B,groups[i]))
        base=[g for g in groups if g!=groups[i]]
        m=len(groups)-len(base)
        for a in range(m+1):
            subgroup=base+[left]*a+[right]*(m-a)
            self.search(subgroup,depth+1)
    def report(self):
        return dict(stats=self.tried,bad=self.invalid[:25],bad_n=len(self.invalid),
             digest=self.fingerprints.hexdigest(),verified=self.verified,maxnorm=self.maxnorm,
             maxsize=self.maxsize,min_gap=self.worst)
if __name__=='__main__':
    tasks,_=data()
    B=[system4(t) for t in tasks]
    radius=float(sys.argv[1])
    num=int(sys.argv[2])
    limit=int(sys.argv[3])
    check_all=bool(int(sys.argv[4]))
    now=clock()
    groups=cluster(B,radius) if radius else source_parts(tasks)
    assert sorted(j for g in groups for j in g)==list(range(307))
    print('groups',len(groups),[len(g) for g in groups],(clock()-now)/1.e9,flush=True)
    solver=Boxes(tasks,B,limit,check_all)
    n=0
    for selected in combinations_with_replacement(groups,num):
        solver.search(selected,0)
        n+=1
        if n%100==0:
            print('progress',n,solver.tried,(clock()-now)/1e9,flush=True)
    print('done',n,solver.report(),(clock()-now)/1e9,flush=True)
