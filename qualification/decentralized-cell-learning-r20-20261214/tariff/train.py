"""Nested, account- and teacher-disjoint readouts using only public simulators."""
import os,sys,hashlib,json,csv
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
VIEWS=HERE.parent/'views'
if not VIEWS.exists():VIEWS=HERE.parent/'cand_views20'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(HERE/'design.md')=='c3f34a70b3e455b69577a98f94bc8c9ecac55dc5c94e803b2796d1e6cd348d9f'
assert sha(VIEWS/'words.json')=='8f02955eda3e674c42d412a2e6628d7a4e3410422a2f46074fe1b9126765e625'
assert sha(VIEWS/'words.csv')=='b132b9798c5352592038f3fe93648272290bd5a7f62f5f4e2e2c61d6f1cef9d5'
prior=json.loads((VIEWS/'words.json').read_bytes())
for row in [prior,json.loads((VIEWS/'sweeps.json').read_bytes())]:
    assert all(sha(VIEWS/k)==h for k,h in row['pins'].items())
sys.path.insert(0,str(VIEWS))
import words as w
d,np=w.d,w.np
N=w.N
ARMS=['wsp','words_now','words','average_now','average','joint_now','joint']
K=len(ARMS)
with (VIEWS/'words.csv').open()as f:
    old={(int(r['fold']),r['method']):r for r in csv.DictReader(f)}

def inner_rows(f,tr,starts,corpus):
    # One held-out diagonal of paired teacher / account groups.
    owners=np.unique(d.owner[tr]);np.random.default_rng(20261214+f).shuffle(owners)
    seen=[]
    for j,s in enumerate(sorted(set(d.source[tr]))):
        match=np.isin(d.owner[tr],owners[j::3])
        val=tr[(d.source[tr]==s)&match]
        fit=tr[(d.source[tr]!=s)&~match]
        assert len(val)>0 and not np.intersect1d(fit,val).size
        test_visible=np.unique(np.concatenate([np.arange(starts[i],i+1)for i in val]))
        for x in (d.owner,d.source,d.prefix,w.alias):
            fit=fit[~np.isin(x[fit],x[test_visible])]
        for x,valid in corpus.masks:
            fit=fit[~valid[fit]|~np.isin(x[fit],x[test_visible[valid[test_visible]]])]
        fit=w.isolate(corpus,starts,fit,test_visible)
        fit,sizes,L=w.converge(corpus,starts,fit,test_visible)
        for x in (d.owner,d.source,d.prefix,w.alias):
            assert not np.intersect1d(x[fit],x[test_visible]).size
        assert np.isin(fit,tr).all()and np.isin(val,tr).all()
        seen.extend(val)
        yield fit,val,L,sizes
    assert len(set(seen))==len(seen)

