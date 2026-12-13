"""Thirty-six predictor programs. Each author composes its successor from previous results."""
from pathlib import Path
import numpy as np,itertools,json,gzip,sys,csv
from scipy.stats import t
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'circuit'))
from adapt import bits
import online
NAMES='inherited same_parent static reset_worker direct uniform meta pooled cumulative majority gate'.split()
# 4 binary choices for each program that edits the worker and proposes the next editor.
# Low bit controls prior mix, next bit controls recent vs cumulative, third controls
# temperature, fourth controls which score the author uses to select a successor.
MENU=np.arange(16)
ROOT=np.zeros(36)
ROOT[12:24]=1/12
def sm(v):
    w=np.exp(v-v.max())
    return w/w.sum()
def write(a,parent,history):
    if not history:return ROOT.copy()
    mix=.0 if a&1 else .5
    mu=history[-1] if a&2 else np.mean(history,axis=0)
    return mix*parent+(1-mix)*sm((32 if a&4 else 8)*mu)
def nominate(a,scores,local=True):
    if not scores:return 0
    s=scores[-1] if a&8 else np.mean(scores,axis=0)
    # The incumbent, then single-instruction edits, ties first.
    pool=[a]+([a^b for b in (1,2,4,8)] if local else [k for k in MENU if k!=a])
    return pool[int(np.argmax(s[pool]))]
def predict(w):
    x,major,s,y=bits(w)
    panel=[]
    for mass in (.25,.50,.75):
        pri=np.r_[np.full(6,mass/6),np.full(10,(1-mass)/10)]
        for g in s:
            for rate in (2,8,32):
                weights=pri*np.exp(rate*g)
                margin=(weights*(2*x-1)).sum(axis=1)
                panel.append(np.where(abs(margin)<=weights.sum(axis=1)*1e-13,major,margin>0))
    return np.array(panel,dtype=int),major,y
def vote(x,w,maj):
    d=np.asarray(w)@(2*x-1)
    return np.where(abs(d)<=1.e-13,maj,d>0)
def series(windows):
    archive=[]
    authored=[[],[],[]]
    parents=[ROOT,ROOT,ROOT]
    au=[0]*3
    opp=0
    pooled=np.zeros(12)
    outer=np.zeros(12)
    hard=list(online.policy(windows))
    static=ROOT
    for j,w in enumerate(windows):
        x,maj,y=predict(w)
        core=x[12:24]
        # These three populations have independent ancestry and independent author credit.
        workers=[];candidates=[];siblings=[]
        for k in range(3):
            au[k]=nominate(au[k],authored[k],k!=2)
            parent=parents[k] if k!=1 else ROOT
            # The nomination bit also controls the comparison used by the worker.
            programs=np.stack([write(a,parent,archive[-2:] if a&8 else archive)for a in MENU])
            proposals=vote(x,programs,maj)
            workers.append(proposals[au[k]])
            candidates.append(programs[au[k]])
            siblings.append(proposals)
        static=write(0,static,archive)
        assert np.array_equal(vote(x,write(0,parents[0],archive),maj),siblings[0][0])
        yhat=np.stack([workers[0],siblings[0][0],vote(x,static,maj),workers[1],workers[2],
                       vote(x,ROOT,maj),vote(core,sm(8*outer),maj),vote(core,sm(8*pooled/max(1,opp)),maj)])
        # Resolve only after every proposal is made. Two hard controls use the frozen scorer.
        hits=(yhat==y).sum(axis=1).tolist()
        hits += [hard[j][3+online.NAMES.index(k)]for k in NAMES[-3:]]
        changed=(yhat!=yhat[0]).sum(axis=1).tolist()
        yield [j+1,len(y),au[0],au[1],au[2],*changed,*hits]
        for k in range(3):
            authored[k].append((siblings[k]==y).mean(axis=1)-hits[5]/len(y))
        parents=candidates
        archive.append((x==y).mean(axis=1))
        outer+=archive[-1][12:24]
        pooled+=(core==y).sum(axis=1)-hits[5]
        opp+=(core.max(0)!=core.min(0)).sum()
def evaluate(f):
    rows=json.loads(gzip.decompress((HERE/(f+'.json.gz')).read_bytes()))
    res=[[sid,*r]for sid,_,_,windows in rows for r in series(windows)]
    with (HERE/(f+'.csv')).open('w')as fh:
        wr=csv.writer(fh,lineterminator='\n');wr.writerow(['id','window','n','author','reset_author','direct_author',*['diff_'+k for k in NAMES[:8]],*NAMES]);wr.writerows(res)
    v=np.array([np.array(r[-len(NAMES):])/r[2] for r in res]).reshape(len(rows),6,-1)
    print(f,len(set(r[1]for r in rows)),sum(r[2]for r in res),v.mean((0,1)),flush=True)
    out=[]
    for j in [0,4,5,6]:
        z=v[:,j-1] if j else v.mean(1)
        for i,k in enumerate(NAMES[1:],1):
            d=z[:,0]-z[:,i];n=len(d)
            mu=d.mean();se=d.std(ddof=1)/np.sqrt(n)
            p=t.sf((mu-.001)/se,n-1) if se else float(mu<=.001)
            out.append([f,j,k,n,mu,mu-t.ppf(1-.05/80,n-1)*se,p,0])
    return out
if __name__=='__main__':
    tests=evaluate('Weekly')+evaluate('Daily')
    assert len(tests)==80
    prev=0
    for i,row in enumerate(sorted(tests,key=lambda r:r[-2])):
        prev=min(1,max(prev,(80-i)*row[-2]));row[-1]=prev
    with (HERE/'tests.csv').open('w')as fh:
        wr=csv.writer(fh,lineterminator='\n');wr.writerow('frequency window comparison n gain lower p holm'.split());wr.writerows(tests)
    print('Holm',sum(r[-1]<.05 for r in tests))
