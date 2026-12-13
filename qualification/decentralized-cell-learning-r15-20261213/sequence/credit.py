"""Fit whether to continue on inner held accounts. No branching on external outcomes."""
from guard import *
alias=np.unique(w.X,axis=0,return_inverse=True)[1]

def initiate(j,m,z,models):
    t=choose(m,z,True)
    if not t:return [],None
    calls=[m.enter(t)]
    if t not in models:return calls,None
    step=np.concatenate([base[j],m.context()])@models[t][-1]
    nxt=choose(m,step,True)
    if not nxt:return calls,None
    q=np.array([1.,z[0],z[t],step[0],step[nxt],step[nxt]-step[0]])
    x=np.concatenate([q,np.outer(E[t],q).ravel(),E[nxt],base[j],m.context()])
    return calls,(x,t,nxt,float(step[nxt]-step[0]))

def extend(calls,j,m,t,models):
    while t and len(calls)<LIMIT:
        calls.append(m.enter(t))
        if t not in models:break
        step=np.concatenate([base[j],m.context()])@models[t][-1]
        t=choose(m,step,True)
    assert all(v is not None for _,v in calls)

def calibrate(tr,isolated=False):
    examples=[]
    for k in sorted(set(w.fold[tr])):
        te=tr[w.fold[tr]==k]
        keep=w.fold[tr]!=k
        for col in (alias,w.prefix):
            keep&=~np.isin(col[tr],col[te])
        rows=tr[keep]
        for col in (alias,w.prefix,w.owner):
            assert not set(col[rows])&set(col[te])
        first=w.scores(w.rebuild(rows),te)
        models=fit(rows)
        for i,(j,m) in enumerate(windows(te)):
            assert j==te[i]
            calls,choice=initiate(j,m,first[i],models)
            if choice is None:continue
            x,t,nxt,_=choice
            stop=calls==gold[j]
            parent=m.st.copy() if isolated else None
            extend(calls,j,m,nxt,models)
            if isolated:m.st=parent
            gain=int(calls==gold[j])-int(stop)
            examples.append((x,t,gain,len(calls)-1))
    X,tool,y,c=map(np.asarray,zip(*examples))
    h=np.column_stack([y,c])
    beta=np.linalg.solve(X.T@X+16*np.eye(X.shape[1]),X.T@h)
    if isolated:
        u=X[:,:6*28]
        small=np.linalg.solve(u.T@u+16*np.eye(u.shape[1]),u.T@h)
        beta=(beta,small)
    avg=E[tool].T@y
    return beta,avg,dict(examples=len(y),wins=int(sum(y>0)),losses=int(sum(y<0)))

def evaluate(te,first,models,critic,arm):
    beta,avg,_=critic
    for i,(j,m) in enumerate(windows(te)):
        assert j==te[i]
        calls,choice=initiate(j,m,first[i],models)
        if choice is not None:
            x,t,nxt,gap=choice
            value,cost=x@beta
            go={'always':True,'never':False,'state':value>0,'margin':gap>.5,
                'tool':avg[t]>0,'fee':value>max(1,cost)/16,
                'high':value>.1,'low':value>-.1}[arm]
            if go:extend(calls,j,m,nxt,models)
        yield j,calls

def trial3():
    out=defaultdict(lambda:np.zeros((N,len(KEYS)),int))
    tables=[]
    for f,groups,te in w.splits(True):
        tr=np.sort(np.concatenate(groups))
        seen={seq[z] for z in tr}
        critic=calibrate(tr)
        tables.append(critic[2])
        first=w.scores(w.rebuild(tr),te)
        models=fit(tr)
        for arm in ['always','never','tool','margin','state','fee','high','low']:
            for j,calls in evaluate(te,first,models,critic,arm):
                out[arm][j]=score(j,calls,seen)
        print(f,file=sys.stderr,flush=True)
    assert all((v[:,0]==1).all() and (v[:,14]==0).all() for v in out.values())
    result=report(out)
    old=json.loads((HERE/'guard.json').read_text())['score_sha256']
    for arm,ref in [('always','stop_state'),('never','stop_once')]:
        assert result['score_sha256'][arm]==old[ref]
    result['calibration']=tables
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(trial3(),sort_keys=True,indent=2))
