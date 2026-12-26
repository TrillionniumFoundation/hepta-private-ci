"""Single pass over pre-existing owner and source folds."""
from model import *
from train import X,L

def score(j,calls,seen):
    y=seq[j]
    s=tuple(TOOLS.index(a) for a,_ in calls)
    have=s==y
    missing=sum(b is None for _,b in calls)
    full=have and not missing and gold[j]==calls
    return np.array([1,bool(y),len(y)>1,y not in seen,full,full and bool(y),full and len(y)>1,
       have,have and bool(y),have and len(y)>1,have and y not in seen,
       y[:1]==s[:1],bool(calls) and not y,len(s),missing,len(s)==LIMIT],dtype=int)
KEYS='n active multi unseen full full_active full_multi names names_active names_multi names_unseen first false_attempt calls unknown_arg limit'.split()
def summary(x):
    return dict(zip(KEYS,map(int,x.sum(0))))

def macro(rows,test):
    a=X[rows]
    fit=np.linalg.solve(a.T@a+2*np.eye(a.shape[1]),a.T@L[rows])
    z=np.zeros((N,L.shape[1]))
    z[test]=X[test]@fit
    take=np.zeros(N,bool)
    take[test]=1
    p=r.generate(z,mask=take)
    return {j:p[j] for j in test}

def report(outcomes):
    a=outcomes
    owners=np.unique(w.owner)
    rng=np.random.default_rng(241213)
    draws=rng.integers(0,len(owners),size=(5000,len(owners)))
    def compare(x,y):
        c=np.array([(sum(x[w.owner==u]),sum(y[w.owner==u]),sum(w.owner==u)) for u in owners])
        f,g,n=c[draws].sum(1).T
        return [int(x.sum()-y.sum()),*[round(float(v),6) for v in np.quantile(100*(f-g)/n,[.025,.975])]]
    def diff(x,y):
        return {k:compare(x[:,i],y[:,i]) for i,k in enumerate(KEYS) if k in ('full','names','first','false_attempt')}
    return {'total':{k:summary(v) for k,v in a.items()},
            'by_source':{k:[summary(v[w.source==s]) for s in range(4)] for k,v in a.items()},
            'delta_to':{k:diff(a['state'],v) for k,v in a.items() if k!='state'},
            'score_sha256':{k:hashlib.sha256(v.astype('<i4').tobytes()).hexdigest() for k,v in a.items()}}

def run():
    a=defaultdict(lambda:np.zeros((N,len(KEYS)),int))
    tracking=np.zeros(N)
    for f,groups,test in w.splits(True):
        train=np.sort(np.concatenate(groups))
        tracking[test]+=1
        assert set(train)<=set(r.F[f][2]) and np.array_equal(test,r.F[f][3])
        def save(name,pred,seen):
            assert set(pred)==set(test)
            for j,calls in pred.items():a[name][j]=score(j,calls,seen)
        seen={seq[z] for z in train}
        save('macro',macro(train,test),seen)
        for arm,rows in [('pool',train)]+[('source'+str(i),train[w.source[train]==s]) for i,s in enumerate(sorted(set(w.source[train])))]:
            seen={seq[z] for z in rows}
            first=np.zeros(N,int)
            first[test]=w.scores(w.rebuild(rows),test).argmax(1)
            model=fit(rows)
            for kind in (['once','markov','local','state'] if arm=='pool' else ['state']):
                pred=predict(test,first,model,kind)
                save(kind if arm=='pool' else arm,pred,seen)
        print(f,flush=True,file=sys.stderr)
    assert (tracking==1).all() and all((v[:,0]==1).all() for v in a.values())
    return report(a)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),sort_keys=True,indent=2))
