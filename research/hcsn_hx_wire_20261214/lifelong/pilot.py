"""Three-frame, calibration-conditioned HX edit for an unknown plane rotation."""
from lifelong import (np,ROOT,exp,params,threadpool_limits,measured,snap,drift,
                      updated,calibration,flat,cost,compare,pair,pooled,maxabs,
                      TASKS,MODELS,argparse,json,digest,HERE,Path)


def plane(x,y):
    """X,Y are paired canonical and observed pilots. Return the forward plane and shift."""
    x,y = flat(x), flat(y)
    mx,my = x.mean(0),y.mean(0)
    a,b = x-mx,y-my
    _,s,vt = np.linalg.svd(b-a,full_matrices=False)
    if s[1] < 1.e-10:
        raise ValueError('Pilot does not reveal two independent responses')
    q = vt[:2].T.copy()
    u,_,v = np.linalg.svd((a@q).T@(b@q))
    orient = np.linalg.det(u@v)
    rot = (u*[1.,np.sign(orient)])@v
    delta = rot-np.eye(2)
    return q,delta,my-mx-((mx@q)@delta)@q.T


def apply(p,fit):
    q,delta,s = fit
    right = delta.T@(q.T@p['win'])
    return updated(p,(q,right,-s@(p['win']+q@right)))


def select_three(x):
    # Large-area triangle in input coordinates. Choice is independent of the drift.
    rows = flat(x[:4])
    u = rows[0]
    v = rows[np.linalg.norm(rows-u,axis=1).argmax()]
    axis = (v-u)/np.linalg.norm(v-u)
    tail = rows-u
    w = rows[np.linalg.norm(tail-(tail@axis[:,None])*axis,axis=1).argmax()]
    return np.stack((u,v,w))


def device(d,i):
    rng = np.random.default_rng(440000+i)
    a = rng.uniform(np.pi/3,5*np.pi/3)
    q = np.linalg.qr(rng.normal(size=(d,2)))[0]
    rot = np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
    s = rng.normal(size=d)
    return np.eye(d)+q@(rot-np.eye(2))@q.T, .6*np.sqrt(d)*s/np.linalg.norm(s)


def check_controls(x):
    short = np.stack((x[0],x[1],x[1]))
    try:
        plane(short,drift(short,device(x.shape[1],10)))
    except ValueError:
        return True
    raise AssertionError('Rank-one pilot should be refused')


def evaluate(data, task):
    train,_,(query,labels,_) = data
    full,_,guard = calibration(train)
    x = select_three(full)
    check_controls(x)
    d=x.shape[1]
    times,smins,err = [],[],[]
    for i in range(1,1025):
        t = device(d,i)
        y = drift(x,t)
        (q,delta,s),tm = measured(lambda:plane(x,y))
        times.append(tm)
        smins.append(np.linalg.svd((x-x.mean(0))@q,compute_uv=False)[-1])
        err.append([maxabs(np.eye(d)+q@delta@q.T-t[0]),maxabs(s-t[1])])
    if np.max(err)>1e-8:
        raise AssertionError('Three-frame pilot failed in the noiseless family')
    output = dict(trials=len(err),max_error=np.max(err,axis=0).tolist(),
                  min_excitation=float(min(smins)),median_s=np.median(times,axis=0).tolist(),
                  pilot_bytes=x.nbytes,rejected_collinear=True)
    for model in MODELS:
        p = params(task,model)
        ref = snap(p,guard)
        # Fit and accept candidates only on the paired training pilot and guard.
        table = {}
        for n,base in (('three',x),('full',flat(full))):
            for sigma in (0.,1.e-4,.01):
                if n=='full' and sigma==0.:
                    continue
                edits = []
                for i in range(1,9):
                    t = device(d,i)
                    noise = np.random.default_rng(90000+i).normal(size=base.shape)
                    obs = drift(base,t)+sigma*noise
                    def fit():
                        q = apply(p,plane(base,obs))
                        z,m = snap(q,drift(guard,t))
                        rms = np.sqrt(np.mean((z-ref[0])**2))
                        ok = rms<=.03 and (z.argmax(1)==ref[0].argmax(1)).all()
                        return q, bool(ok)
                    (q,ok),tm = measured(fit)
                    edits.append((t,q,ok,tm))
                table[f'{n}_{sigma}']=edits
        old = snap(p,query)
        ans = {}
        for key,edits in table.items():
            rows, deployed, unchanged = [], [], []
            for t,q,ok,_ in edits:
                new = drift(query,t)
                result = compare(q,new,labels,old)
                frozen = compare(p,new,labels,old)
                rows.append(result)
                deployed.append(result if ok else frozen)
                unchanged.append(frozen['hits'])
            ans[key] = dict(accepted=[int(b) for _,_,b,_ in edits],
                            time_s=np.median([r[3] for r in edits], axis=0).tolist(),
                            raw=pooled(rows),with_rejection=pooled(deployed),frozen=unchanged)
        assert ans['three_0.0']['raw']['flips']==0
        assert sum(ans['three_0.0']['accepted'])==8
        output[model] = dict(modes=ans,guard_reference_bytes=cost(ref),clean=pair(*old,old,labels)['hits'])
    return output


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args = parser.parse_args()
    with threadpool_limits(1):
        out = {t:evaluate(exp.load_data(t,args.audio),t) for t in TASKS}
        out.update(code=digest(Path(__file__)),common=digest(HERE/'lifelong.py'))
        print(json.dumps(out,allow_nan=False,indent=1))
