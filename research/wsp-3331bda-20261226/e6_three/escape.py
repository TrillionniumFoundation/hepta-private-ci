"""Try moving saturated active tasks before adding new ones to each slot."""
from trade import *

class Escape(Trade):
    def candidates(self,X,d,n,i,missing,locked):
        g=self.group(d,i)
        if not g:return
        tally={}
        dist2=np.delete(d,i,axis=0).min(axis=0)
        for j in missing:
            for v,u in self.pivots(X[i],g,int(j)):
                if u not in locked:
                    tally[u]=tally.get(u,0.)+v
        if not tally:return
        score=lambda q:-(tally[q]**.4)/(dist2[q]+.035)**.4
        v=sorted(tally,key=score)
        chosen=[(j,) for j in v[:5]]
        if len(v)>=6:
            p=self.rng.choice(v[:12],size=4,replace=False)
            chosen.extend([(int(p[0]),int(p[1])),(int(p[2]),int(p[3]))])
        for remove in chosen:
            left=[q for q in g if q not in remove]
            z=self.tilt(X[i],left)
            if z is None:continue
            fit=z
            best=0
            for j in sorted(missing,key=lambda q:d[i,q]*self.rng.uniform(.6,1.2)):
                y=self.tilt(fit,left+[j])
                if y is not None:
                    left.append(j)
                    fit=y
                    best+=1
                elif best==0 and self.rng.random()<.09:break
            if best:
                trial=list(X)
                trial[i]=fit
                yield trial,remove
    def optimize(self,X,steps):
        lock={}
        seen=set()
        incumbent=None
        top=0
        start=clock()
        for it in range(steps):
            d,n=self.note(X)
            missing=np.flatnonzero(n==0).tolist()
            hit=self.n-len(missing)
            if hit>top or it%4==0:
                print('escape',it,hit,max(top,hit),self.checks['solves'],
                   (clock()-start)*1.e-9,flush=True)
            if hit>top:
                top=hit
                incumbent=list(X)
            if not missing:break
            if hit<top-3:
                X=list(incumbent)
                continue
            locked={q for q,t in lock.items() if t>it}
            proposals=[]
            for i in self.rng.permutation(3):
                for trial,removed in self.candidates(X,d,n,i,missing,locked):
                    if self.note(trial)[1].astype(bool).sum()+1>=hit:
                        trial=self.fill(trial,6)
                    score,coverage=self.note(trial)
                    open_ids=np.flatnonzero(coverage==0).tolist()
                    key=tuple(open_ids)
                    penalty=min(2.,score[:,open_ids].min(axis=0).sum())
                    value=len(key)+.2*penalty+.7*(key in seen)+.10*self.rng.random()
                    proposals.append((value,trial,key,removed))
                    if len(key)<len(missing):break
                if proposals and min(p[0] for p in proposals)<len(missing):break
            if not proposals:
                lock.clear()
                continue
            val,X,key,removed=min(proposals,key=lambda a:a[0])
            for u in set(missing)-set(key):lock[u]=it+6
            seen.add(key)
        return incumbent

if __name__=='__main__':
    tasks,_=data()
    mode=sys.argv[1]
    t0=clock()
    if mode=='run':
        opt=Escape(tasks,6603)
        X=opt.optimize(vectors('ports'),22)
    else:X=vectors('escape')
    result=evidence(tasks,X)
    report(result)
    write3('escape.json',result,mode)
    print('cpu',(clock()-t0)*1.e-9)
