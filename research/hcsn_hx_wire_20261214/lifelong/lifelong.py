"""Single-threaded HX continual editing. Use the parent experiment's data and weights."""
import os
import sys
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter, thread_time
import platform
import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import experiment as exp
import flow
from native_cpu import layer

ENGINE = layer.CachedNumpy(layer.indexed)
TASKS = ('digits', 'audio')
MODELS = ('active', 'adam13')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def params(task, model):
    if model == 'active':
        return {k: np.asarray(v) for k, v in
                json.loads((ROOT/'active_edit.json').read_text())[task]['weights'].items()}
    file = ROOT/'checkpoints'/f'{task}_13_hx.npz'
    assert digest(file) in (file.parent/'SHA256SUMS').read_text()
    with np.load(file, allow_pickle=False) as d:
        return dict(d)


def forward(p, x):
    return layer.forward(ENGINE, p, np.ascontiguousarray(x))[:2]


def flat(x):
    return x.reshape(-1, x.shape[-1])


def augment(x):
    return np.column_stack((flat(x), np.ones(len(flat(x)))))


def means(x, y):
    return np.stack([x[y == i].mean(axis=0) for i in range(10)])


def solve(x, y, lam, rank):
    # Centering unpenalizes the intercept. Rank applies to the slope alone.
    x, y = flat(x), flat(y)
    mx, my = x.mean(0), y.mean(0)
    a, b = x-mx, y-my
    low = np.linalg.cholesky(a.T@a/len(a)+lam*np.eye(a.shape[-1]))
    q = np.linalg.solve(low, a.T@b/len(a))
    u, s, vt = np.linalg.svd(q, full_matrices=False)
    left = np.linalg.solve(low.T, u[:, :rank]*s[:rank])
    right = vt[:rank].copy()
    return (left, right, my-(mx@left)@right)


def updated(p, factors):
    left, right, shift = factors
    d = len(p['win'])
    dr = left@right
    ans = dict(p, win=p['win']+dr[:d], b=p['b']+shift)
    if len(dr) > d:
        ans['w'] = p['w']+dr[d:]
    return ans


def speaker_fit(p, source, x, y, lam, rank, recurrent):
    # source = per-class, per-frame input means and lagged source-wire means
    mu, lag = source
    mx = means(x, y)
    a = np.concatenate((mx, lag), axis=-1) if recurrent else mx
    return solve(a, (mu-mx)@p['win'], lam, rank)


def source_stats(p, x, y):
    return means(x,y), means(forward(p,x)[1][1][:,:-1],y)


def speakers(data, at, audio):
    x,y,s = data
    with np.load(Path(audio)/f'new_{at}.npz', allow_pickle=False) as d:
        take = np.array([int(Path(name).stem.split('_')[-1]) for name in d['record']])
    for who in np.unique(s):
        b = (s == who) & (take < 3)
        q = (s == who) & (take >= 3)
        assert b.sum() == 30 and q.sum() == 90 and np.all(np.bincount(y[b])==3)
        yield (x[b],y[b]), (x[q],y[q]), (x[s!=who], y[s!=who])


