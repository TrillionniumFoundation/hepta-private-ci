"""Stabilize an existing 21-row clock projection, without changing its real map.

Pinned 0.1B reset body and full-width FP32 final layer. Host trace diagnostics
use binary64. The pure FP32 arm (including inverse readout) uses neither
those diagnostics nor native HIA results. Only synthetic symbols are used.
"""
from pathlib import Path
import argparse
import json
import tempfile
import numpy as np
from scipy.special import logit
import multimemory as mm
import compact_memory as cm
import forge
import batched
import forward
import hia_q38 as h

F = np.float32
CFG, K, check = mm.CFG, mm.K, mm.check
PREVIOUS = '4081e73787919ed12111f4765924e8f1206fc118016c7517d2e384439eb6ccca'
SEED = 161907
SHARE = np.arange(K) // 7
SHOCK = F(2**-12)


def f32(*arrays):
    check(all(x.dtype == '<f4' and np.isfinite(x).all() for x in arrays), 'not finite binary32')


def lift(x):
    # Prove literal equality using integer lifts. No subtraction tolerance.
    y = x.astype('<f8') * (1 << 52)
    check(cm.peak(y) < 2**60 and np.array_equal(y, y.astype('<i8')), 'dyadic lift')
    return y.astype('<i8')


def compile_split(p, path):
    w = p['time'].reshape(3,7,1024)
    phase = w[:,6:7].copy()
    candidate = w-phase
    valid = (lift(candidate)+lift(phase) == lift(w)).all(axis=1, keepdims=True)
    phase[~valid] = F(0)
    residual = w-phase
    check(np.array_equal(lift(residual)+lift(phase), lift(w)), 'changed operator')
    bank = np.concatenate((residual.reshape(-1,1024), phase[:,0]),axis=0)
    f32(bank)
    check(bank.shape == (24,1024) and cm.peak(bank) <= cm.peak(w), 'scale')
    with path.open('xb') as f:
        np.savez_compressed(f, **{k:a for k,a in p.items() if k!='time'},
                            parent=np.array(cm.PARENT), source=np.array(PREVIOUS),
                            time_rows=bank, add_row=(21+SHARE).astype('u1'))
    with np.load(path,allow_pickle=False) as z:
        check(z['source'].item() == PREVIOUS and np.array_equal(z['add_row'],21+SHARE), 'metadata')
        check(np.array_equal(z['time_rows'],bank) and all(np.array_equal(a,z[k])
              for k,a in p.items() if k!='time'), 'reload')
        bank = z['time_rows']
    return bank, dict(patch_sha256=forge.sha(path), bytes=path.stat().st_size,
                      original_time_sha256=cm.sha(w), split_time_sha256=cm.sha(bank),
                      exact_coefficients=w.size, max_lift_residual=0,
                      retained_group_columns=cm.count(valid), excluded_group_columns=cm.count(~valid),
                      max_before=cm.peak(w), max_after=cm.peak(bank),
                      max_row_norm_before=cm.peak(np.linalg.norm(w.astype(float),axis=-1)),
                      max_row_norm_residual=cm.peak(np.linalg.norm(residual.astype(float),axis=-1)))


