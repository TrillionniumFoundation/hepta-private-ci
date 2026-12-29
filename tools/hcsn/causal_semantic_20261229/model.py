"""Compile authored equilibrium fields into a separate post-body HCSN layer."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from lexicon import LABELS, WEIGHT, calibrate, encode

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'causal_stem_20261229'
sys.path.insert(0, str(BASE))
from stem import F, Q, check, digest, law, SIZES, step, word
from infer import verified_model
from native import Native
from protected import edit

R = np.repeat([.92, .65], 4)
BASE_SEAL = '29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+'\n')


def identities(size):
    check(size in SIZES and sha(BASE/'RELEASE.json') == BASE_SEAL, 'base identity')
    return dict(profile=size, schema='two-rates-1', base=sha(BASE/'results'/size/'weights.npz'),
                lexicon=sha(ROOT/'lexicon.py'))


def targets(v):
    check(v.shape[-1] == 4 and (v>=0).all() and (v<=1).all(), 'evidence')
    eq = (22 + 6*np.concatenate([v,v], axis=-1))/64
    lam = .5/eq
    hit = lam-.5
    dt = -np.log(R)/lam
    check((hit>=.625).all() and (hit<1).all() and (dt>.05).all() and (dt<1).all(), 'inverse branch')
    drive = .825-.5*np.log((1-hit)/.375)
    clock = np.log((dt-.05)/(1-dt))
    _,_,_,da,ra = law(drive,clock)
    check(np.max(abs(da-R))<2e-15 and np.max(abs(ra-(1-R)*eq))<2e-15, 'rate residual')
    return np.concatenate((drive,clock),axis=-1)


def blank(d):
    w = np.zeros((16,d+1),F)
    w[:,-1] = targets(np.zeros(4))
    return w


def compile_field(m, op=None):
    # No issue titles, IDs, repository labels or actual event frequencies are read here.
    probes = np.zeros((33,1,32),F)
    probes[:32,0] = np.eye(32)
    keys = m.run(probes,native=op)[0][:,0]
    w, stats = edit(blank(m.d),keys[:32],targets(WEIGHT),keys[32:],max_norm=32.)
    return w, dict(editor=stats, keys=digest(keys), neutral=digest(blank(m.d)),
                   target=digest(targets(WEIGHT)), matrix=digest(w),
                   additional_f32=w.size, identity=identities(m.preset))


def build(size, op, folder):
    folder.mkdir(exist_ok=True, parents=True)
    m = verified_model(size)
    original = digest(m.head)
    w, info = compile_field(m, op)
    check(digest(m.head)==original, 'mutated readouts')
    with (folder/'route.npz').open('xb') as f:
        np.savez_compressed(f, matrix=w, **info['identity'])
    info.update(head=original, blob=sha(folder/'route.npz'),
        dense_with_route=json.loads((BASE/'results'/size/'manifest.json').read_bytes())['weights']+w.size,
        hia=dict(op.report) if op else None)
    save(folder/'build.json',info)
    _, reloaded = load_model(size,folder)
    check(np.array_equal(w,reloaded),'storage')
    return info


def load_model(size, folder=None):
    folder = ROOT/'results'/size if folder is None else folder
    info = json.loads((folder/'build.json').read_bytes())
    expected = identities(size)
    m = verified_model(size)
    check(info['identity']==expected and info['head']==digest(m.head) and
          sha(folder/'route.npz')==info['blob'], 'weight provenance')
    with np.load(folder/'route.npz', allow_pickle=False) as f:
        check(set(f.files)=={'matrix',*expected} and
              all(f[k].shape==() and str(f[k])==v for k,v in expected.items()),'profile')
        w = f['matrix']
    check(w.shape==(16,m.d+1) and w.dtype==F and np.isfinite(w).all() and
          digest(w)==info['matrix'], 'matrix')
    return m,w


def inputs(seqs):
    check(isinstance(seqs,list) and seqs and all(isinstance(s,list) and 1<=len(s)<=12 and
          all(type(i) is int and 0<=i<32 for i in s) for s in seqs), 'sense sequence')
    lens = np.array(list(map(len,seqs)))
    grid = np.zeros((len(seqs),max(lens),32),F)
    for j,s in enumerate(seqs):
        grid[j,np.arange(len(s)),s] = 1
    return grid, lens


def combine(hist,lens):
    n,t,_ = hist.shape
    live = np.arange(t)[None,:] < lens[:,None]
    norm = hist/(1.-R**np.arange(1,t+1)[:,None])
    slow = norm[np.arange(n),lens-1,:4]
    fast = np.max(np.where(live[:,:,None],norm[:,:,4:],-np.inf),axis=1)
    return calibrate(.65*slow+.35*fast)


def direct(x,lens):
    ev = x.astype('d') @ WEIGHT
    h = np.zeros((len(x),8))
    hist = []
    for v in ev.transpose(1,0,2):
        h = R*h+(1-R)*np.tile(v,(1,2))
        hist.append(h)
    return combine(np.stack(hist,axis=1),lens)


def readout(keys,w,lens,op=None):
    n,t,_ = keys.shape
    y = (keys.reshape(n*t,-1) @ w.T).reshape(n,t,16).astype('d')
    b = np.full((n,8),3*Q//8,np.int64)
    a = np.full((n,8),22*Q//64,np.int64)
    hist = []
    for k in range(t):
        q = tuple(word(v) for v in law(y[:,k,:8], y[:,k,8:]))
        db,g,rb,da,ra = q
        check(min(v.min() for v in q)>=0 and (db+g+rb<=Q).all() and (da+ra<=Q).all()
              and max((db+g).max(),da.max())<=Q*122//125, 'physical range')
        b,a = step(q,b,a) if op is None else op(q,b,a,-1,k)
        hist.append((64*(a/Q)-22)/6)
    return combine(np.stack(hist,axis=1),lens)


def predict(m,w,seqs,op=None):
    x,lens = inputs(seqs)
    keys,_ = m.run(x,native=op)
    return readout(keys,w,lens,op)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('size', choices=SIZES)
    cli.add_argument('--hia',action='store_true')
    action=cli.add_mutually_exclusive_group(required=True)
    action.add_argument('--build',action='store_true')
    action.add_argument('--title')
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp) if args.hia else None
        if args.build:
            result=build(args.size,op,ROOT/'results'/args.size)
        else:
            from data.selection import normalize
            tokens=normalize(args.title)
            check(tokens is not None,'outside supported title domain')
            events=encode(tokens)
            m,w=load_model(args.size)
            z=predict(m,w,[events],op)[0]
            result=dict(events=events, raw=dict(zip(LABELS,z.tolist())), silent=events==[31],
                        proposed=LABELS[z.argmax()], authority='DENY_ALL', actions=0)
    print(json.dumps(result,indent=2,allow_nan=False))