class Trial:
    """Features and learned parameters have no label access during inference."""
    def __init__(self,tr,te,L,central):
        self.x=d.X[te]
        self.l=L[te]
        self.head=[]
        for bit in (0,1):
            r=tr[d.X[tr,47]==bit]
            groups=[np.flatnonzero(d.source[r]==s)for s in sorted(set(d.source[r]))]
            assert len(groups)==(3 if central else 2)
            ids=d.choose(sum(w.selector(r[j])for j in groups),256)
            a=d.feat(d.X[r],ids);b=L[r];y=d.Y[r]
            h=w.reg(w.cross(groups,a,a));g=w.reg(w.cross(groups,b,b))
            c=w.cross(groups,a,y);e=w.cross(groups,b,y);t=w.cross(groups,a,b)
            heads={0:w.invmul(h,c)}
            for now,m in ((1,512),(2,1024)):
                it=t[61:62,:m]
                heads[now]=w.invmul(np.block([[h[61:62,61:62],it],[it.T,g[:m,:m]]]),np.vstack((c[61],e[:m])))
                u,v=w.schur(h,g[:m,:m],t[:,:m],c,e[:m])
                heads[now+4]=(u,v)
                if central:
                    center=np.column_stack((a,b[:,:m]))
                    fitted=w.invmul(w.reg(center.T@center),center.T@y)
                    assert np.max(abs(np.vstack((u,v))-fitted))<1e-8
                    heads[now+6]=fitted
            self.head.append((ids,heads))

    def request(self,rows,arm,screen=None,muted=False):
        out=np.zeros((len(rows),27))
        for bit,(ids,h) in enumerate(self.head):
            at=np.flatnonzero(self.x[rows,47]==bit)
            if not len(at):continue
            r=rows[at]
            if arm==0:
                out[at]=d.feat(self.x[r],ids)@h[0]
                continue
            width=512 if arm%2 else 1024
            if arm<=4:
                b=np.zeros((len(r),27))
                if not muted:
                    wb=h[1 if arm%2 else 2]
                    b=wb[0]+self.l[r,:width]@wb[1:]
                out[at]=b if arm<=2 else (screen[r]+b)/2
            elif arm<=6:
                u,v=h[arm]
                out[at]=d.feat(self.x[r],ids)@u
                if not muted:out[at]+=self.l[r,:width]@v
            else:
                out[at]=np.column_stack((d.feat(self.x[r],ids),self.l[r,:width]))@h[arm]
        return out

    def all_readouts(self):
        rows=np.arange(len(self.x))
        a=self.request(rows,0)
        return np.stack([a]+[self.request(rows,k,a)for k in range(1,K)])

def margins(s):
    i=s[...,1:].argmax(-1)+1
    m=np.take_along_axis(s,i[...,None],axis=-1)[...,0]-s[...,0]
    assert np.max(abs(m))<1000
    return i,m

def thresholds(scores,y):
    best,gap=margins(scores)
    grid=np.r_[-1000,np.arange(-100,101)/100,1000]
    z=[]
    for i,g in zip(best,gap):
        pred=np.where(g[None,:]>grid[:,None],i,0)
        payoff=np.sum(pred==y,axis=1)-np.sum((pred!=0)&(y==0),axis=1)
        z.append(grid[np.flatnonzero(payoff==payoff.max())[-1]])
    return np.array(z)

def decisions(scores,t):
    chosen,m=margins(scores)
    return np.where(m>t[:,None],chosen,0)

def bins(a,t,history):
    g=margins(a)[1]-t
    return history.astype(int)*4+np.searchsorted([-.2,0.,.2],g,side='left')

def calibration(f,tr,starts,corpus):
    scores=[];held=[];details=[]
    for fit,val,L,sizes in inner_rows(f,tr,starts,corpus):
        trial=Trial(fit,val,L,False)
        scores.append(trial.all_readouts());held.append(val)
        details.append(dict(fit=len(fit),val=len(val),iterations=len(sizes)))
    val=np.concatenate(held)
    scores=np.concatenate(scores,axis=1)
    t=thresholds(scores,d.y[val])
    pred=decisions(scores,t)
    utility=(pred==d.y[val]).astype(int)-((pred!=0)&(d.y[val]==0)).astype(int)
    group=bins(scores[0],t[0],corpus.masks[1][1][val])
    counts=np.bincount(group,minlength=8)
    values=np.stack([utility[:,group==j].sum(1)for j in range(8)])
    assert np.array_equal(values.sum(0),utility.sum(1))
    return t,counts,values,details

def folds(tau):
    starts=w.endpoints(tau)
    corpus=w.Corpus(tau)
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=w.isolate(corpus,starts,tr,te)
        tr,sizes,L=w.converge(corpus,starts,tr,te)
        assert sizes==prior['sizes'][f]
        t,counts,values,details=calibration(f,tr,starts,corpus)
        trial=Trial(tr,te,L,True)
        yield f,trial,te,corpus.masks[1][1][te],t,counts,values,details

if __name__=='__main__':
    f,trial,te,h,t,n,v,details=next(folds(Path(sys.argv[1])))
    scores=trial.all_readouts()
    pred=decisions(scores,np.zeros(K))
    for k in range(K):
        assert int((pred[k]==d.y[te]).sum())==int(old[f,ARMS[k]]['hit'])
    print('First fold verified',details,len(te))