def new_sequences(folder, u, old_symbols):
    # Independent full sequences, not resampled from the development dictionary.
    rng = np.random.default_rng(SEED)
    inputs, symbols = [], {}
    for n in (3,4):
        a = rng.integers(32,size=(256,n,14),dtype='u1')
        symbols[n] = a
        evt = np.ones((len(a), n, 32),dtype='<f4')
        evt[:,:,:14] = a/32.
        evt[:,:,29:] = -1
        for j in range(n-1):
            evt[:,j,29+j] = 0
        inputs.append(evt.reshape(-1,32))
    raw = np.vstack(inputs)
    all_rows = np.vstack((old_symbols,(32*raw[:,:14]).astype('u1')))
    check(len(np.unique(all_rows,axis=0)) == len(all_rows), 'event overlap')
    manifest = folder/'manifest.json'
    check(forge.sha(manifest) == cm.PARENT,'stem')
    m = json.loads(manifest.read_text())
    def take(key):
        path = folder/(key+'.npy')
        check(forge.sha(path) == m['tensors'][key]['sha256'], key)
        return np.load(path, allow_pickle=False)
    x = batched.linear(raw.reshape(-1,2,32),u,take('input_projection.bias'))
    for i in range(23):
        w = {s+'.'+t:take(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
             for t in ('weight','bias')}
        for j in range(0,len(x),256):
            x[j:j+256] = cm.reset_layer(x[j:j+256], w)
    x = x.reshape(-1,1024)
    f32(x)
    return {3:(x[:768].reshape(256,3,1024),symbols[3]),
            4:(x[768:].reshape(256,4,1024),symbols[4])}


def padded(rows):
    z = np.zeros((1024,1024),dtype='<f4')
    z[:len(rows)] = rows
    return z


def project(u, weight, mode):
    a = u @ weight.T
    f32(a)
    if mode == 'split':
        check(a.shape[-1] == 1024, 'projection width')
        # Same width, three temporary lanes in the unused part of the time FC.
        a[:,:,:K] += a[:,:,21+SHARE]
        a[:,:,K:24] = F(0)
    return a[:,:,:K].copy()


def terminal(x, time, p):
    # Dense FP32 state path. The original drive and gate are constants.
    t = np.zeros_like(x)
    t[:,:,:K] = time
    d = np.full_like(t, p['drive_bias'])
    db,g,r,da,q = forward.coefficients(d,t,CFG)
    f32(x,t,db,g,r,da,q)
    b,a = F(CFG.initial_boundary),F(CFG.initial_ready)
    for j in range(t.shape[1]):
        b,a = db[:,j]*b+g[:,j]*a+r[:,j],da[:,j]*a+q[:,j]
    out = padded(p['out'].T).T.copy()
    gated = F(6)*(b-F(.375))*F(.5)
    y = x[:,-1]+F(CFG.effective_residual_scale)*(gated@out.T+p['bias'])
    f32(a,b,gated,y)
    return y


def read32(y,p,n):
    b = F(.375)+(y@p['V'])/F(mm.SCALE)
    v = b[:,:7*(n-1)].reshape(len(y),n-1,7)
    d = F(-4/3)*np.log((v-F(.1875))/F(.3125))-F((n-1)*CFG.dt_min)
    prob = (d-F(.05))/F(.95)
    check(prob.min()>0 and prob.max()<1, 'inverse domain')
    t = logit(prob)
    contrast = t[:,:,:6]-t[:,:,6:]
    check(contrast[:,:,-1].min()>0, 'reference')
    unit = (F(.5)+contrast[:,:,:5]/(F(2)*contrast[:,:,-1:]))*cm.LEVELS.astype('<f4')
    now = (y@p['decoder'][:14].T)*F(32)
    f32(y,b,v,d,prob,t,contrast,unit,now)
    return unit, now


def score(unit, now, truth):
    # Only the evaluator sees the message symbols.
    prior = np.stack([sum(truth[:,:-1,k].astype('<i8')*32**(len(g)-1-i)
                          for i,k in enumerate(g)) for g in cm.GROUPS],axis=-1)
    before = np.rint(unit).astype('<i8')
    last = np.rint(now).astype('<i8')
    bad = (before!=prior).any((1,2))
    fail = (last!=truth[:,-1]).any(1)
    return dict(n=len(unit), exact=cm.count(~(bad|fail)), prior_fail=cm.count(bad),
                current_fail=cm.count(fail), changed_packed_words=cm.count(before!=prior),
                rejected_words=cm.count((before < 0)|(before>=cm.LEVELS)),
                peak_prior_bin_error=cm.peak(unit-prior),
                peak_current_bin_error=cm.peak(now-truth[:,-1]),
                predictions_sha256=cm.sha(np.column_stack((before.reshape(len(unit),-1),last))))


def numerical_error(t, ref):
    # Reference is FP64 dot on exactly the same rounded normalized input.
    def active(w):
        return np.stack([w[:,i,7*i:7*i+7] for i in range(w.shape[1]-1)],axis=1)
    err = active(t).astype(float)-active(ref)
    diff = err[:,:,:6]-err[:,:,6:]
    return dict(peak_active=cm.peak(err), peak_active_difference=cm.peak(diff),
                rms_active_difference=float(np.sqrt(np.mean(diff**2))))


def hia(engine, time, x, p):
    start = engine.calls
    state = None
    fixes = 0
    for j in range(time.shape[1]):
        state, correction = cm.native(engine,time[:,j].astype('<f8'),state)
        fixes += correction
    y = mm.emit(state,x[:,-1],p)
    _, units, now = mm.read(y,p,x.shape[1])
    return units, now, state[0][:,0], engine.calls-start, fixes


def evaluate(engine,x,truth,p,split,dense_reference=False,stress=False):
    n = x.shape[1]
    u = cm.normalized(x)
    f32(u)
    original = project(u,padded(p['time']),'full')
    separated = project(u,padded(split),'split')
    # This scheduling control can change numerical behavior on some BLASes.
    thin = project(u,p['time'],'thin')
    ref = u.astype('<f8')@p['time'].astype('<f8').T
    out = dict(symbols_sha256=cm.sha(truth), hidden_sha256=cm.sha(x))
    for name,t in [('original',original),('split',separated),('thin',thin)]:
        y = terminal(x,t,p)
        if dense_reference and name=='original':
            # Verify the zero drive/gate matrices and last-output simplification.
            check(np.array_equal(y,mm.dense(x,p,False)), 'legacy operation order')
        out[name+'_pure32'] = score(*read32(y,p,n),truth)
        _,unit,now = mm.read(y,p,n)
        out[name+'_old_reader'] = score(unit,now,truth)
        out[name+'_time_error'] = numerical_error(t,ref)
    old_time = cm.normalized(x.astype('<f8')) @ p['time'].T
    base = None
    for name,t in [('reference_hia',old_time),('split_time_hia',separated)]:
        unit,now,b,calls,fixes = hia(engine,t,x,p)
        if base is None:
            base = b
        out[name] = dict(**score(unit,now,truth),q38_calls=calls,ready_complement_adjustments=fixes,
                         changed_boundary_words=cm.count(b!=base))
    if stress:
        # Same absolute perturbation either shared by all seven timing logits
        # or private to the first content row. No symbol information is used.
        for name in ('common', 'first_only'):
            t = separated.copy()
            if name == 'common':
                t += SHOCK
            else:
                t[:,:,::7] += SHOCK
            out[name+'_perturbation'] = score(*read32(terminal(x,t,p),p,n),truth)
    return out


def main(args):
    check(not args.out.exists() and not args.patch.exists(), 'fresh output paths required')
    engine = h.CarryNative()
    x, _, u, symbols, identity = mm.events(args.stem)
    with tempfile.TemporaryDirectory(prefix='stable_clock_') as folder:
        original = Path(folder)/'original.npz'
        p = mm.compile_patch(x,u,original)
        check(forge.sha(original)==PREVIOUS, 'different original memory patch')
    split, proof = compile_split(p,args.patch)
    print('verified split',proof,flush=True)
    dev_rng, old_rng = np.random.default_rng(mm.SEED+1), np.random.default_rng(mm.SEED+2)
    results = {}
    for n in (3,4):
        _, dev = mm.table(n,dev_rng)
        hold = old_rng.integers(32+mm.W,32+2*mm.W,size=(mm.W,n))
        phase = np.asarray(list(range(n-1))+[3])[None,:]
        for name,ids in [('development',dev),('previous_holdout',hold)]:
            rows = evaluate(engine,x[phase,ids],symbols[ids],p,split,dense_reference=True)
            results[f'{n}_{name}'] = rows
            print(n,name,rows['original_old_reader']['exact'],rows['split_pure32']['exact'],flush=True)
    # The fresh challenge is generated only after the static patch has been
    # written, the previous runs repeated and the above methods fixed.
    for n,(hidden,expected) in new_sequences(args.stem,u,symbols).items():
        rows = evaluate(engine,hidden,expected,p,split,stress=True)
        results[f'{n}_fresh'] = rows
        print(n,'fresh',rows['original_pure32']['exact'],rows['split_pure32']['exact'],flush=True)
    data = dict(parent=cm.PARENT, source_patch=PREVIOUS, body=identity, decomposition=proof,
                fresh_seed=SEED, fresh_independent_event_vectors=1792, shock=float(SHOCK),
                numpy=np.__version__,q38_elf=h.ELF, q38_source=h.ASSEMBLY,
                total_native_calls=engine.calls, evaluations=results)
    with args.out.open('x') as f:
        json.dump(data,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('stem','patch','out'):
        parser.add_argument('--'+key,type=Path,required=True)
    main(parser.parse_args())
