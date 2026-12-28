"""Post hoc same-width extension: exact products on the 17-level input grid."""
from transfer import (np,GRAY,y,SEEDS,COLUMNS,HERE,sha,folds,design,train,tune,
                      refit,csv,time,json,random,sys,Path,compare,rows_as_text)
from hybrid import L
from compare_heads import solve
from scipy.linalg import solve_triangular

MODE = ['linear','cold64','cold128','random','pair_random','pair','pair_raw4','pair_bal4']


def select(x,t):
    base = x[:,:61]
    g = x.T@x+L*np.eye(62)
    error = t-x@solve(g,x.T@t)
    proposals = []
    for i in range(61):
        mask = base[:,i]>=.5
        if not mask.any():
            continue
        ids = np.delete(np.arange(61),i)
        # Equivalent to forming the full product matrix with zeros outside mask.
        u = np.ascontiguousarray(base[mask][:,ids])
        cross = x[mask].T@u
        D = u.T@u+L*np.eye(60)-cross.T@solve(g,cross)
        R = u.T@error[mask]
        ch = np.linalg.cholesky(D)
        Q = solve_triangular(ch,R,lower=True,check_finite=False)
        left,s,_ = np.linalg.svd(Q,full_matrices=False)
        v = solve_triangular(ch.T,left,lower=False,check_finite=False)
        for j in np.flatnonzero(s*s>1e-9):
            w = np.insert(v[:,j],i,0.)
            proposals.append((s[j]**2,i,2*w/np.linalg.norm(w)))
    keep = sorted(proposals,key=lambda p:-p[0])[:24]
    assert len(keep)==24
    return [(i,v) for _,i,v in keep]


def product(data,axes):
    return np.stack([(data[:,i]>=.5)*(data@v) for i,v in axes],axis=1)


def pair(data,target,axes):
    x = np.column_stack((data,np.ones(len(data))))
    z = np.column_stack((x,product(data,axes)))
    read = solve(z.T@z+L*np.eye(86),z.T@target)
    A = np.zeros((62,48))
    B = np.zeros((110,10))
    B[:62] = read[:62]
    for j,(i,v) in enumerate(axes):
        assert v[i]==0
        scale = 32*max(v.clip(min=0).sum(),-v.clip(max=0).sum())
        A[:61,2*j]=v
        A[i,2*j:2*j+2]=scale
        A[61,2*j:2*j+2]=-15*scale/32
        B[62+2*j]=read[62+j]
        B[63+2*j]=-read[62+j]
    return A,B,read


def bal(a,b):
    norms = np.linalg.norm(a,axis=0)
    scale = np.sqrt(np.linalg.norm(b[62:],axis=1)/norms)
    scale[scale==0]=1.
    a*=scale
    b[62:]/=scale[:,None]


def fit(method,data,target,seed):
    if method in ['linear','random','cold64','cold128']:
        a,b = train(method,data,target,seed,None)
        return a,b,None
    t = np.eye(10)[target]
    x = np.column_stack((data,np.ones(len(data))))
    if method=='pair_random':
        rng = np.random.default_rng(seed)
        axes = []
        for i in rng.choice(61,24,replace=False):
            v = rng.normal(size=61)
            v[i]=0.
            axes.append((i,2*v/np.linalg.norm(v)))
    else:
        axes = select(x,t)
    a,b,read = pair(data,t,axes)
    if method=='pair_bal4':
        bal(a,b)
    if method in ('pair_raw4','pair_bal4'):
        a,b = tune(x,t,a,b,4,True,seed)
        return a,b,None
    return a,b,(axes,read)


def trial():
    rng = random.Random(29434)
    for seed in SEEDS:
        for f,tr,te,purged in folds():
            modes = list(MODE)
            rng.shuffle(modes)
            for m in modes:
                start = time.process_time_ns()
                a,b,pair_ref = fit(m,GRAY[tr],y[tr],seed)
                trained = time.process_time_ns()
                x = np.column_stack((GRAY[te],np.ones(len(te))))
                z = design(x,a)@b
                pred = z.argmax(1).astype('u1')
                end = time.process_time_ns()
                assert np.isfinite(z).all() and a.shape==(62,48) and b.shape==(110,10)
                if pair_ref:
                    axes,read = pair_ref
                    # Additional checks use no labels and take place outside timed sections.
                    xx = np.column_stack((GRAY,np.ones(len(GRAY))))
                    expected = np.column_stack((xx,product(GRAY,axes)))@read
                    assert np.max(np.abs(design(xx,a)@b-expected))<1e-10
                    bal(a,b)
                    assert np.max(np.abs(design(xx,a)@b-expected))<1e-10
                wrong = np.bincount(y[te][pred!=y[te]],minlength=10)
                yield [seed,f,m,len(tr),len(te),purged,trained-start,end-trained,
                       sha(pred.tobytes()),*wrong.tolist()]
        print('finished',seed,flush=True)


def gray_report(rows):
    from transfer import report
    assert sha((HERE/'gray_design.md').read_bytes())=='f579d6b2e01ec4a19fb19414d596788b8c9b1ea6cd4b17e9d2ae28b3a0e27393'
    with (HERE/'runs.csv').open() as fd:
        shared = {(r['seed'],r['fold'],r['mode'][5:]):r['digest'] for r in
                  csv.DictReader(fd) if r['mode'].startswith('gray_')}
    for r in rows:
        if r['mode'] in ('linear','cold64','cold128'):
            assert r['digest']==shared[r['seed'],r['fold'],r['mode']]
    return report(rows,MODE,auxiliary=True)


if __name__=='__main__':
    if '--verify' in sys.argv or '--replay' in sys.argv:
        with (HERE/'gray.csv').open() as fd:
            cases=list(csv.DictReader(fd))
        assert gray_report(cases)==(HERE/'gray.json').read_text()
        if '--replay' in sys.argv:
            compare(cases,trial())
        print('OK',len(cases),'gray fits')
    else:
        out = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
        out.mkdir(exist_ok=True,parents=True)
        batch = list(trial())
        with (out/'gray.csv').open('w') as fd:
            w=csv.writer(fd,lineterminator='\n')
            w.writerow(COLUMNS)
            w.writerows(batch)
        (out/'gray.json').write_text(gray_report(rows_as_text(batch)))
