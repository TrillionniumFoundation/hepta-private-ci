"""Rebuild a price readout from a frozen hidden-state cache and sweep the research controller.
Input R13 is a private directory. Only aggregate summaries leave the process.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.special import softmax

G = 15 / 16
R = [0.125, 0.5, 2.0]
SCENARIOS = [(lag, fee) for lag in range(3) for fee in [0., .1, .25, .5]]
SCALE = 10**7


def sha(x):
    return hashlib.sha256(x).hexdigest()


def load(path):
    def file(name, digest):
        f = path / name
        if sha(f.read_bytes()) != digest:
            raise ValueError(name + ' binding mismatch')
        return f
    m = dict(np.load(file('native/input/market.npz',
        '94cb77e571be63c74f69ed294b3042740650fc1d5943cb94850ed4e2d6cb14e5')))
    src = file('native/input/latest.safetensors',
        '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0').read_bytes()
    with np.load(file('control/sample.npz',
        'd48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a')) as ref:
        for a, b in [('Y_ix','ids'),('Y_z','z'),('Y_pay','pay')]:
            np.testing.assert_array_equal(ref[a], m[b])
        np.testing.assert_allclose(ref['Y_cost']+.1, m['cost'], atol=3e-12, rtol=0)
        m.update({k:ref[k] for k in ['M','V','alpha','beta','Y_t']})
    np.testing.assert_array_equal(m['Y_t']//86400000,
                                  np.repeat(np.unique(m['day']),40))
    age = m['Y_t'][m['ids']]-m['t']
    if not (np.all((0 <= age) & (age <= 5000)) and np.all(np.diff(m['ids']) > 0)):
        raise ValueError('clock or chronology')
    h = m['H'].astype(float)
    m['H'] = h
    m['src'] = src
    m['logits'] = forward(m,src)
    assert np.max(abs(m['logits']-m['z'])) < 1.0e-6
    return m


def row(x):
    return np.frombuffer(x, dtype='<f4', offset=472+6440).astype(float)


def forward(m, image):
    a = row(image)
    if len(a)!=769 or image[:-3076]!=m['src'][:-3076] or image[-4:]!=m['src'][-4:]:
        raise ValueError('unexpected edit')
    return m['H'] @ (m['W'].astype(float)+a[-1]*a[:-1]) + m['b'].item()


def physical(src, delta, r):
    a = row(src)
    for scale in [1.,1.-1e-6,1.-1e-5]:
        patch = (a[:-1]+delta*scale/a[-1]).astype('<f4').tobytes()
        edited = src[:-3076] + patch + src[-4:]
        actual = np.linalg.norm((row(edited)[:-1]-a[:-1])*a[-1])
        if np.isfinite(actual) and 0 < actual <= r:
            return edited, float(actual)
    raise ValueError('F32 budget')


def center(x):
    return x-x.mean(axis=1,keepdims=True)


def ridge(x, target):
    """Trust-region least squares including interior minimum-norm solutions."""
    eig, basis = np.linalg.eigh(x.T@x)
    mask = eig > eig.max()*1e-12
    d = eig[mask]
    b = basis[:,mask]
    v = b.T@(x.T@target)
    def at(r):
        lo = 0.
        hi = np.linalg.norm(v)/r
        for _ in range(75):
            mid = (lo+hi)/2
            if np.linalg.norm(v/(d+mid)) > r:
                lo = mid
            else:
                hi = mid
        return b@(v/(d+hi))
    return at


def adam(h,z,target,r,ce):
    x = h.reshape(-1,768)
    delta = np.zeros(768)
    m, v = 0., 0.
    for i in range(1,1001):
        logits = z + (x@delta).reshape(z.shape)
        e = softmax(logits,axis=1)-target if ce else center(logits-target)
        g = (e.ravel()@x)/len(h)
        m = .9*m+.1*g
        v = .999*v+.001*g*g
        lr = .002 * (.01+.99*(1+np.cos(np.pi*i/1000))/2)
        delta -= lr*(m/(1-.9**i))/(np.sqrt(v/(1-.999**i))+1e-8)
        delta *= min(1.,r/max(1.e-16,np.linalg.norm(delta)))
    return delta


def fit(m):
    ids = m['ids']
    fitmask = (ids<120)&(m['label']>=0)
    y = m['label'][fitmask]
    prior = np.bincount(y,minlength=7)+.5
    prior = prior/prior.sum()
    rng = np.random.default_rng(20261214)
    one = np.eye(7)[y]
    direction = np.clip(m['M'],-4,4)/4
    pay = m['pay'][ids,1,0]
    use = (ids<120) & np.isfinite(pay)
    targets = {
        'direct_log_prior': (fitmask, np.broadcast_to(np.log(prior),one.shape)),
        'direct_label': (fitmask, np.log(prior)+2*(one-prior)),
        'permuted': (fitmask, np.log(prior)+2*(one[rng.permutation(len(y))]-prior)),
        'direct_gross': (use, np.log(prior)+np.clip(pay[use,None],-4,4)/4*direction)
    }
    models = {'source':(m['src'],0.)}
    for name,(mask,t) in targets.items():
        h = m['H'][mask]
        h = h-h.mean(1,keepdims=True)
        z = center(m['logits'][mask])
        solve = ridge(h.reshape(-1,768),center(t-z).ravel())
        for r in R:
            def add(k,d):
                models[k+'_'+str(r)] = physical(m['src'],d,r)
            delta = solve(r)
            add(name,delta)
            if name=='direct_gross':
                add('adam_gross',adam(h,z,t,r,False))
            if name=='direct_label':
                add('adam_ce',adam(h,z,one,r,True))
                u = rng.normal(size=768)
                add('matched_random',u*np.linalg.norm(delta)/np.linalg.norm(u))
    return prior,models


def advantage(m, p, mask):
    """Rows x remaining rights x [WAIT,Call,Put]."""
    v = G*m['V'][m['ids'][mask]%4]
    price = m['cost'][mask,None,None]
    out = np.zeros((len(v),2,3))
    for j,sign in enumerate((1,-1),1):
        u = np.clip(sign*m['M']-price+v[:,:2,None],-4,4)
        out[:,:,j] = (u*p[:,None,:]).sum(2)-v[:,1:]
    return out


def crossings(a,b):
    """Exact tie and interval representatives of rounded affine advantages."""
    cuts = {Fraction(0),Fraction(1)}
    for i,j in [(0,1),(0,2),(1,2)]:
        left = (a[...,i]-a[...,j]).ravel()
        right = (b[...,i]-b[...,j]).ravel()
        for l,r in zip(left,right):
            if l*r < 0:
                cuts.add(Fraction(int(l),int(l-r)))
    c = sorted(cuts)
    # Mediant lies strictly inside each open interval and keeps integers small.
    return sorted(c+[Fraction(x.numerator+y.numerator,x.denominator+y.denominator)
                     for x,y in zip(c,c[1:])])


def action(ids, a, b, alphas):
    assert np.max(np.abs([a,b]))<=9*SCALE
    num = np.array([v.numerator for v in alphas],dtype=np.int64)[:,None,None,None]
    den = np.array([v.denominator for v in alphas],dtype=np.int64)[:,None,None,None]
    assert den.max()<=8*9*SCALE
    tab = np.zeros((len(num),120,3),dtype=np.int8)
    tab[:,ids,1:] = np.array([0,1,-1],dtype=np.int8)[
        (a[None]*(den-num)+b[None]*num).argmax(-1)]
    out = np.zeros(tab.shape[:2],dtype=np.int8)
    rights = np.full((len(num),30),2,dtype=np.int8)
    for t in range(4):
        x = np.take_along_axis(tab[:,t::4,:],rights[...,None],axis=2)[...,0]
        out[:,t::4] = x
        rights -= abs(x)
    assert np.all(rights>=0)
    return out


def settle(actions, pay):
    """Return per-path known cash, NDU lower and upper bounds and holes by day."""
    results = []
    for lag, fee in SCENARIOS:
        x = np.where(actions==0,0.,actions*pay[:,lag,0]-pay[:,lag,1]-fee)
        x = x.reshape(len(actions),3,10,4)
        lo = hi = 0.
        for t in range(3,-1,-1):
            lo = np.nan_to_num(np.clip(x[:,:,:,t]+G*lo,-4,4),nan=-4.)
            hi = np.nan_to_num(np.clip(x[:,:,:,t]+G*hi,-4,4),nan=4.)
        results.append(np.stack([np.nansum(x,axis=(2,3)),lo.sum(2),hi.sum(2),
                                  np.isnan(x).sum((2,3))],axis=-1))
    return np.stack(results,axis=1)


def evaluate(m, block, prior, raw, fixed=None):
    mask = (m['ids']//120==block)
    ids = m['ids'][mask]%120
    quant = lambda q: np.rint(advantage(m,q,mask)*SCALE).astype(np.int64)
    a = quant(np.broadcast_to(prior,(len(ids),7)))
    b = quant(raw[mask])
    alphas = crossings(a,b) if fixed is None else [fixed]
    plans = action(ids,a,b,alphas)
    _, idx = np.unique(plans,axis=0,return_index=True)
    idx.sort()
    x = plans[idx]
    pay = m['pay'][120*block:120*(block+1)]
    res = settle(x,pay)
    sums = res.sum(axis=2)
    valid = sums[:,:,3].max(1)==0
    cash = sums[:,:,0].min(1)
    val = sums[:,:,1].min(1)
    robust = valid & (val>0) & (cash>0)
    eligible = np.flatnonzero(valid)
    # Unconditional forced-choice diagnostic if no admissible C action plan.
    order = eligible if len(eligible) else np.arange(len(idx))
    j = max(order,key=lambda i:(val[i],cash[i],-idx[i]))
    t = alphas[idx[j]]
    nominal = res[j,5]
    summary = dict(points=len(plans),unique=len(x),complete=int(valid.sum()),
        nonempty_complete=int((valid & np.any(x!=0,axis=1)).sum()),
        robust=int(robust.sum()),robust_all_days=int((robust &
            (res[:,:,:,:2]>0).all((1,2,3))).sum()),mix=str(t),
        calls=int((x[j]>0).sum()),puts=int((x[j]<0).sum()),
        any_holes=int(sums[j,:,3].max()),cash_known_nominal=nominal[:,0].sum(),
        ndu_nominal_lower=nominal[:,1].sum(),ndu_nominal_upper=nominal[:,2].sum(),
        worst_cash=cash[j] if valid[j] else None,worst_ndu_lower=val[j],
        best_complete_cash=float(cash[valid].max()) if valid.any() else None,
        best_complete_ndu=float(val[valid].max()) if valid.any() else None,
        pick_pass=bool(robust[j]))
    return t,summary,nominal


def nll(m,block,p):
    mask = (m['ids']//120==block)&(m['label']>=0)
    nll = -np.log(p[mask,m['label'][mask]])
    return float(nll.mean()), np.bincount(m['ids'][mask]%120//40,weights=nll,minlength=3)


def native_run(binary,src,images,lines):
    tsv = ('candidate\twords\tday\ttotal\tknown\tprice\tcash\tndu\n'+'\n'.join(lines)+'\n').encode()
    with tempfile.TemporaryDirectory() as td:
        path = Path(td)/'preview.bin'
        path.write_bytes(src+b''.join(images))
        run = subprocess.run(['/bin/sh','-c','exec "$1" --images "$2" "$3" 3<"$4"',
                 'review',str(binary.resolve()),sha(src),sha(tsv),str(path)],
                 input=tsv,capture_output=True,check=True)
        ret = json.loads(run.stdout)
        assert len(ret['reports'])==len(images) and not ret['deployment_authorized']
        for i,img in zip(ret['reports'],images):
            assert i['inverse_readback'] and i['candidate']==sha(img)
        return ret


def main(path,out,binary):
    m = load(path)
    prior,models = fit(m)
    probs = {k:softmax(forward(m,x),axis=1) for k,(x,_) in models.items()}
    probs['prior'] = np.broadcast_to(prior,m['z'].shape)
    val = {k:evaluate(m,1,prior,p)[:2] for k,p in probs.items()}
    y = m['label']
    ids = m['ids']
    # Freeze C ranking before F. WAIT dominates if no plan has strictly positive joint value.
    good = [k for k,(_,s) in val.items() if s['pick_pass']]
    picked = max(good,key=lambda k:(val[k][1]['worst_ndu_lower'],val[k][1]['worst_cash'],
                                    -float(val[k][0]))) if good else 'WAIT'
    result = {'selection':picked,'source_max_logit_error':float(abs(m['z']-m['logits']).max()),
              'counts':[], 'models':{}}
    for i in range(3):
        mask = ids//120==i
        result['counts'].append(dict(slots=120,inputs=int(mask.sum()),
                labels=int((mask&(y>=0)).sum()),complete=int(np.isfinite(m['pay'][ids[mask]]).all((1,2)).sum())))
    base_loss, base_days = nll(m,2,probs['prior'])
    mask = (ids>=240)&(y>=0)&np.isfinite(m['pay'][ids]).all((1,2))
    known = np.bincount((ids[mask]-240)//40,minlength=3)
    lines,images = [],[]
    for k,p in probs.items():
        u,choice = val[k]
        _,s,nom = evaluate(m,2,prior,p,u)
        _,oracle,_ = evaluate(m,2,prior,p)
        mix = (1-float(u))*probs['prior']+float(u)*p
        loss, by_day = nll(m,2,mix)
        result['models'][k] = dict(C=choice,F=s,F_oracle=oracle,raw_nll=nll(m,2,p)[0],
                                  mixed_nll=loss,prior_nll=base_loss)
        if k in ['source','prior']:
            continue
        image,r = models[k]
        words = int(np.sum(np.frombuffer(image[472:],'<u4')!=np.frombuffer(m['src'][472:],'<u4')))
        result['models'][k].update(changed=words,norm=r)
        images.append(image)
        for i in range(3):
            gains = (base_days[i]-by_day[i],nom[i,0],nom[i,1])
            lines.append('\t'.join(map(str,[sha(image),words,i+1,40,int(known[i]),
                                        *[int(np.rint(v*1e6)) for v in gains]])))
    p8 = m['beta']+m['alpha']*probs['source']
    result['original_affine_diagnostic'] = dict(nll=nll(m,2,p8)[0],
        F=evaluate(m,2,prior,p8,Fraction(1))[1])
    if binary:
        ret = native_run(binary,m['src'],images,lines)
        result['native'] = dict(known=ret['known'],slots=ret['total'],pick=ret['offline_pick'],
            panel_sha256=ret['panel_sha256'],inverse=sum(x['inverse_readback'] for x in ret['reports']),
            reject_masks=[x['reject_mask'] for x in ret['reports']])
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--native',type=Path)
    args=parser.parse_args()
    main(args.path,args.out,args.native)
