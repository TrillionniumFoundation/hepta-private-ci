"""Evaluate direct multiclass moments and an inherited binary gate on a third domain."""
from events import *
sys.path.insert(0,str(HERE.parent/'general'))
from subsets import data as previous_data
from learner import np,design,episode_weight,mass,direct,empirical
from time import perf_counter
REPLY=('reply',);LAMS=(.3,3.,30.,300.)
def blind(rows):
    def f(a):return a if a in ('start','reply')else'call'
    for r in rows:
        b,last,res,seen,u,n=r[4]
        yield r[:4]+((b,f(last),res,tuple(map(f,seen)),u,n),)+r[5:]
def inherit():
    A=np.zeros((768,768));B=np.zeros((768,1));tot=0
    for dm,acts,rows in previous_data():
        z=[r for r in rows if r[0]=='train']
        X=design(list(blind(z)));w=episode_weight([x[2] for x in z])
        y=np.array([r[5]!='reply'for r in z],float)[:,None]
        G,H=mass(X,y,w);A+=G;B+=H;tot+=w.sum()
    return A/tot,B/tot
def weights(rows,I):
    keys=[rows[i][2]for i in I]
    counts=Counter(e[:2]for e in set(keys))
    assert set(counts.values())=={4}
    return episode_weight(keys)
def rate(w,x):
    return float(w@x/w.sum()) if len(w)>0 else None
def metric(rows,I,calls,pred):
    # Strings in the test set are compared after model prediction. No test class indexing.
    y=[rows[j][5]for j in I]
    w=weights(rows,I);call=np.array([a!=REPLY for a in y]);multi=np.array([len(a)>1 for a in y])
    hit=np.array([a==b for a,b in zip(y,pred)])
    ep=defaultdict(list);task=defaultdict(list);temp=defaultdict(list)
    for j,i in enumerate(I):ep[rows[i][2]].append(j)
    by={rows[i][2][0]:rows[i][3] for i in I}
    for e,J in ep.items():task[e[0]].append(float(hit[J].mean()))
    for k,ls in task.items():temp[by[k]].append(float(np.mean(ls)))
    avg=rate(w,hit)
    assert abs(avg-np.mean([np.mean(v)for v in task.values()]))<1.e-10
    return dict(n=len(I),calls=int(call.sum()),bundles=int(multi.sum()),episodes=len(ep),complete=sum(int(hit[J].all())for J in ep.values()),
        balanced=avg,micro=float(hit.mean()),first=rate(w,np.array([a[0]==b[0] for a,b in zip(y,pred)])),
        gate=rate(w,call==np.array([a!=REPLY for a in pred])),bundle_match=int(hit[multi].sum()),
        tool_top=float(hit[call].mean()),unseen=int(sum(a not in calls for a in y)),
        template_scores=[np.mean(temp[s])for s in sorted(temp)])
def fit(rows,X,Z,prior,j):
    def ids(s,src):return np.array([i for i,r in enumerate(rows)if r[j]==s and r[2][1]in src])
    I=ids('train',KNOWN);D=ids('dev',KNOWN);V=weights(rows,D)
    y_dev=[rows[i][5]for i in D];wd=V/V.sum();auc=lambda a:float(wd@np.array([x==b for x,b in zip(y_dev,a)]))
    acts=sorted({rows[i][5]for i in I});idx={a:i for i,a in enumerate(acts)}
    choice={};models={}
    for s,src,ce in [(t,[t],False)for t in KNOWN]+[('joint',KNOWN,False),('CE',KNOWN,True)]:
        K=ids('train',src);w=weights(rows,K)
        y=np.eye(len(acts))[[idx[rows[i][5]]for i in K]]
        G,H=mass(X[K],y,w);xr=X[D]
        entries=[];best=-1
        for lam in (LAMS[:3] if ce else LAMS):
            if ce:
                W,diag=empirical(X[K],y,w,lam,'logistic',niter=1400)
                assert diag['converged'],diag
            else:W=direct(G,H,lam);diag={}
            value=auc([acts[q] for q in (xr@W).argmax(1)])
            entries.append(dict(lam=lam,score=value,diag=diag))
            if value>best:best=value;models[s]=W
        choice[s]=entries
        print(j,s,len(acts),best,flush=True)
    w=weights(rows,I)
    tool=np.array([rows[i][5]!=REPLY for i in I])
    G,H=mass(Z[I],tool[:,None].astype(float),w)
    candidates=[]
    # Full original per-episode weights for conditional MSE restricted to positive rows.
    calls=[a for a in acts if a!=REPLY];label={a:j for j,a in enumerate(calls)}
    Y=np.eye(len(calls))[[label[rows[i][5]]for i in I[tool]]]
    gt,ht=mass(X[I[tool]],Y,w[tool]);cond={a:direct(gt,ht,a)for a in LAMS}
    lookup={a:[calls[z]for z in (X[D]@W).argmax(1)]for a,W in cond.items()}
    gate={};zs=Z[D]
    for alpha in [0.,.1,.5,1.,3.]:
        for lam in LAMS:
            Q=direct((G+alpha*w.sum()*prior[0])/(1+alpha),(H+alpha*w.sum()*prior[1])/(1+alpha),lam)
            gate[alpha,lam]=Q
            c=(zs@Q).ravel()>.5
            for rho,p in lookup.items():
                val=auc([a if b else REPLY for a,b in zip(p,c)])
                candidates.append(dict(mix=alpha,lam=lam,rho=rho,score=val))
    choice['hurdle']=candidates
    a0=max((e for e in candidates if e['mix']==0),key=lambda e:e['score'])
    a1=max(candidates,key=lambda e:e['score'])
    a2=max((e for e in candidates if e['mix']>0),key=lambda e:e['score'])
    chosen=dict(local=a0,transfer=a1,forced=a2)
    name=('template','task')[j];write('selection_'+name,dict(grid=choice,hurdle=chosen))
    J=ids('test',ALL)
    predictions={s:[acts[q] for q in (X[J]@W).argmax(1)]for s,W in models.items()}
    for k,d in chosen.items():
        g=(Z[J]@gate[d['mix'],d['lam']]).ravel()>.5
        predictions[k]=[calls[q]if c else REPLY for q,c in zip((X[J]@cond[d['rho']]).argmax(1),g)]
    predictions['reply']=[REPLY]*len(J)
    support={s:set(rows[i][5]for i in ids('train',[s]))for s in KNOWN}
    report={}
    for k,users in dict(known=KNOWN,shift=SHIFT,mini=['m'],workflow=['fw','ow'],all=ALL).items():
        sub=np.array([m for m,i in enumerate(J)if rows[i][2][1]in users])
        report[k]={s:metric(rows,J[sub],support.get(s,acts),[p[i]for i in sub])for s,p in predictions.items()}
        print(name,k,{s:round(v['balanced'],4)for s,v in report[k].items()},flush=True)
    return dict(train=len(I),dev=len(D),test=len(J),vocabulary=len(acts),selection=sha((HERE/('selection_'+name+'.json')).read_bytes()),scores=report)
def run():
    rows,a=data();assert a==read('audit')
    X=design(rows);Z=design(list(blind(rows)))
    prior=inherit();out={}
    for j,s in enumerate(['template','task']):
        out[s]=fit(rows,X,Z,prior,j)
        write('scores_'+s,out[s])
if __name__=='__main__':run()
