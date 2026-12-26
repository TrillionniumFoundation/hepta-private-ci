"""Compact support routing without user IDs, using HX affine edits."""
from lifelong import (np,ROOT,exp,params,threadpool_limits,measured,snap,
                      updated,cost,compare,pair,pooled,maxabs,source_stats,speaker_fit,
                      raw_train,speakers,MODELS,argparse,json,digest,HERE,Path)
from scipy.spatial.distance import cdist

def descriptor(x,kind):
    if kind=='mean':
        return x.mean(1)
    if kind=='temporal':
        return x.reshape(len(x),-1)
    if kind=='var':
        return np.column_stack((x.mean(1),x.std(1)))
    raise ValueError(kind)


def ball(negative,x,y,kind,centroid,alpha):
    u = descriptor(negative,kind)
    pos = descriptor(x,kind)
    if centroid:
        pos = np.stack([pos[y==i].mean(0) for i in range(10)])
    r2 = np.min(cdist(pos,u,'sqeuclidean'),axis=1)*alpha**2
    return pos,r2


def radial(x,rule,kind):
    pos,r2=rule
    v = cdist(descriptor(x,kind),pos,'sqeuclidean')
    # Zero-radius centers are disabled. A compact C1 radial slope and smooth union.
    d = v/np.where(r2>1e-12,r2,1.)
    a = np.clip((1-d)/.2,0,1)*(r2>1e-12)
    return 1.-np.prod(1.-a*a*(3.-2*a),axis=1)


