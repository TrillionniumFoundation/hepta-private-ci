"""Identify task-level support of each exact exclusion."""
from base import *
from rapid import relax,confirm

class Locks:
    def __init__(self,tasks,which):
        self.tasks=tasks
        self.B=[system4(t) for t in tasks]
        self.X=vectors(which)
        groups,self.masks=coverage(tasks,self.X)
        self.open=[j for j,m in enumerate(self.masks) if m==0]
        self.core=[tuple(j for j,m in enumerate(self.masks) if m==1<<k) for k in range(3)]
        self.offset=np.array([len(b[0]) for b in self.B])
        self.cache={}
    def obstruction(self,slot,j,removed=()):
        key=slot,j,tuple(sorted(removed))
        if key in self.cache:return self.cache[key]
        ids=tuple(v for v in self.core[slot] if v not in removed)+(j,)
        stages=relax(self.B,ids,7)
        answer=None
        if stages is not None:
            t=[self.tasks[i] for i in ids]
            gap=confirm(t,stages)
            if gap is not None:
                lut=np.repeat(np.array(ids),self.offset[list(ids)])
                active=set(int(lut[k%len(lut)]) for stage in stages for k,w in stage)
                assert j in active
                answer=(tuple(sorted(active-{j})),stages,gap)
        self.cache[key]=answer
        return answer

if __name__=='__main__':
    tasks,_=data()
    tab=Locks(tasks,'escape')
    print('groups',[len(c) for c in tab.core])
    for j in tab.open:
        rows=[]
        for i in range(3):
            support,w,gap=tab.obstruction(i,j)
            rows.append((len(support),len(w),round(float(-gap),5)))
        print(j,rows,flush=True)
