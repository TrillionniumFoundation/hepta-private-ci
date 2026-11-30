"""Reproducible CPU encoder comparison and paired feature-editing experiment.

Run with python benchmark.py --out results.json. The analytic boundary cell is a
perpetual diffusion limit. The distress transformation is a neural design choice.
"""
import argparse
import copy
import json
import os
import platform
import time
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import scipy
import sklearn
from scipy.linalg import cho_factor, cho_solve
from scipy.special import logsumexp
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_info, threadpool_limits


def bench_time():
    return time.perf_counter()


def call_distress(m, nu):
    z = np.maximum(m, 0.)
    em = np.exp(-z)
    q = np.exp(-nu * z)
    # C=E/V and D=1-(1-q)^2. Handle deep-inside and near-zero margins.
    # At m=0 each branch matches with first derivative zero.
    c = -np.expm1(-z) + em * np.expm1(-nu * z) / nu
    d = q * (2. - q)
    dc = (1. + 1. / nu) * em * (-np.expm1(-nu * z))
    dd = -2. * nu * q * (-np.expm1(-nu * z))
    return c, d, dc, dd


def poscode(t, h):
    positions = np.arange(t)[:, None]
    frequency = 1 / 10000 ** (2 * (np.arange(h) // 2) / h)
    phase = positions * frequency
    return np.where(np.arange(h) % 2, np.cos(phase), np.sin(phase))


def normalize(x):
    centered = x - x.mean(axis=-1, keepdims=True)
    inverse_scale = 1 / np.sqrt((centered**2).mean(axis=-1, keepdims=True) + 1e-5)
    return centered * inverse_scale, inverse_scale


def norm_grad(dy, y, inv):
    return inv * (dy - dy.mean(axis=-1, keepdims=True) - y * (dy*y).mean(axis=-1, keepdims=True))


class Encoder:
    def __init__(self, kind, t, d, h, k, seed):
        self.kind, self.t, self.d, self.h, self.k = kind, t, d, h, k
        gen = np.random.default_rng(seed)
        self.p = {}
        def matrix(name, i, j, gain=1.):
            self.p[name] = gen.normal(size=(i, j)) * gain / np.sqrt(i)
        matrix("w", d, h)
        if kind == "attention":
            self.p["b"] = np.zeros(h)
            for name in ("query", "key", "value", "output"):
                matrix(name, h, h)
            matrix("up", h, 2*h)
            matrix("down", 2*h, h)
            self.position = poscode(t,h)
        else:
            self.p["b"] = np.full(h, .75 if kind in ("boundary","snn") else 0.)
            matrix("recurrent", h, h, .30)
            self.nu = np.geomspace(.7, 3.1, h)
        matrix("head", t*h, k, .2)
        self.p["bias"] = np.zeros(k)

    def features(self, x):
        p, h = self.p, self.h
        value = x @ p["w"] + p["b"]
        if self.kind == "attention":
            initial = value + self.position
            u, inv1 = normalize(initial)
            q, k, v = [u @ p[n] for n in ("query","key","value")]
            scores = q @ k.swapaxes(1,2) / np.sqrt(h)
            a = np.exp(scores - logsumexp(scores, axis=2, keepdims=True))
            mix = a @ v
            skip = initial + mix @ p["output"]
            z, inv2 = normalize(skip)
            act = np.tanh(z @ p["up"])
            out = skip + act @ p["down"]
            return out.reshape(len(x),-1), (x,u,inv1,q,k,v,a,mix,z,inv2,act)
        responses, factors = [], []
        m, out = np.zeros((len(x),h)), np.zeros((len(x),h))
        for v in value.swapaxes(0,1):
            m = v + .5*m + out @ p["recurrent"]
            if self.kind == "boundary":
                c, d, dc, dd = call_distress(m,self.nu)
                out, factor = c - d, dc - dd
            elif self.kind == "snn":
                # Binary LIF spikes with subtractive reset on the next step.
                out, factor = (m >= 1.).astype(float), 1. / (1. + np.abs(m-1.))**2
            else:
                out = np.tanh(m)
                factor = 1.-out**2
            responses.append(out)
            factors.append(factor)
            if self.kind == "snn":
                m = m-out
        return np.stack(responses,1).reshape(len(x),-1), (x,responses,factors)

    def train_grads(self,x,dy,feat,cache):
        p = self.p
        grads = {"head":feat.T @ dy, "bias":dy.sum(0)}
        df = (dy @ p["head"].T).reshape(len(x),self.t,self.h)
        if self.kind == "attention":
            x,u,inv1,q,k,v,a,mix,z,inv2,act = cache
            def outer(left,right):
                return left.reshape(-1,left.shape[-1]).T @ right.reshape(-1,right.shape[-1])
            grads["down"] = outer(act,df)
            du = (df @ p["down"].T) * (1.-act**2)
            grads["up"] = outer(z,du)
            ds = df + norm_grad(du @ p["up"].T,z,inv2)
            grads["output"] = outer(mix,ds)
            dm = ds @ p["output"].T
            dv = a.swapaxes(1,2) @ dm
            da = dm @ v.swapaxes(1,2)
            dat = a * (da - (da*a).sum(axis=2,keepdims=True)) / np.sqrt(self.h)
            dq, dk = dat @ k, dat.swapaxes(1,2) @ q
            accum = np.zeros_like(u)
            for name, g in (("query",dq),("key",dk),("value",dv)):
                grads[name] = outer(u,g)
                accum += g @ p[name].T
            dg = ds + norm_grad(accum,u,inv1)
            grads["w"] = outer(x,dg)
            grads["b"] = dg.sum((0,1))
        else:
            x,responses,factors = cache
            carry, dws, drs = np.zeros_like(df[:,0]), [], []
            recurrent = p["recurrent"]
            for i in reversed(range(self.t)):
                feedback = carry @ recurrent.T
                if self.kind == "snn":
                    feedback -= .5 * carry
                grad = (df[:,i] + feedback) * factors[i] + .5 * carry
                if i:
                    drs.append(responses[i-1].T @ grad)
                dws.append(grad)
                carry = grad
            dg = np.stack(dws[::-1],1)
            grads["recurrent"] = np.sum(drs,axis=0)
            grads["w"] = x.reshape(-1,self.d).T @ dg.reshape(-1,self.h)
            grads["b"] = dg.sum((0,1))
        return grads

    def design(self,x):
        f,_ = self.features(x)
        return np.column_stack([f, np.ones(len(f))])

    def head(self):
        return np.vstack([self.p["head"],self.p["bias"]])

    def count(self):
        return sum(a.size for a in self.p.values())


def update(model, batches, lr, loss="ce", old=None, weight_decay=0.):
    # For editing, new and anchor samples form one full batch with equal mass.
    m = {n:np.zeros_like(p) for n,p in model.p.items()}
    v = copy.deepcopy(m)
    for s, (x,y,weights) in enumerate(batches,1):
        feat,c = model.features(x)
        scores = feat @ model.p["head"] + model.p["bias"]
        if loss == "ce":
            grad = np.exp(scores - logsumexp(scores,axis=1,keepdims=True))
            grad[np.arange(len(y)),y] -= 1
            grad /= len(y)
        else:
            grad = weights[:,None] * (scores-y)
        gs = model.train_grads(x,grad,feat,c)
        if old is not None:
            for n in gs:
                gs[n] += weight_decay*(model.p[n]-old[n])
        for n,xg in gs.items():
            m[n] = .9*m[n]+.1*xg
            v[n] = .999*v[n]+.001*xg**2
            model.p[n] -= lr * (m[n]/(1-.9**s)) / (np.sqrt(v[n]/(1-.999**s))+1e-8)
        yield s


def shuffled(x,y,epochs,seed,size=64):
    gen = np.random.default_rng(seed)
    for _ in range(epochs):
        ids = gen.permutation(len(x))
        for start in range(0,len(x),size):
            sl = ids[start:start+size]
            yield x[sl],y[sl],None


def index_split(ids,y,size,seed):
    return train_test_split(ids,test_size=size,stratify=y[ids],random_state=seed)


def digits(seed):
    obj = load_digits()
    x, y = obj.images.astype(float)/8.-1., obj.target
    ids = np.arange(len(y))
    rest,test = index_split(ids,y,400,seed+2000)
    rest,val = index_split(rest,y,200,seed+2010)
    rest,edit = index_split(rest,y,192,seed+2020)
    pre,anchor = index_split(rest,y,192,seed+2030)
    rotate = lambda v: np.rot90(v,k=1,axes=(1,2)).copy()
    return ((x[pre],y[pre]),(x[anchor],y[anchor]),(rotate(x[edit]),y[edit],x[edit]),
            (x[val],rotate(x[val]),y[val]),(x[test],rotate(x[test]),y[test]))


def events(seed):
    gen = np.random.default_rng(seed+12000)
    t, n = 12, 2900
    y = gen.integers(0,2,n)
    x = np.zeros((n,t,4))
    x += gen.normal(0,.32,x.shape)
    for i in range(n):
        a,b = sorted(gen.choice(t,2,replace=False))
        if y[i]: a,b = b,a
        for channel,tick in [(0,a),(1,b)]:
            amp = gen.uniform(1.5,2.8)
            x[i,tick,channel] += amp
            if tick+1<t: x[i,tick+1,channel] += .3*amp
            distract = gen.integers(t)
            x[i,distract,channel] += gen.uniform(.3,.9)
        x[i,:,2:] += gen.normal(0,.7,(t,2))
    # Fixed orthogonal mixing of signal and nuisance sensors without a domain tag.
    mix = np.array([[.5,.5,.5,.5],[.5,-.5,.5,-.5],[.5,.5,-.5,-.5],[.5,-.5,-.5,.5]])
    pairs = [(0,1300),(1300,1492),(1492,1684),(1684,2100),(2100,2900)]
    (p,q),(a,b),(e,f),(v,w),(j,k) = pairs
    return ((x[p:q],y[p:q]),(x[a:b],y[a:b]),(x[e:f]@mix,y[e:f],x[e:f]),
            (x[v:w],x[v:w]@mix,y[v:w]),(x[j:k],x[j:k]@mix,y[j:k]))


def speech(seed, path):
    if path is None:
        raise ValueError("supply --speech-data prepared by speech_inputs.py")
    with np.load(path) as obj:
        data = {k: obj[k] for k in obj.files}
    rng=np.random.default_rng(seed+3400)
    def grouped(source, per_class):
        y=data[source+"_y"]
        groups=[rng.permutation(np.flatnonzero(y==j)) for j in range(4)]
        limit=min(len(g) for g in groups) if per_class is None else per_class
        return np.concatenate([g[:limit] for g in groups]), np.concatenate([g[limit:] for g in groups])
    anchor,pre=grouped("train",12)
    # Split dev speakers deterministically before evaluating any network.
    speakers=np.array([i.split("-")[0] for i in data["dev_ids"]])
    spl=np.array_split(sorted(set(speakers)),2)
    def balanced(ids):
        y=data["dev_y"][ids]
        groups=[rng.permutation(ids[y==j]) for j in range(4)]
        limit=min(map(len,groups))
        return np.concatenate([g[:limit] for g in groups])
    edit=balanced(np.flatnonzero(np.isin(speakers,spl[0])))
    val=balanced(np.flatnonzero(np.isin(speakers,spl[1])))
    # Entire eval cohort of common size across seeds to compare balanced accuracy.
    test_rng=np.random.default_rng(43115)
    groups=[test_rng.permutation(np.flatnonzero(data["test_y"]==j)) for j in range(4)]
    tests=np.concatenate([g[:min(map(len,groups))] for g in groups])
    def take(src,domain,idx):
        return data[src+"_"+domain][idx].astype(float),data[src+"_y"][idx]
    return (take("train","old",pre), take("train","old",anchor), (*take("dev","new",edit),take("dev","old",edit)[0]),
            (take("dev","old",val)[0],*take("dev","new",val)),
            (take("test","old",tests)[0],*take("test","new",tests)))


def calibrate(data):
    (xt,yt),(xa,ya),(xe,ye,pairs),(vo,vn,vy),(to,tn,ty) = data
    mean,std = xt.mean(axis=(0,1)), np.maximum(xt.std(axis=(0,1)),1e-4)
    norm = lambda a: (a-mean)/std
    return ((norm(xt),yt),(norm(xa),ya),(norm(xe),ye,norm(pairs)),(norm(vo),norm(vn),vy),(norm(to),norm(tn),ty))


def accuracy(pred,y):
    return float(np.mean(pred.argmax(axis=-1)==y))


def evaluate(model, W, cohort):
    return [accuracy(model.design(x)@W,cohort[2]) for x in cohort[:2]]


def gradient_check():
    rng = np.random.default_rng(80)
    x, y = rng.normal(size=(4,5,3)), rng.normal(size=(4,3))
    checks = {}
    for kind in ["boundary","tanh","attention"]:
        model=Encoder(kind,5,3,4,3,29)
        feat,c = model.features(x)
        results = {}
        grads = model.train_grads(x,y,feat,c)
        for n in model.p:
            direct = rng.normal(size=model.p[n].shape)
            direct /= np.linalg.norm(direct)
            def val(eps):
                model.p[n] += eps*direct
                f,_ = model.features(x)
                result = ((f@model.p["head"]+model.p["bias"])*y).sum()
                model.p[n] -= eps*direct
                return result
            finite=(val(1e-6)-val(-1e-6))/2e-6
            exact=(grads[n]*direct).sum()
            results[n]=float(abs(finite-exact)/max(1.,abs(exact),abs(finite)))
        checks[kind]=results
    for v in (.7,1.,3.1):
        d=1e-6
        c,b,_,_=call_distress(d,v)
        checks[f"right_slope_{v}"]=[float(c/d),float((b-1.)/d)]
    return checks


def normal_equations(X, Y, anchorX, anchorY, W0, reg):
    # Objective .5*(mean ||new residual||² + mean ||anchor residual||² + lambda ||delta||²).
    H = X.T@X/len(X) + anchorX.T@anchorX/len(anchorX)
    H.flat[::len(H)+1] += reg
    B = X.T@(Y-X@W0)/len(X) + anchorX.T@(anchorY-anchorX@W0)/len(anchorX)
    return H,B


def accelerated(H,B,tol=1e-5,limit=16000,observer=None):
    # Backtracking accelerated gradient on the same full-batch quadratic;
    # stopping criterion uses only its own gradient, without oracle access.
    denominator = max(np.linalg.norm(B),1e-15)
    step = 1. / np.max(np.abs(H).sum(axis=1))
    point = np.zeros_like(B)
    previous = point.copy()
    coeff = 1.
    for i in range(1,limit+1):
        next_coeff = (1.+np.sqrt(1.+4.*coeff**2))/2
        extra = point + (coeff-1)/next_coeff*(point-previous)
        gradient = H@extra-B
        # Directional curvature allows an exact local check of the quadratic bound.
        squared = (gradient*gradient).sum()
        bound = squared / max((gradient*(H@gradient)).sum(),1e-300)
        step = min(step*1.05, bound*.99)
        previous,point = point, extra-step*gradient
        coeff = next_coeff
        residual = np.linalg.norm(H@point-B)/denominator
        if observer and (i in (1,5,20,50,100,250,500,1000,2000,4000,8000) or residual <= tol):
            observer(i,point)
        if residual <= tol:
            return point,i,float(residual)
    return point,i,float(residual)


def conjgrad(H,B,tol=1e-5,limit=2000):
    # Independent Jacobi-preconditioned conjugate gradient solves for each output.
    # Uses the exact gradient of the same quadratic and no matrix factorization.
    x=np.zeros_like(B)
    R=B.copy()
    Z=R/np.diag(H)[:,None]
    P=Z.copy()
    product=np.sum(R*Z,axis=0)
    den=max(np.linalg.norm(B),1e-15)
    for i in range(1,limit+1):
        HP=H@P
        alpha=product/np.maximum(np.sum(P*HP,axis=0),1e-300)
        x+=P*alpha
        R-=HP*alpha
        residual=np.linalg.norm(R)/den
        if residual<=tol:
            return x,i,float(np.linalg.norm(H@x-B)/den)
        Z=R/np.diag(H)[:,None]
        next_product=np.sum(R*Z,axis=0)
        P=Z+P*(next_product/np.maximum(product,1e-300))
        product=next_product
    return x,i,float(np.linalg.norm(H@x-B)/den)


def calibrate_weights(model, new, paired_old, cohort, seed):
    # An affine sensor transfer folds directly into w,b, before the nonlinear cell.
    # Needs paired unlabelled calibration observations and corresponding time points.
    # Shared, forced, metadata-routed and input-routed conditions have distinct access.
    rng=np.random.default_rng(seed+9812)
    def fit_map(source,target):
        X=source.reshape(-1,source.shape[-1])
        Y=target.reshape(-1,target.shape[-1])
        mx,my=X.mean(0),Y.mean(0)
        Z=X-mx
        A=Z.T@Z/len(Z)
        A.flat[::len(A)+1]+=1e-7
        transform=cho_solve(cho_factor(A,check_finite=False),Z.T@(Y-my)/len(Z),check_finite=False)
        offset=my-mx@transform
        return transform,offset
    def folded(source,target):
        transform,offset=fit_map(source,target)
        out=copy.deepcopy(model)
        out.p["w"]=transform@model.p["w"]
        out.p["b"]=model.p["b"]+offset@model.p["w"]
        return out,transform,offset
    tick=bench_time()
    adapted,T,b=folded(new,paired_old)
    fit_time=bench_time()-tick
    xold,xnew,y=cohort
    def logits(net,x):
        return net.design(x)@net.head()
    old_logits=[logits(model,x) for x in (xold,xnew)]
    new_logits=[logits(adapted,x) for x in (xold,xnew)]
    error=lambda pred,truth:float(np.linalg.norm(pred-truth)/max(np.linalg.norm(truth),1e-12))
    def domain_features(x):
        # Domain classifier only sees aggregate observations from the sequence.
        scatter=np.einsum("ntd,nte->nde",x,x)/x.shape[1]
        ix=np.triu_indices(x.shape[2])
        return np.column_stack([np.ones(len(x)),x.mean(1),scatter[:,ix[0],ix[1]]])
    A=domain_features(np.concatenate([paired_old,new]))
    domain_tags=np.r_[np.zeros(len(paired_old)),np.ones(len(new))]
    gram=A.T@A/len(A)
    gram.flat[::len(gram)+1]+=.01
    gate=cho_solve(cho_factor(gram,check_finite=False),A.T@domain_tags/len(A),check_finite=False)
    routes=[domain_features(x)@gate>=.5 for x in (xold,xnew)]
    gated=[np.where(r[:,None],n,o) for r,n,o in zip(routes,new_logits,old_logits)]
    labels=np.concatenate([paired_old,paired_old])
    combined,_,_=folded(np.concatenate([new,paired_old]),labels)
    placebo,_,_=folded(new,paired_old[rng.permutation(len(new))])
    return dict(fold_seconds=fit_time,calibration_relative_error=error(new@T+b,paired_old),
                held_transfer_error=error(xnew@T+b,xold),held_logit_error=error(new_logits[1],old_logits[0]),
                unconditional=[accuracy(p,y) for p in new_logits],
                shared=evaluate(combined,combined.head(),cohort),
                tagged=[accuracy(old_logits[0],y),accuracy(new_logits[1],y)],
                blind_gate=[accuracy(p,y) for p in gated],
                domain_recognition=[float((~routes[0]).mean()),float(routes[1].mean())],
                shuffled=evaluate(placebo,placebo.head(),cohort))


def do_experiment(name,seed,epochs,speech_data):
    samples = {"digits":digits, "events":events,"speech":lambda i:speech(i,speech_data)}
    data = calibrate(samples[name](seed))
    (xp,yp),(xa,ya),(xe,ye,pairs),validation,test = data
    t,d,k = xp.shape[1],xp.shape[2],int(yp.max()+1)
    run = {"task":name,"seed":seed,"shapes":[list(x.shape) for x in (xp,xa,xe,validation[0],test[0])],"models":{}}
    reference_count = Encoder("boundary",t,d,20,k,seed).count()
    for kind in ("boundary","tanh","snn","attention"):
        h = 20
        if kind=="attention":
            h=min(range(4,31),key=lambda w: abs(Encoder(kind,t,d,w,k,seed).count()-reference_count))
        model = Encoder(kind,t,d,h,k,seed)
        begin = bench_time()
        base=model.design(xp)
        # Genuine no-BP induction from scratch. This is a random fixed encoder.
        targets=4.*(np.eye(k)[yp]-1./k)
        gram=base.T@base/len(base)
        gram.flat[::len(gram)+1]+=.01
        rand_w=cho_solve(cho_factor(gram,check_finite=False),base.T@targets/len(base),check_finite=False)
        random_sec=bench_time()-begin
        random_test=evaluate(model,rand_w,test)
        begin = bench_time()
        for _ in update(model,shuffled(xp,yp,epochs,seed+300),.003): pass
        train_seconds=bench_time()-begin
        W0=model.head()
        summary={"width":h,"parameters":model.count(),"pretrain_s":train_seconds,
                 "random_features":{"fit_s":random_sec,"test":random_test},
                 "pre_val":evaluate(model,W0,validation),"pre_test":evaluate(model,W0,test)}
        run["models"][kind]=summary
        if kind!="boundary": continue
        summary["input_weight_calibration"]=calibrate_weights(model,xe,pairs,test,seed)
        target=4.*(np.eye(k)[ye]-1./k)
        reg=.01
        # New sample and anchor feature passes required for each actual solve are timed.
        def prepare(active,stale=False):
            X=active.design(xe)
            old_anchor=model.design(xa)
            actual_anchor = old_anchor if stale or active is model else active.design(xa)
            return normal_equations(X,target,actual_anchor,old_anchor@W0,W0,reg)
        def solve(active,stale=False):
            tick=bench_time()
            H,B=prepare(active,stale)
            prep=bench_time()-tick
            delta=cho_solve(cho_factor(H,check_finite=False),B,check_finite=False)
            return W0+delta, dict(seconds=bench_time()-tick,features_gram_s=prep,relative_gradient=float(np.linalg.norm(H@delta-B)/np.linalg.norm(B)))
        W,info=solve(model)
        info.update(test=evaluate(model,W,test),val=evaluate(model,W,validation))
        summary["ridge"]=info
        tick=bench_time()
        H,B=prepare(model)
        prep=bench_time()-tick
        delta,steps,res=accelerated(H,B)
        gd=dict(seconds=bench_time()-tick,features_gram_s=prep,steps=steps,relative_gradient=res,
                head_relative_diff=float(np.linalg.norm(W0+delta-W)/np.linalg.norm(W)))
        gd.update(test=evaluate(model,W0+delta,test),val=evaluate(model,W0+delta,validation))
        summary["accelerated_head_bp"]=gd
        tick=bench_time()
        H,B=prepare(model)
        delta,steps,res=conjgrad(H,B)
        summary["cg"]=dict(seconds=bench_time()-tick,steps=steps,relative_gradient=res,
                           test=evaluate(model,W0+delta,test))
        # Offline time-to-matching-validation-quality at specified checkpoints.
        # The target is ridge validation accuracy within one absolute point on both domains.
        checkpoint=[]
        valid_features=[model.design(x) for x in validation[:2]]
        watch=bench_time()
        H,B=prepare(model)
        clock=bench_time()
        init_seconds=clock-watch
        def observe(step,delta):
            nonlocal clock
            score_start=bench_time()
            elapsed=score_start-clock+init_seconds
            score=[accuracy(F@(W0+delta),validation[2]) for F in valid_features]
            checkpoint.append(dict(step=step,seconds=elapsed,val=score))
            clock+=bench_time()-score_start
        accelerated(H,B,observer=observe)
        summary["head_bp_validation_curve"]=checkpoint
        summary["ridge_quality_val"]=info["val"]
        # Independent timing repeats in alternating order. Initial fit already warmed BLAS.
        times={"ridge":[],"accelerated":[],"cg":[]}
        for order in (("ridge","accelerated","cg"),("cg","ridge","accelerated"),("accelerated","cg","ridge")):
            for method in order:
                tick=bench_time()
                H,B=prepare(model)
                if method=="ridge": cho_solve(cho_factor(H,check_finite=False),B,check_finite=False)
                elif method=="cg": conjgrad(H,B)
                else: accelerated(H,B)
                times[method].append(bench_time()-tick)
        summary["edit_time_repeats_s"]=times
        Xjoint=np.concatenate([xe,xa])
        Yjoint=np.concatenate([target,model.design(xa)@W0])
        weights=np.r_[np.full(len(xe),1/len(xe)),np.full(len(xa),1/len(xa))]
        def batches():
            while True: yield Xjoint,Yjoint,weights
        adapted=copy.deepcopy(model)
        ticks=0.
        curves=[]
        start=bench_time()
        for step in update(adapted,batches(),.002,loss="mse",old=model.p,weight_decay=reg):
            if step in (1,5,20,50,100):
                ticks+=bench_time()-start
                curves.append(dict(step=step,training_s=ticks,val=evaluate(adapted,adapted.head(),validation)))
                if step==100: break
                start=bench_time()
        summary["end_to_end_bp"]={"train_s":ticks,"val_curve":curves,"test":evaluate(adapted,adapted.head(),test)}
        # Feature drift induced by real end-to-end adaptation. Give both edits the
        # same original head and teacher predictions. Only anchor coordinates differ.
        before,after=model.design(xa),adapted.design(xa)
        drift={"relative_feature_drift":float(np.linalg.norm(after-before)/np.linalg.norm(before))}
        for tag,stale in (("stale",True),("refreshed",False)):
            fitted,measured=solve(adapted,stale)
            measured.update(test=evaluate(adapted,fitted,test),val=evaluate(adapted,fitted,validation))
            drift[tag]=measured
        summary["post_adaptation_drift"]=drift
    return run


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--seeds",type=int,default=5)
    parser.add_argument("--epochs",type=int,default=24)
    parser.add_argument("--tasks",nargs="+",default=["digits","events"],choices=["digits","events","speech"])
    parser.add_argument("--speech-data",type=Path)
    args=parser.parse_args()
    checks=gradient_check()
    assert max(max(v.values()) for v in checks.values() if isinstance(v,dict)) < 2e-7
    report={"numpy":np.__version__,"scipy":scipy.__version__,"sklearn":sklearn.__version__,
            "python":platform.python_version(),"threadpool":threadpool_info(),
            "epochs":args.epochs,"gradient_check":checks,"runs":[]}
    for name in args.tasks:
        for seed in range(1,args.seeds+1):
            run=do_experiment(name,seed,args.epochs,args.speech_data)
            report["runs"].append(run)
            pending = args.out.with_name(args.out.name+".tmp")
            pending.write_text(json.dumps(report,indent=2)+"\n")
            pending.replace(args.out)
            print(name,seed,{k:v["pre_test"] for k,v in run["models"].items()},flush=True)


if __name__=="__main__":
    with threadpool_limits(1): main()