def bp(p, x, y, steps=16, lr=.005):
    ans = {k:v.copy() for k,v in p.items()}
    mom,vel = [{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    for step in range(1, steps+1):
        z, tape = forward(ans,x)
        dy = softmax(z, axis=1)
        dy[np.arange(len(y)), y] -= 1
        grad = layer.backward(ENGINE, ans, tape, dy/len(y))
        exp.adam(ans,grad,mom,vel,step,lr=lr)
    return ans


def readout(p, x, y, lam=.1):
    f = forward(p,x)[1][3]
    sd = f.std(axis=0) + 1e-10
    mu = f.mean(axis=0)
    a = (f-mu)/sd
    yt = np.eye(10)[y]
    out = np.linalg.solve(a.T@a/len(a)+lam*np.eye(a.shape[1]),a.T@yt/len(a))/sd[:, None]
    return dict(p, out=out, bias=yt.mean(0)-mu@out)


def metric(p, x, y):
    z = forward(p,x)[0]
    return [int((z.argmax(1)==y).sum()), exp.ce(z,y)]



def raw_train(audio):
    path = Path(audio)/'new_cal.npz'
    assert digest(path)==exp.PANELS['cal']
    with np.load(path,allow_pickle=False) as d:
        return d['x'].astype(float), d['y'], d['speaker']


def train_episodes(audio, model):
    import active_edit
    for (xt, y), (xv,yq), (base,yo) in speakers(raw_train(audio),'cal',audio):
        mu, sd = base.mean((0,1)), base.std((0,1))+1e-6
        x,xq,xo = [(z-mu)/sd for z in (xt,xv,base)]
        tag = 'direct' if model=='active' else 'adam'
        # The two validation predictions here are discarded, on source data only.
        _,p,_ = active_edit.timed(ENGINE, 'audio',tag, [(xo,yo,None)]*3, 13)
        stats = source_stats(p,xo,yo)
        yield p,stats,x,y,xq,yq


def tune(audio):
    results = {}
    for model in MODELS:
        r = list(train_episodes(audio, model))
        res = {}
        def show(name, fn):
            vals = np.array([metric(fn(p,s,x,y),xq,yq) for p,s,x,y,xq,yq in r])
            res[name] = dict(hits=vals[:,0].astype(int).tolist(),sum=int(vals[:,0].sum()),ce=float(vals[:,1].mean()))
        show('base', lambda p,s,x,y:p)
        for recurrent in (False,True):
            for lam in (.03,.3,1.,3.):
                for rank in (0,2,4,16):
                    show(f'hid.{recurrent}.{lam}.{rank}',lambda p,s,x,y:updated(p,speaker_fit(p,s,x,y,lam,rank,recurrent)))
        for lam in (.001,.01,.1,1.):
            show(f'out.{lam}', lambda p,s,x,y:readout(p,x,y,lam))
        for lr in (.0001,.001,.005,.02):
            for st in (4,16):
                show(f'BP.{lr}.{st}',lambda p,s,x,y:bp(p,x,y,st,lr))
        results[model] = res
    return results


def desc(x):
    return x.reshape(len(x), -1)


def projection(prior, fresh):
    # Fisher direction with separate within-group means. No label or speaker at inference.
    a, b = desc(prior), desc(fresh)
    u,v = a-a.mean(0), b-b.mean(0)
    cov = u.T@u/len(a) + v.T@v/len(b)
    direction = np.linalg.solve(cov + .1*np.eye(len(cov)), b.mean(0)-a.mean(0))
    direction /= max(np.linalg.norm(direction), 1e-12)
    lo = float((a@direction).max()) + 1e-10
    hi = max(lo+.1, float(np.median(b@direction)))
    return direction, lo, hi


def gate(rule, x):
    a,lo,hi = rule
    u = np.clip((desc(x)@a-lo)/(hi-lo),0.,1.)
    return u*u*(3-2*u)


def context_weights(rules, x):
    w = np.ones((len(x),1))
    for rule in rules:
        a = gate(rule, x)[:,None]
        w = np.column_stack((w*(1-a), a))
    return w


def routed(p, deltas, rules, x):
    w = context_weights(rules,x)
    d = len(p['win'])
    base = np.vstack((p['win'],p['w'],p['b']))
    # Time-shared weights, selected once per utterance. Noncausal routing.
    mats = [np.vstack((q['win'], q['w'],q['b']))-base for q in deltas]
    theta = base+np.einsum('bi,ijk->bjk',w[:,1:],np.stack(mats))
    pre = x@theta[:,:d] + theta[:,None,-1]
    # Per-example recurrent weights. Use this same map for all prefixes including zero.
    m = np.zeros((len(x),x.shape[1]+1,16))
    x0 = np.full((len(x),16),flow.D)
    h = np.zeros_like(x0)
    for j in range(x.shape[1]):
        v = np.tanh(pre[:,j]+np.einsum('bi,bij->bj',m[:,j],theta[:,d:-1]))
        c,r,_,_ = layer.indexed(x0)
        panic = .65*(r-flow.P0)
        x0 = x0+flow.DT*(-(x0-flow.D)-.8*(c-flow.C0)-panic+h+flow.DRIVE*v)
        h = h+flow.DT*flow.RATE*(panic-h)
        m[:,j+1] = (1-flow.RHO)*m[:,j]+flow.RHO*(x0-flow.D)/flow.SCALE
    f = np.column_stack((m[:,1:].mean(1),m[:,-1]))
    z = f@p['out']+p['bias']
    return z,m,w


def maxabs(a):
    return float(np.abs(a).max())


def pair(z, m, ref, y):
    old, prev = ref
    ok,base = z.argmax(1)==y,old.argmax(1)==y
    return dict(n=len(y),hits=int(ok.sum()),ce=exp.ce(z,y),fixed=int((ok&~base).sum()),
                hurt=int((~ok&base).sum()),flips=int((z.argmax(1)!=old.argmax(1)).sum()),
                logit_max=maxabs(z-old),wire_max=maxabs(m-prev),
                wire_rms=float(np.sqrt(np.mean((m-prev)**2))))


def snap(p,x):
    z,tape = forward(p,x)
    return z,tape[1]


def compare(p,x,y,ref):
    return pair(*snap(p,x),ref,y)


def cost(arrays):
    return sum(a.nbytes for a in arrays)


def measured(fn):
    t,c = perf_counter(), thread_time()
    out = fn()
    return out, [perf_counter()-t,thread_time()-c]


def source_head(p,source_f,x,y,lam=.03):
    # Fit the change in class-mean logits with the frozen features.
    f = means(forward(p,x)[1][3],y)
    sd = f.std(axis=0)+1e-10
    left,right,bias = solve(f/sd,(source_f-f)@p['out'],lam,10)
    return dict(p,out=p['out']+(left@right)/sd[:,None],bias=p['bias']+bias)


def speaker_models(p, model, x, y, stats, source_f):
    bp_lr,reg = (.001,1.) if model=='active' else (.02,.1)
    z = {}
    for mode in ('bias','input4','input16','recurrent4'):
        rank = dict(bias=0,input4=4,input16=16,recurrent4=4)[mode]
        def candidate():
            parts = speaker_fit(p,stats,x,y,.03,rank,mode=='recurrent4')
            q = updated(p,parts)
            # Store a dense slope for the full-rank option
            n = cost([q['win'],q['b']]) if rank==16 else cost(parts)
            return q,n
        (q,n),tm = measured(candidate)
        z[mode] = (q,n,tm)
    head = cost([p['out'],p['bias']])
    for mode,fn,mem in (
        ('readout',lambda:readout(p,x,y,reg),head),
        ('teacher_head',lambda:source_head(p,source_f,x,y),head),
        ('bp16',lambda:bp(p,x,y,16,bp_lr),cost(p.values())),
        ('bp4',lambda:bp(p,x,y,4,.0001 if model=='active' else .005),cost(p.values()))):
        q,tm = measured(fn)
        z[mode] = (q,mem,tm)
    return z


def rank_profile(p,x):
    levels = [1,2,3,4,5,6,7,8,16,32]
    out=[]
    for seed in range(64):
        sel = np.random.default_rng(6800+seed).choice(len(x),32,replace=False)
        m = snap(p,x[sel])[1]
        a = np.concatenate((x[sel],m[:,:-1]),axis=-1)
        vals = []
        for n in levels:
            s = np.linalg.svd(augment(a[:n]),compute_uv=False)
            vals.append(int((s>s[0]*1e-11).sum()))
        out.append(vals)
    full = np.linalg.svd(augment(np.concatenate((x,snap(p,x)[1][:,:-1]),axis=-1)),
                         compute_uv=False)
    result = dict(n=levels,columns=len(full),full_smin=float(full[-1]),full_cond=float(full[0]/full[-1]),
                  rank_quantile=np.quantile(out,[0,.5,1],axis=0).tolist(),
                  full_count=(np.asarray(out)==len(full)).sum(0).tolist())
    if full[-1]<=1e-11*full[0]:
        raise RuntimeError('Unexpected rank deficiency')
    return result


def natural(data, audio, model):
    p = params('audio',model)
    (xs, ys, _),fresh,(test, labels, _) = data
    stats,st = measured(lambda:source_stats(p,xs,ys))
    source_f,tf = measured(lambda:means(forward(p,xs)[1][3],ys))
    rows = list(speakers(fresh,'dev',audio))
    # Fit all candidates and gates before any query score is read.
    archive = xs
    rules = []
    bank = []
    for (x,y),_,_ in rows:
        rule,gt = measured(lambda:projection(archive,x))
        assert np.all(gate(rule,archive)==0)
        rules.append(rule)
        archive = np.concatenate((archive,x))
        bank.append((speaker_models(p,model,x,y,stats,source_f),gt))
    old = snap(p,test)
    queries = [(x,y,snap(p,x)) for _,(x,y),_ in rows]
    allq = np.concatenate([x for x,_,_ in queries])
    ally = np.concatenate([y for _,y,_ in queries])
    base = snap(p,allq)
    report = dict(source_hidden=[st,cost(stats)],source_head=[tf,cost([source_f])],
                  gate_train_time=[g for _,g in bank],
                  source=pair(*old,old,labels),new=pair(*base,base,ally),
                  anchor_bytes=archive.nbytes,
                  rule_bytes=sum(r[0].nbytes+16 for r in rules))
    methods={}
    for mode in bank[0][0]:
        packs = [h[mode] for h,_ in bank]
        qs = [q for q,_,_ in packs]
        points = [snap(q,x) for q,(x,_,_) in zip(qs,queries)]
        local = [pair(z,m,ref,y) for (z,m),(_,y,ref) in zip(points,queries)]
        for q,(x,_,_),point in zip(qs,queries,points):
            replay = snap(q,x)
            assert all(np.array_equal(a,b) for a,b in zip(replay,point))
        latest = qs[-1]
        qz = tuple(np.concatenate(parts) for parts in zip(*points))
        collision = [snap(q,x) for q,(x,_,_) in zip(qs[1:]+qs[:1],queries)]
        methods[mode] = dict(per_speaker=local,all=pair(*qz,base,ally),
                wrong_id=pair(*(np.concatenate(s) for s in zip(*collision)),base,ally),
                last_overwrite_source=compare(latest,test,labels,old),
                last_overwrite_past=compare(latest,allq[:-90],ally[:-90],
                                           tuple(t[:-90] for t in qz)),
                bank_bytes=sum(v[1] for v in packs),edit_times=[t for _,_,t in packs],
                local_replay_exact=True)
        if mode in ('input16','recurrent4'):
            # A later adapter cannot change the protected inputs of any earlier prefix.
            preserved = []
            for i,((x,_),_,_) in enumerate(rows,1):
                zz,mm,_ = routed(p,qs[:i],rules[:i],x)
                zf,mf,_ = routed(p,qs,rules,x)
                preserved.append([maxabs(zz-zf),maxabs(mm-mf)])
            z,m,w = routed(p,qs,rules,xs)
            assert (w[:,0]==1.).all() and np.max(preserved)==0.
            source_sanity = pair(z,m,snap(p,xs),ys)
            assert source_sanity['logit_max'] < 1e-8 and source_sanity['wire_max'] < 1e-10
            zold,mold,wold = routed(p,qs,rules,test)
            z,m,w = routed(p,qs,rules,allq)
            target = np.repeat(np.arange(1,5),90)
            zz,mm = [],[]
            for i,(x,_,_) in enumerate(queries,1):
                zr,mr,_ = routed(p,qs[:i],rules[:i],x)
                zz.append(zr)
                mm.append(mr)
            methods[mode]['implicit'] = dict(
                exact_old_support=preserved, source_sanity=source_sanity,
                old=pair(zold,mold,old,labels), old_route_count=int((wold[:,0]<1).sum()),
                new=pair(z,m,base,ally), after_later=pair(z,m,(np.concatenate(zz),np.concatenate(mm)),ally),
                correct_route=int((w.argmax(1)==target).sum()),
                correct_mass=float(w[np.arange(len(target)),target].mean()),
                untouched=int((w[:,0]==1).sum()))
    assert all(np.array_equal(a,b) for a,b in zip(old,snap(p,test)))
    report.update(methods=methods,known_id_old_exact=True)
    return report


def transform(d,index,planes=1):
    # A separate seed per device. All parameters independent of samples and labels.
    rng = np.random.default_rng(191207+index)
    q = np.linalg.qr(rng.normal(size=(d,2*planes)))[0]
    angle = 2*np.pi/3
    turn = np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    r = np.eye(d)+q@(np.kron(np.eye(planes),turn-np.eye(2)))@q.T
    shift = rng.normal(size=d)
    shift *= .6*np.sqrt(d)/np.linalg.norm(shift)
    return r, shift


def drift(x,t):
    r,s = t
    return x@r+s


def calibration(train):
    x,y,_ = train
    rng = np.random.default_rng(870182)
    ids = np.stack([rng.permutation(np.flatnonzero(y==i))[:8] for i in range(10)])
    fit, guard = ids[:,:6].ravel(),ids[:,6:].ravel()
    # If chosen pilots leave a channel unidentified, repair using TRAIN only.
    # Swap within the same class, never drawing from the held-out guard.
    for _ in range(x.shape[-1]):
        keys = augment(x[fit])
        if np.linalg.cond(keys)<=1e6:
            return x[fit], y[fit], x[guard]
        axis = np.linalg.svd(keys,full_matrices=False)[2][-1]
        scores = np.abs(augment(x)@axis).reshape(len(x),-1).max(1)
        scores[np.r_[fit,guard]] = -np.inf
        j = int(scores.argmax())
        fit[np.flatnonzero(y[fit]==y[j])[-1]] = j
    raise ValueError('Calibration could not span the input')


def pair_fit(p, canonical, x, rank=2):
    return solve(x,(canonical-x)@p['win'],0.,rank)


def align(p, canonical, x):
    # Generic least squares input correction, then fold it into the first affine map.
    w = np.linalg.lstsq(augment(x),flat(canonical),rcond=1e-11)[0]
    return dict(p,win=w[:-1]@p['win'], b=p['b']+w[-1]@p['win'])


def fmse(p, canonical, x):
    # End-to-end BP on paired teacher logits, normalized per teacher output scale.
    target = snap(p,canonical)[0]
    scale = target.std(0)**2+1e-8
    ans = {k:v.copy() for k,v in p.items()}
    mom, vel = [{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    lr = .001 if maxabs(p['out'])>100 else .02
    for step in range(1,17):
        z, tape = forward(ans,x)
        grad = layer.backward(ENGINE, ans, tape,(z-target)/scale/len(z))
        exp.adam(ans,grad,mom,vel,step,lr=lr)
    return ans


def publish(bank, key, p, canonical, x, held, held_ref):
    if key in bank or key<1:
        return 'reserved'
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(held))):
        return 'nonfinite'
    if np.linalg.cond(augment(x))>1e6:
        return 'conditioning'
    parts = pair_fit(p,canonical,x)
    q = updated(p,parts)
    if maxabs((x@q['win']+q['b'])-(canonical@p['win']+p['b']))>1e-8:
        return 'fit'
    z,m = snap(q,held)
    if maxabs(z-held_ref[0])>1e-7 or maxabs(m-held_ref[1])>1e-8:
        return 'guard'
    for a in parts:
        a.flags.writeable = False
    bank[key] = parts
    return 'ok'


def lookup(bank,key,p):
    if key not in bank:
        return p
    return updated(p,bank[key])


def bank_digest(bank):
    h=hashlib.sha256()
    for k,v in sorted(bank.items()):
        h.update(k.to_bytes(8,'little'))
        for a in v:
            h.update(a.tobytes())
    return h.hexdigest()


def stress(p,train,count):
    support,_,guard = calibration(train)
    ref = snap(p,guard)
    bank = {}
    failed = {}
    audit, times = [],[]
    first = []
    for i in range(1,count+1):
        t = transform(len(p['win']),i)
        x,held = drift(support,t),drift(guard,t)
        status,dt = measured(lambda:publish(bank,i,p,support,x,held,ref))
        if status!='ok':
            raise AssertionError([i,status])
        times.append(dt)
        if i in (1,2,4,8) or i%128==0:
            if len(first)<4:
                first.append((i,held,snap(lookup(bank,i,p),held)))
            err = max(maxabs(m-n) for j,h,r in first
                      for m,n in zip(snap(lookup(bank,j,p),h),r))
            if err!=0.:
                raise AssertionError('retained model changed')
            audit.append([i,err])
    before = bank_digest(bank)
    failures = {'duplicate': (1,x,held), 'base':(0,x,held),
                'singular':(count+1,x*0,held), 'nan':(count+1,np.full_like(x,np.nan),held),
                'permuted':(count+1,x[::-1],held),
                'rank4':(count+1,drift(support,transform(len(p['win']),count+4,2)),held),
                'guard':(count+1,x,held[::-1])}
    for name,args in failures.items():
        k,z,h = args
        failed[name] = publish(bank,k,p,support,z,h,ref)
        assert failed[name]!='ok' and bank_digest(bank)==before
    assert lookup(bank,count+1,p) is p
    error = []
    for j in bank:
        held = drift(guard,transform(len(p['win']),j))
        z,m = snap(lookup(bank,j,p),held)
        error.append([maxabs(z-ref[0]),maxabs(m-ref[1])])
    return dict(count=len(bank), payload_bytes=sum(map(cost,bank.values())),
                estimated_u64_index_bytes=8*len(bank),shared_reference_bytes=cost([support,*ref]),
                cost_sum_s=np.sum(times,axis=0).tolist(),cost_median_s=np.median(times,axis=0).tolist(),
                final_guard_max=np.max(error,axis=0).tolist(),prefix_replay_max=audit,
                rejects=failed,rejects_preserved_digest=before)


def pooled(rows):
    totals = {k:sum(r[k] for r in rows) for k in ('n','hits','fixed','hurt','flips')}
    totals.update(ce=float(np.mean([r['ce'] for r in rows])),
                  wire_max=max(r['wire_max'] for r in rows),
                  logit_max=max(r['logit_max'] for r in rows),
                  episode_hits=[r['hits'] for r in rows])
    return totals


def synthetic(data,model):
    train,_,(test,y,_) = data
    task = 'digits' if test.shape[-1]==8 else 'audio'
    p = params(task,model)
    x,yt,guard = calibration(train)
    ref = snap(p,guard)
    bank,table = {},[]
    for i in range(1,9):
        t = transform(len(p['win']),i)
        z,held = drift(x,t),drift(guard,t)
        def guarded():
            if publish(bank,i,p,x,z,held,ref)!='ok':
                raise AssertionError('paired fit failed')
            return lookup(bank,i,p)
        def controls():
            return dict(
                hidden2=guarded,
                hidden1=lambda:updated(p,pair_fit(p,x,z,1)),
                least_squares=lambda:align(p,x,z),
                readout=lambda:readout(p,z,yt,.1),
                bp_paired=lambda:fmse(p,x,z),
                bp_ce=lambda:bp(p,z,yt,16,.001 if model=='active' else .02))
        pack = {k:measured(fn) for k,fn in controls().items()}
        pack['frozen'] = p,[0.,0.]
        table.append((t,pack))
    old = snap(p,test)
    rows={}
    for mode in table[0][1]:
        local, overwrite, time = [],[],[]
        final = table[-1][1][mode][0]
        for i,(t,pack) in enumerate(table,1):
            q,tm = pack[mode]
            z = drift(test,t)
            local.append(compare(q,z,y,old))
            time.append(tm)
            if i<8:
                overwrite.append(compare(final,z,y,snap(q,z)))
        rows[mode] = dict(local=pooled(local),overwrite_source=compare(final,test,y,old),
                          overwrite_past=pooled(overwrite),edit_times=time)
    rows['hidden2']['wrong_id'] = pooled([compare(lookup(bank,i%8+1,p),drift(test,t),y,old)
                                           for i,(t,_) in enumerate(table,1)])
    rows['hidden2']['base_preserved'] = compare(lookup(bank,0,p),test,y,old)
    assert rows['hidden2']['local']['wire_max']<1e-8 and rows['hidden2']['local']['logit_max']<1e-7
    assert rows['hidden2']['local']['flips']==0
    return dict(source=pair(*old,old,y),methods=rows)


def run(audio):
    out = dict(python=platform.python_version(), numpy=np.__version__,
               protocol_sha256=digest(HERE/'PROTOCOL.md'), code_sha256=digest(Path(__file__)),
               active_sha256=digest(ROOT/'active_edit.json'), check_sha256=digest(ROOT/'checkpoints'/'SHA256SUMS'))
    for task in TASKS:
        data = exp.load_data(task,audio)
        out[task]={}
        for model in MODELS:
            p = params(task,model)
            raw = data[0][0]
            orig = flow.run('hx',p,raw[:32])
            z,m = snap(p,raw[:32])
            check = [maxabs(z-orig[0]),maxabs(m[:,1:]-orig[3]['wire'])]
            assert max(check)<1e-8
            info=dict(base_bytes=cost(p.values()),parity=check,rank=rank_profile(p,raw))
            info['paired_stress']=stress(p,data[0],1024)
            info['paired_scores']=synthetic(data,model)
            if task=='audio':
                info['speaker']=natural(data,audio,model)
            out[task][model] = info
    return out


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path, default=ROOT.parent/'audio')
    parser.add_argument('--tune',action='store_true')
    args=parser.parse_args()
    with threadpool_limits(1):
        print(json.dumps(tune(args.audio) if args.tune else run(args.audio),allow_nan=False,indent=1))
