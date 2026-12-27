"""Restricted GRID replay, portable NumPy. Keep private packets and weights on the controller."""
import hashlib
import itertools
import json
import sys
from pathlib import Path
import numpy as np

PINS = {"fit": "747df0e77e5defdd100e9d232dbd99f5f4729bc38967746f46b7760f3bdaf083",
        "selection": "d7b17f20cff6545d7cf5bc7878588719edf752b633c735f174e8cee3d839e2a4",
        "external": "ed6a473614908121b5d78cebe5e1a4d1305d49c0cdd0c86f2829894f1014c68c",
        "replica": "d09fe0a5f370503167adb787e4d19cc5b861e954afa994aae6ad1a26eee8e24d"}
TEMPS = (.5, 1., 2.)
RULES = ("uniform", "entropy", "error", "margin", "legacy", "entropy_soft")
COLUMNS = list(itertools.product(RULES, TEMPS, TEMPS))
READ = {}


def read(base, key):
    data = (base/key).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert READ.setdefault(key, digest) == digest
    return json.loads(data)


def data(base, split):
    phase = split.upper() if split in ("external", "replica") else "ORIGINAL"
    public = read(base, f"CENSORED_CTC_{phase}_V1/PUBLIC.json")
    if phase == "ORIGINAL":
        public = [r for r in public if r['split']==split]
    folder = {"ORIGINAL":"ASR_192","EXTERNAL":"ASR_EXTERNAL_128","REPLICA":"REPLICA_256_FULL"}[phase]
    late = {(r["speaker"],r["stem"]):r["joint_law"] for r in read(base, folder+"/ASR.json")["rows"]}
    key = f"ALL16_{split.upper()}/BANK.json"
    bank = read(base, key)
    assert READ[key] == PINS[split]
    assert [r["packet"] for r in public] == [r["packet"] for r in bank]
    assert len({r['packet'] for r in public}) == len(public)
    early = [r['clocks']['1.0'] for r in public]
    a = np.array([c["law"] for c in early])
    b = np.array([late[r["speaker"],r["stem"]] for r in public])
    for dist in (a,b):
        assert np.all(dist>=0) and np.allclose(dist.sum(1), 1., rtol=0, atol=1e-9)
    covered = [max(-20.,c["log_covered"]/c["frames"])/20. for c in early]
    cmd = [[r["command"]==n for n in ("bin","lay","place","set")] for r in public]
    groups = [np.arange(len(bank))]
    if split=="fit":
        groups = np.split(groups[0],3)
    if split=="replica":
        count, ids = {}, []
        for r in public:
            s = r["speaker"]
            ids.append(count.get(s,0)%2)
            count[s] = count.get(s,0)+1
        groups = [np.flatnonzero(np.array(ids)==i) for i in (0,1)]
    get = lambda k: np.array([r[k] for r in bank])
    G = get('psd' if split=='fit' else 'cross')
    assert split!='fit' or np.linalg.eigvalsh(G).min() >= -1e-10
    return (a,b,covered,cmd,groups), (G, get('hit'), get('u_by_rep').mean(1), get('speaker'))


def temperature(x, t):
    z = x**(1/t)
    return z/z.sum(1,keepdims=True)


def logistic(score):
    low, high = score.min()-50, score.max()+50
    for _ in range(80):
        center = (low+high)*.5
        p = 1/(1+np.exp(center-score))
        if p.mean()>.5:
            low = center
        else:
            high = center
    return p


def rules(early, covered, cmd, groups, prior):
    # No late observation or targets at the allocation boundary.
    q = np.sort(early)
    entropy = -(early*np.log(np.maximum(early,1e-100))).sum(1)/np.log(16.)
    features = np.column_stack([1-q[:,-1], entropy, 1-q[:,-1]+q[:,-2], covered, cmd])
    w = {name:np.zeros(len(q)) for name in RULES}
    params = prior['arms']['both']['params'][2:]
    scaler = prior['scaler']
    score = (features-scaler['mu'])/scaler['sd']@params
    for g in groups:
        k = len(g)//2
        assert k*2 == len(g)
        w['uniform'][g] = .5
        for name, col in [('entropy',1), ('error',0), ('margin',2)]:
            w[name][g[np.argsort(-features[g,col],kind='stable')[:k]]] = 1
        w['legacy'][g] = logistic(score[g])
        w['entropy_soft'][g] = logistic(entropy[g]*8)
        for row in w.values():
            assert abs(row[g].sum()-k)<1e-9
    return w


