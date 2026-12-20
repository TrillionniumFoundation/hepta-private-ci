"""The complete five-teacher power set on matched profiles and teacher-balanced mass."""
from align import *
from itertools import combinations
T='gscfo'
NAMES=[''.join(c)for k in range(1,6)for c in combinations(T,k)]
GRID=(.03,.3,3.,30.,300.)
def save(name,x):
    (ROOT/name).write_text(json.dumps(x,sort_keys=True,indent=1,allow_nan=False)+'\n')
def data():
    v1,_=records(['train','dev','test'])
    assert sha((D/'manifest.json').read_bytes())=='1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489'
    for dm in ('airline','retail'):
        acts=roster(dm)+(['get_flight_status']if dm=='airline'else[])
        roster_cache[dm]=acts
        rows=[r+(1,)for r in v1 if r[1]==dm and (r[0]!='train'or r[2][3]<4)]+newrows(dm)
        P={s:set.intersection(*({r[2][0] for r in rows if r[0]==s and r[2][1]==t}for t in T))for s in ('train','dev','test')}
        assert len(set.union(*P.values()))==sum(map(len,P.values()))
        keep=[r for r in rows if r[2][0]in P[r[0]]]
        yield dm,acts,keep
def counts(rows):
    result={}
    for s in ['train','dev','test']:
        sub={}
        for t in T:
            z=[r for r in rows if r[0]==s and r[2][1]==t]
            ep=set(r[2]for r in z)
            n=Counter(x[2]for x in ep)
            assert set(n.values())==({8} if t=='s'and s!='train'else{4})
            sub[t]=dict(episodes=len(ep),decisions=len(z),bundles=sum(r[6]>1 for r in z),tasks=len(n),profiles=len({e[0]for e in ep}))
        result[s]=sub
    return result
def index(rows,s,t=T,n=100):
    return np.array([j for j,r in enumerate(rows)if r[0]==s and r[2][1]in t and r[2][-1]<n])
def judge(ep):
    p=sorted(set(e[0]for e in ep))
    roster={(z,t):i for i,(z,t)in enumerate((z,t)for z in p for t in T)}
    g=np.array([roster[e[:2]]for e in ep])
    w=episode_weight(ep)
    w/=np.bincount(g,weights=w)[g]
    assert len(set(g))==len(roster)
    return p,lambda h:np.bincount(g,w*h).reshape(len(p),len(T))
def collect(scores):
    return dict(all=float(scores.mean()),old=float(scores[:,:2].mean()),new=float(scores[:,2:].mean()),
                sources=dict(zip(T,scores.mean(0))))
def agg(train,s):
    return tuple(sum(train[t][j] for t in s)/len(s)for j in range(2))
def run():
    out={};values=defaultdict(list);names=[];matched=defaultdict(list)
    for dm,acts,rows in data():
        y=np.array([acts.index(r[5]) for r in rows]);X=design(rows)
        d=out[dm]=dict(samples=counts(rows))
        train={}
        for t in T:
            ids=index(rows,'train',t)
            w=episode_weight([rows[j][2]for j in ids])
            assert abs(w.sum()-100*d['samples']['train'][t]['profiles'])<1.e-6
            train[t]=mass(X[ids],np.eye(len(acts))[y[ids]],w)
        I=index(rows,'dev');p,metric=judge([rows[i][2]for i in I]);A=X[I]
        candidates={};fits={}
        for s in NAMES:
            G,H=agg(train,s);choices=[]
            for lam in GRID:
                W=direct(G,H,lam)
                val=metric((A@W).argmax(1)==y[I]).mean()
                choices.append(val)
                if choices.index(max(choices))==len(choices)-1:fits[s]=W
            candidates[s]=dict(lam=GRID[int(np.argmax(choices))],scores=choices)
        d['dev']=candidates
        save('selection_'+dm+'.json',candidates)
        for n,acc in [(100,values),(4,matched)]:
            I=index(rows,'test',n=n);p,metric=judge([rows[i][2]for i in I]);A=X[I]
            if n==100:names.extend(p)
            for s in NAMES:
                acc[s].append(metric((A@fits[s]).argmax(1)==y[I]))
        d['scores']={s:collect(values[s][-1])for s in NAMES}
        print(dm,len(rows),d['scores'][T],flush=True)
    v={s:np.concatenate(values[s])for s in NAMES}
    assert len(names)==len(set(names))==17
    out['aggregate']={s:collect(v[s])for s in NAMES}
    out['matched']={s:collect(np.concatenate(matched[s]))for s in NAMES}
    out['pairs']={}
    for s in ('gs','cfo',*[q for q in NAMES if len(q)==4]):
        out['pairs'][s]={z:paired(dict(zip(names,v[T][:,i].mean(1))),dict(zip(names,v[s][:,i].mean(1)))) for z,i in [('all',slice(None)),('old',slice(0,2)),('new',slice(2,None))]}
    # Increment over nonempty predecessors, conditional on not being first.
    ext={}
    for j,t in enumerate(T):
        terms=[s for s in NAMES if t not in s]
        weights=[1/(4*math.comb(4,len(s)))for s in terms]
        assert abs(sum(weights)-1)<1.e-10 and len(terms)==15
        diffs=np.array([(v[''.join(a for a in T if a in s+t)]-v[s]).mean(axis=0) for s in terms])
        avg=np.array(weights)@diffs;others=diffs[:,np.arange(5)!=j].mean(1)
        ext[t]=dict(own=avg[j],other=np.delete(avg,j).mean(),to=dict(zip(T,avg)),positive_on_others=int((others>0).sum()),min_others=others.min(),max_others=others.max())
    out['increment']=ext
    out['plan_sha']=sha((ROOT/'align_plan.json').read_bytes())
    out['holdout_order_digest']=sha(''.join(names))
    save('powerset.json',out)
    save('profile_scores.json',{s:v[s].round(12).tolist()for s in NAMES})
    print('aggregate',[(a,out['aggregate'][a]['all'])for a in NAMES])
    print('new/old',out['pairs']['gs'],out['pairs']['cfo'])
if __name__=='__main__':run()
