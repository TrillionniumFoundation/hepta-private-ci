from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'general'))
from subsets import *
VARIANTS=['g','s','c','f','o','gs','cfo','gc','gsc','gsco',T]
def write(file,d):
    (HERE/file).write_text(json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n')
def sel(ids,source,j):
    # Deterministic uniform pseudo-random ordering shared by all assignments.
    return sorted(ids,key=lambda e:sha(repr((437927,j,e))))
def sample(rows):
    hist=defaultdict(list);pool=defaultdict(lambda:defaultdict(set))
    for i,r in enumerate(rows):
        if r[0]!='train':continue
        ep=r[2];hist[ep].append(i);pool[ep[0]][ep[1]].add(ep)
    allcnt=defaultdict(Counter)
    for j in range(10):
        roles={p:{t:sel(ids,t,j)for t,ids in v.items()}for p,v in pool.items()}
        for v in VARIANTS:
            I=[];episodes=[]
            for p in sorted(roles):
                a=(int(sha('slot|'+p),16)+j)%len(v)
                v0=v[a:]+v[:a]
                k=Counter((v0*4)[:4])
                chosen=[e for t,n in k.items()for e in roles[p][t][:n]]
                assert len(set(chosen))==4
                if v==T:allcnt[p].update(e[1]for e in chosen)
                episodes+=chosen
                for e in chosen:I.extend(hist[e])
            w=np.array([25/len(hist[rows[i][2]])for i in I])
            assert abs(w.sum()-100*len(pool))<1.e-7
            yield j,v,I,w,Counter(e[1]for e in episodes),sha(repr(episodes))
    assert all(set(c.values())=={8} for c in allcnt.values())
def run():
    results=defaultdict(list);sizes=defaultdict(list);names=[];traces={}
    for dm,acts,rows in data():
        X=design(rows);y=np.array([acts.index(r[5]) for r in rows])
        D=index(rows,'dev');E=index(rows,'test')
        _,val=judge([rows[i][2] for i in D])
        p,test=judge([rows[i][2]for i in E]);names+=p
        A=X[D];B=X[E]
        tr=[]
        for j,s,I,w,c,h in sample(rows):
            G,H=mass(X[I],np.eye(len(acts))[y[I]],w)
            best=-1.;scores=[]
            for lam in GRID:
                W=direct(G,H,lam);acc=val((A@W).argmax(1)==y[D]).mean()
                scores.append(float(acc))
                if lam==30.:fix=W
                if acc>best:best=acc;chosen=W
            for m,model in [('selected',chosen),('fixed',fix)]:
                results[m,dm,s].append(test((B@model).argmax(1)==y[E]))
            sizes[dm,s].append((len(I),int((y[I]!=acts.index('reply')).sum())))
            tr.append(dict(round=j,s=s,ep=c,digest=h,nrows=len(I),tools=sizes[dm,s][-1][1],dev=scores,lam=GRID[int(np.argmax(scores))]))
        traces[dm]=tr
        print(dm,len(tr),flush=True)
    assert sha(''.join(names))==json.loads((ROOT/'powerset.json').read_text())['holdout_order_digest']
    summary={}
    matrices={}
    for m in ('selected','fixed'):
        d=summary[m]={}
        z={s:np.concatenate([results[m,dm,s]for dm in traces],axis=1) for s in VARIANTS}
        matrices[m]={s:x.mean(axis=2).round(12).tolist()for s,x in z.items()}
        for s,v in z.items():
            rr=(v-z['gs']).mean(axis=(1,2))
            d[s]=dict(**collect(v.mean(0)),
                training_rows_tools=np.sum([sizes[dm,s]for dm in traces],axis=0).mean(0).tolist(),
                range_per_round=[v.mean((1,2)).min(),v.mean((1,2)).max()],
                beats_gs=int((rr>0).sum()),range_delta=[rr.min(),rr.max()],
                pair=paired(dict(zip(names,v.mean((0,2)))),dict(zip(names,z['gs'].mean((0,2))))))
        print(m,[(s,round(a['all'],5))for s,a in d.items()],d[T]['pair'])
    write('budget_panels.json',matrices)
    write('budget_train.json',traces)
    write('budget.json',dict(plan=sha((HERE/'budget_plan.json').read_bytes()),**summary))
if __name__=='__main__':run()