def pilot(x,k,rng):
    n = len(x)
    assert n%k==0
    idx = rng.permutation(n)
    chunks = x[idx].reshape(n//k,k,*x.shape[1:]).mean(1)
    return chunks[np.argsort(idx)//k]


def tune(audio):
    x,y,s = raw_train(audio)
    ids = np.unique(s)
    grid = {}
    for i,((a,b),(q,_),_) in enumerate(speakers((x,y,s),'cal',audio)):
        for j in range(4):
            if i==j:
                continue
            old = x[(s!=ids[i])&(s!=ids[j])]
            mu,sd = old.mean((0,1)),old.std((0,1))+1e-6
            z,c,target,source=[(v-mu)/sd for v in (old,a,q,x[s==ids[j]])]
            for k in (1,10):
                rng=np.random.default_rng(171111+i*100+j)
                fresh = pilot(target,k,rng)
                other = pilot(source,k,rng)
                for kind in ('mean','var','temporal'):
                    for use in (0,1):
                        for alpha in (.4,.55,.7,.85,1.):
                            rule=ball(z,c,b,kind,use,alpha)
                            stats=grid.setdefault(f'{k}.{kind}.{use}.{alpha}',[0.,0,0,0])
                            stats[0] += radial(fresh,rule,kind).sum()
                            stats[1] += len(fresh)
                            stats[2] += int((radial(other,rule,kind)>0).sum())
                            stats[3] += len(other)
    return {key:[float(v[0]/v[1]),v[2]/v[3]] for key,v in grid.items()}


def pooled_ball(neg,pos,kind,k,alpha):
    u = descriptor(neg,kind)
    v = descriptor(pos,kind)
    center = v.mean(0)
    # RMS spread of a k-utterance mean, including uncertainty of the support mean.
    scale = (v.var(axis=0,ddof=1).sum()*(1/k+1/len(v)))
    prior = np.sum((u-center)**2,axis=1).min()
    radius = min(.999*float(prior), alpha*alpha*scale)
    return center,radius


def packet(x,rule,kind,k,rng):
    c,r = rule
    v = pilot(descriptor(x,kind),k,rng)
    a = np.clip((1-np.sum((v-c)**2,axis=1)/max(r,1.e-12))/.25,0.,1.)*(r>1.e-12)
    return a*a*(3-2*a)


def pilot_tune(audio):
    x,y,s = raw_train(audio)
    ids = np.unique(s)
    grid = {}
    for i,((a,b),(q,_),_) in enumerate(speakers((x,y,s),'cal',audio)):
        for j in range(4):
            if i==j:
                continue
            old = x[(s!=ids[i])&(s!=ids[j])]
            mu,sd = old.mean((0,1)),old.std((0,1))+1e-6
            z,c,target,source=[(v-mu)/sd for v in (old,a,q,x[s==ids[j]])]
            k=10
            for kind in ('mean','var','temporal'):
                for alpha in (.7,1.,1.3,1.6,2.,3.):
                    rng=np.random.default_rng(171111+i*100+j)
                    rule=pooled_ball(z,c,kind,k,alpha)
                    stats=grid.setdefault(f'{k}.{kind}.{alpha}',[0.,0,0,0])
                    stats[0] += packet(target,rule,kind,k,rng).sum()
                    stats[1] += len(target)
                    stats[2] += int((packet(source,rule,kind,k,rng)>0).sum())
                    stats[3] += len(source)
    return {key:[float(v[0]/v[1]),v[2]/v[3]] for key,v in grid.items()}


def gates(rows,xs,s,queries,old,old_speaker,mode):
    # Segment labels are used only to construct the homogeneous packet protocol.
    # The gate observes the features of one query or an unlabeled packet, never an ID.
    k = 1 if mode=='single' else 10
    alpha = .7 if mode!='packet' else 1.
    kind = 'var' if k==1 else 'mean'
    archive = xs
    rules,init = [],[]
    for (x,y),_,_ in rows:
        def fit():
            if k==1:
                return ball(archive,x,y,kind,True,alpha)
            return pooled_ball(archive,x,kind,k,alpha)
        rule,tm = measured(fit)
        # Every SINGLE anchor is excluded. A packet has a different descriptor.
        if k==1:
            assert not np.any(radial(archive,rule,kind)>0)
        else:
            assert not np.any(packet(archive,rule,kind,1,np.random.default_rng(7))>0)
        archive = np.concatenate((archive,x))
        rules.append(rule)
        init.append(tm)

    def segments(z,labels):
        scores = np.zeros((len(z),len(rules)))
        for i,r in enumerate(rules):
            if k==1:
                scores[:,i]=radial(z,r,kind)
            else:
                rng=np.random.default_rng(837123)
                for t in np.unique(labels):
                    group = labels==t
                    scores[group,i]=packet(z[group],r,kind,k,rng)
        return scores
    target = np.repeat(np.arange(4),90)
    (ao,an),elapsed = measured(lambda:(segments(old,old_speaker),segments(queries,target)))
    size = sum(r[0].nbytes+np.asarray(r[1]).nbytes for r in rules)
    return ao,an,dict(prepare_s=init,gate_s=elapsed,bytes=size)


def infer(p,qs,x,a):
    from native_cpu import layer
    import flow
    z,m = snap(p,x)
    weights = np.zeros((len(x),len(qs)+1))
    weights[:,0] = 1.
    for j in range(len(qs)):
        weights *= 1-a[:,j:j+1]
        weights[:,j+1]=a[:,j]
    on = weights[:,0]<1.
    if not np.any(on):
        return z,m,weights
    xx = x[on]
    parts = [np.vstack((q['win'],q['w'],q['b'])) for q in [p,*qs]]
    theta = np.einsum('bi,ijk->bjk',weights[on],np.stack(parts))
    pre = xx@theta[:,:16]+theta[:,None,-1]
    u = np.full((len(xx),16),flow.D)
    h = np.zeros_like(u)
    msg = m[on].copy()
    for j in range(xx.shape[1]):
        v = np.tanh(pre[:,j]+np.einsum('bi,bij->bj',msg[:,j],theta[:,16:-1]))
        c,r,_,_ = layer.indexed(u)
        panic = .65*(r-flow.P0)
        u = u+flow.DT*(-(u-flow.D)-.8*(c-flow.C0)-panic+h+flow.DRIVE*v)
        h = h+flow.DT*flow.RATE*(panic-h)
        msg[:,j+1] = (1-flow.RHO)*msg[:,j]+flow.RHO*(u-flow.D)/flow.SCALE
    m[on] = msg
    f = np.column_stack((msg[:,1:].mean(1),msg[:,-1]))
    z[on] = f@p['out']+p['bias']
    return z,m,weights


def evaluate(audio):
    results = dict(radial_train=tune(audio),packet_train=pilot_tune(audio))
    (xs,ys,s),dev,(old,yo,so)=exp.load_data('audio',audio)
    rows = list(speakers(dev,'dev',audio))
    xq = np.concatenate([q for _,(q,_),_ in rows])
    yq = np.concatenate([y for _,(_,y),_ in rows])
    target = np.repeat(np.arange(1,5),90)
    models = {}
    for model in MODELS:
        p=params('audio',model)
        stats=source_stats(p,xs,ys)
        qs=[updated(p,speaker_fit(p,stats,x,y,.03,4,True)) for (x,y),_,_ in rows]
        models[model] = p,qs
    for mode in ('single','packet','packet_strict'):
        ao,an,info=gates(rows,xs,s,xq,old,so,mode)
        for model in MODELS:
            p,qs=models[model]
            z,m,w=infer(p,qs,xq,an)
            zo,mo,wo=infer(p,qs,old,ao)
            info[model]=dict(new=pair(z,m,snap(p,xq),yq),old=pair(zo,mo,snap(p,old),yo),
                 old_touched=int((wo[:,0]<1.).sum()),old_mass=float((1.-wo[:,0]).mean()),
                 correct_route=int((w.argmax(1)==target).sum()),
                 correct_mass=float(w[np.arange(len(w)),target].mean()))
            # Fully specified one-hot weights reproduce the independent route.
            unit=np.eye(4)[target-1]
            zx,mx,_=infer(p,qs,xq,unit)
            for i,q in enumerate(qs):
                mask = target==i+1
                z0,m0=snap(q,xq[mask])
                assert maxabs(zx[mask]-z0)<1e-8 and maxabs(mx[mask]-m0)<1e-9
        results[mode]=info
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=evaluate(args.audio)
        r.update(code=digest(Path(__file__)),common=digest(HERE/'lifelong.py'))
        print(json.dumps(r,allow_nan=False,indent=1))
