"""Test whether a few hard local obstructions force a third member."""
from access import *
from minimal import EDGES

def hard(B):
    seed=list(dict.fromkeys(i for e in EDGES for i in e))
    ordered=priority(B)
    return seed+[i for i in ordered if i not in seed]

class Finder:
    def __init__(self,B,order,limit):
        self.B=B
        self.ids=order
        self.visits=0
        self.limit=limit
        self.cache={}
        self.maxdepth=0
        self.failed=[]
        self.good=[]
        self.start=clock()
    def fit(self,g):
        if g not in self.cache:
            x,_=solve4(concat(self.B,list(g)))
            self.visits+=1
            self.cache[g]=x
            if x is None:self.failed.append(g)
        return self.cache[g]
    def explore(self,d,a,b,x,y):
        if d>self.maxdepth:
            self.maxdepth=d
            self.good=a,b,x,y
            print('depth',d,self.visits,len(self.failed),(clock()-self.start)/1.e9,flush=True)
        if d==len(self.ids):
            return a,b,x,y
        if self.visits>=self.limit:
            return None
        j=self.ids[d]
        choices=[]
        for side,g,t in ((0,a,x),(1,b,y)):
            z=t if max(deficit(t,self.B[j]))<0 else self.fit(g+(j,))
            if z is not None:
                cost=z@z-t@t
                choices.append((cost,side,z))
            if not d:break
        for _,side,v in sorted(choices,key=lambda item:item[0]):
            res=self.explore(d+1,a,b+(j,),x,v) if side else self.explore(d+1,a+(j,),b,v,y)
            if res is not None:return res
    def propose(self):
        self.explore(0,(),(),np.zeros(196),np.zeros(196))
        return self.good

def loadsub(tasks,ids,v,w):
    groups=[[],[]]
    for j,i in enumerate(ids):
        if i in v:groups[0].append(j)
        elif i in w:groups[1].append(j)
        else:raise ValueError(i)
    return groups

def solve_tasks(tasks,limit):
    B=[system4(t) for t in tasks]
    order=hard(B)
    finder=Finder(B,order,limit)
    a,b,x,y=finder.propose()
    ids=order[:finder.maxdepth]
    groups=loadsub(tasks,ids,a,b)
    sub=[tasks[j] for j in ids]
    arr=certificate(sub,groups,[x,y])
    return dict(ids=ids,bank=arr)
def verify_tasks(tasks,result):
    ids=result['ids']
    assert len(ids)==len(set(ids))
    sub=[tasks[j] for j in ids]
    assert {u for e in EDGES for u in e}<=set(ids)
    assert assemble(sub,result['bank'])==result['bank']
if __name__=='__main__':
    tasks,_=data()
    t=clock()
    result=get('bicolor.json') if sys.argv[1]=='verify' else solve_tasks(tasks,int(sys.argv[2]))
    verify_tasks(tasks,result)
    print('success',len(result['ids']),result['ids'],(clock()-t)*1.e-9,flush=True)
    save('bicolor.json',result,sys.argv[1])