def columns(inputs, prior):
    a,b,covered,cmd,groups = inputs
    weights = rules(a, covered, cmd, groups, prior)
    def atom(name,t0,t1):
        w = weights[name][:,None]
        return (1-w)*temperature(a,t0)+w*temperature(b,t1)
    return np.stack([atom(*key) for key in COLUMNS],axis=-1), atom(
        'legacy', *prior['arms']['both']['actual_temperature'])


def fit(X, targets, subset):
    # Minimize mean (q - u/6) over a simplex by pairwise conditional gradients.
    G,h,u,_ = targets
    X = X[:,:,subset]
    A = np.einsum('bik,bij,bjl->kl',X,G,X,optimize=True)/(6*len(X))
    A = (A+A.T)/2
    b = -np.einsum('bik,bi->k',X,2*h+u)/(6*len(X))
    assert np.linalg.eigvalsh(A).min()>-1e-10
    x = np.zeros(len(subset))
    x[0] = 1
    for i in range(20000):
        grad = 2*A@x+b
        j = grad.argmin()
        gap = x@grad-grad[j]
        if gap<1e-10:
            break
        k = np.where(x>0,grad,-np.inf).argmax()
        c = A[j,j]+A[k,k]-2*A[j,k]
        step = min(x[k], (grad[k]-grad[j])/(2*max(c,1e-16)))
        x[j] += step
        x[k] -= step
    z = np.zeros(len(COLUMNS))
    z[subset] = x
    assert np.isclose(z.sum(),1.) and z.min()>=0
    g = 2*A@x+b
    return z, dict(active=[[list(COLUMNS[k]),z[k]] for k in np.flatnonzero(z)],
                   gap=float(x@g-g.min()), iterations=i+1, J=float(5/6+x@A@x+x@b))


def outcomes(p, targets):
    G,h,u,_ = targets
    assert np.all(p>=0) and np.allclose(p.sum(1),1.)
    q = (5-2*(h*p).sum(1)+np.einsum('bi,bij,bj->b',p,G,p))/6
    hit = (u*p).sum(1)
    return np.column_stack([q-hit/6,q,hit])


def main(base):
    prior = read(base,'ALL16_FITTED/PARAMS.json')
    inp, y = data(base, 'fit')
    X, _ = columns(inp,prior)
    policies, report = {}, {}
    for name, names in [('static',['uniform']), ('dynamic',RULES),
                        ('no_legacy',[r for r in RULES if r!='legacy'])]:
        subset = [i for i,k in enumerate(COLUMNS) if k[0] in names]
        policies[name], report[name] = fit(X,y,subset)
    report['fit_sha256'] = hashlib.sha256(np.stack(list(policies.values())).astype('<f8').tobytes()).hexdigest()
    train = set(y[3])
    speakers = set()
    for split in PINS:
        inp,y = data(base,split)
        if split in ('external','replica'):
            assert not set(y[3]) & (train|speakers)
            speakers.update(y[3])
        X, old = columns(inp,prior)
        rows = {k:outcomes(X@z,y) for k,z in policies.items()}
        rows['legacy'] = outcomes(old,y)
        rows['uniform'] = outcomes(X[:,:,COLUMNS.index(('uniform',1.,1.))],y)
        if split=='fit':
            for k in policies:
                assert abs(rows[k][:,0].mean()-report[k]['J'])<1e-10
        report[split] = dict(n=len(X), means={k:v.mean(0).tolist() for k,v in rows.items()},
            paired_by_speaker={k:[(rows['dynamic']-v)[y[3]==s].mean(0).tolist() for s in np.unique(y[3])]
                               for k,v in rows.items() if k!='dynamic'})
    print(json.dumps(dict(replay=report, files=READ), separators=(',',':'), allow_nan=False))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('run with checks enabled')
    main(Path(sys.argv[1]))
