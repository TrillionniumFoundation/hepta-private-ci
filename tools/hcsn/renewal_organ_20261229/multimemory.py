"""Three- and four-event terminal readout. Synthetic only. No prior-frame side port.

Use the same 0.1B, compact_memory.py and HIA Q38 environment as compact_memory.
Only layer 23 is recurrent across events. The 21-row version has three clocks
inside the 32-dimensional input. The six-row control has no dedicated clock.
"""
import argparse
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import json
import numpy as np
from scipy.linalg import hadamard
from scipy.special import logit
import compact_memory as cm
import forge
import batched
import forward
import hia_q38 as h

Q, S, CFG, check = cm.Q, cm.S, cm.CFG, cm.check
K, PHASE_GAIN, SCALE = 21, 24., 1024.
SEED = 941731
W = 256


def capacity():
    # Odd alternating sums strictly underestimate exp(-s) for s in {1,3/2}.
    def lower(s):
        return sum((-s)**i/F(factorial(i)) for i in range(14))
    w = F(13,16) - F(7,16)*lower(F(3,2)) - F(3,8)*lower(F(1))
    eps = F(1,Q)+F(6,S)
    width = w+6*eps
    cap = F(577,1000)
    check(width < cap and F(3*469,2474)+F(6*2944,11133) < 3, 'comparison')
    n = int(cap*Q)+1
    check(n**6 < 2**140 <= n**7, 'state count')
    return dict(continuous_diameter_rational_upper=str(w), with_rounding_upper=str(width),
                strict_bound=str(cap), q24_levels_per_lane=n, six_lane_cardinality=str(n**6),
                required_three_event_prefixes=str(2**140),
                uniform_three_event_success_upper=n**6/2**140,
                min_three_event_lanes=7, min_four_event_lanes=9)


def events(folder):
    # Each event/clock pair is unique in this table. Reuse only memoryless
    # prefix computation to exhaustively assemble the Cartesian products.
    manifest = folder/'manifest.json'
    check(forge.sha(manifest) == cm.PARENT, 'parent')
    m = json.loads(manifest.read_text())
    check(m['source'] == forge.pin(), 'source')
    used = set()
    def take(key):
        file = folder/(key+'.npy')
        check(forge.sha(file) == m['tensors'][key]['sha256'], key)
        used.add(key)
        return np.load(file, allow_pickle=False)
    rng = np.random.default_rng(SEED)
    symbols = np.vstack((np.repeat(np.arange(32, dtype='u1')[:, None], 14, axis=1),
                         rng.integers(32, size=(2*W,14), dtype='u1')))
    k = len(symbols)
    raw = np.ones((4, k, 32), dtype='<f4')
    raw[:, :, :14] = symbols/32
    raw[:, :, 29:] = -1
    for j in range(3):
        raw[j, :, 29+j] = 0
    # Separate unclocked six-row control exactly matches compact_memory inputs.
    ctrl = np.ones((32, 32), dtype='<f4')
    ctrl[:, :14] = symbols[:32]/32
    ev = np.vstack((raw.reshape(-1, 32), ctrl)).reshape(-1, 2, 32)
    u = take('input_projection.weight')
    x = batched.linear(ev, u, take('input_projection.bias'))
    for i in range(23):
        w = {s+'.'+t:take(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
             for t in ('weight','bias')}
        for j in range(0, len(x), 256):
            x[j:j+256] = cm.reset_layer(x[j:j+256], w)
    check(len(used) == 186 and np.isfinite(x).all(), 'reset body')
    z = x.reshape(-1, 1024)
    info = dict(seed=SEED, symbols_sha256=cm.sha(symbols), unique_amplitudes=k,
                phase_rows=4, body_event_rows=int(len(z)), body_tensors=len(used),
                frozen_output_sha256=cm.sha(z), prefix_resets=23)
    return z[:-32].reshape(4,k,1024), z[-32:], u, symbols, info


def six_control(ctrl, u, engine):
    # Regenerate only the six timing rows from the compact_memory rule.
    d = u.T.astype('<f8')/16
    c = d[14:].mean(0)
    c /= c@ctrl[0]
    code = np.array([sum(d[j]/32**i for i,j in enumerate(g)) for g in cm.GROUPS])
    wt = (cm.GAIN*np.vstack((code - (code@ctrl[0])[:,None]*c-.5*c,.5*c))).astype('<f4')
    times = cm.normalized(ctrl.astype('<f8'))@wt.T
    i, j = np.indices((32,32)).reshape(2, -1)
    start = engine.calls
    current = None
    for idx in [i, j, 11+0*i]:
        current, _ = cm.native(engine, times[idx], current)
    b = current[0][:,0].reshape(32,32,6)
    r = current[1][:,0].reshape(32,32,6)
    one, two = np.triu_indices(32,k=1)
    equal = (b[one,two] == b[two,one]).all(1)
    check(equal.any(), 'expected an order collision')
    k = np.flatnonzero(equal)[0]
    a, z = int(one[k]), int(two[k])
    return dict(native_calls=engine.calls-start, unordered_pairs=len(one),
                exact_terminal_collisions=cm.count(equal),
                different_terminal_words=cm.count(~equal), max_difference_q24=cm.peak(b-b.transpose(1,0,2)),
                row_weights_sha256=cm.sha(wt), witness=[[a,z,11],[z,a,11]],
                identical_visible_boundary=b[a,z].tolist(),
                hidden_carry_identical=bool(np.array_equal(r[a,z],r[z,a])))


def compile_patch(x, u, path):
    d = u.T.astype('<f8')/16
    code = np.array([sum(d[j]/32**i for i,j in enumerate(g)) for g in cm.GROUPS])
    h0 = hadamard(32)[:,1:K+1]
    v = np.tile(np.vstack((h0,h0[::-1])),(16,1)).astype('<f8')/32
    check(np.array_equal(v.T@v, np.eye(K)) and not cm.count(d@v), 'geometry')
    rows = []
    for j in range(3):
        anchor = x[j,0].astype('<f8')
        c = d[14:29].mean(0)
        c /= c@anchor
        q = code-(code@anchor)[:,None]*c
        phase = PHASE_GAIN*d[29+j]
        # The last row records the phase offset, which is subtracted after
        # inversion. A common phase shift cannot corrupt the RMS ratio.
        rows.extend(cm.GAIN*np.vstack((q-.5*c,.5*c,np.zeros_like(c)))+phase)
    out = SCALE/(3*CFG.effective_residual_scale)*v
    bias = -v@(v.T@x[3,0])/CFG.effective_residual_scale
    arrays = dict(time=np.array(rows), V=v, decoder=d, out=out, bias=bias,
                  drive_bias=np.array(-64.), gate_bias=np.array(0.))
    with path.open('xb') as f:
        np.savez_compressed(f, parent=np.array(cm.PARENT),
                            **{k:a.astype('<f4') for k,a in arrays.items()})
    with np.load(path,allow_pickle=False) as f:
        check(f['parent'].item() == cm.PARENT, 'patch identity')
        check(all(np.array_equal(f[k],a.astype('<f4')) for k,a in arrays.items()), 'patch')
        return {k:f[k] for k in arrays}


def dense(x, p, promoted):
    w = {s+'.weight':np.zeros((1024,1024),dtype='<f4') for s in ('drive','time','gate','out')}
    w.update({s+'.bias':np.zeros(1024,dtype='<f4') for s in ('drive','time','gate','out')})
    w['drive.bias'][:] = p['drive_bias']
    w['gate.bias'][:] = p['gate_bias']
    w['time.weight'][:K] = p['time']
    w['out.weight'][:,:K] = p['out']
    w['out.bias'][:] = p['bias']
    # Despite its name, the upstream function iterates over x.shape[1].
    # The controlled host alternative changes only the time accumulation.
    u = cm.normalized(x)
    def linear(z, name):
        return z @ w[name+'.weight'].T + w[name+'.bias']
    t = np.zeros_like(x)
    if promoted:
        t[:,:,:K] = (u.astype('<f8') @ p['time'].T.astype('<f8')).astype('<f4')
    else:
        t = linear(u, 'time')
    db,g,rb,da,ra = forward.coefficients(linear(u,'drive'), t, CFG)
    b,a = CFG.initial_boundary, CFG.initial_ready
    trace = np.empty_like(x)
    for j in range(x.shape[1]):
        b,a = db[:,j]*b + g[:,j]*a + rb[:,j], da[:,j]*a + ra[:,j]
        trace[:,j] = 6*(b-.375)
    out = x + CFG.effective_residual_scale*linear(trace*forward.expit(linear(u,'gate')), 'out')
    if not promoted:
        check(np.array_equal(out, forward.step_pair(x,w,CFG)), 'host execution order')
    return out[:,-1]


def emit(state, last, p):
    b = state[0][:,0]/Q
    return last.astype('<f8')+CFG.effective_residual_scale*((3*(b-.375))@p['out'].T+p['bias'])


def read(y, p, length):
    # Sole runtime observation is y_T. Length is fixed by the protocol.
    y = y.astype('<f8')
    b = .375 + (y@p['V'])/SCALE
    active = b[:,:7*(length-1)].reshape(len(y),length-1,7)
    t = cm.inverse(active, (length-1)*CFG.dt_min)
    effective = t[:,:,:6]-t[:,:,6:]
    check(effective[:,:,-1].min()>0, 'reference')
    units = (.5+effective[:,:,:5]/(2*effective[:,:,-1:]))*cm.LEVELS
    current = (y@p['decoder'][:14].T)*32
    codes = np.rint(units).astype('<i8')
    check(not cm.count((codes<0)|(codes>=cm.LEVELS)), 'code domain')
    sym = np.empty((len(y), length, 14), dtype='<i8')
    for j,g in enumerate(cm.GROUPS):
        for i,k in enumerate(g):
            sym[:,:-1,k] = (codes[:,:,j]//32**(len(g)-1-i))%32
    sym[:,-1] = np.rint(current).astype('<i8')
    return sym, units, current


def qrun(engine, times, ids, phases, donor=None):
    state = None
    for t, j in enumerate(phases):
        state, _ = cm.native(engine, times[j,ids[:,t]], state)
        if donor is not None and t == 0:
            other, _ = cm.native(engine, times[j, donor])
            # Only the seven boundary words and their seven carry words move.
            # Ready, remaining rows, all inputs and the final reader stay put.
            for a,b in zip(state,other):
                a[:,0,:7] = b[:,0,:7]
    return state


def table(length, rng):
    prefix = np.indices((32,)*(length-1)).reshape(length-1,-1).T
    constant = np.column_stack((prefix,np.full(len(prefix),11)))
    random = rng.integers(32,32+W,size=(W,length))
    return constant, random


def check_group(engine, x, times, symbols, p, ids, backend):
    length = ids.shape[1]
    phases = list(range(length-1))+[3]
    ok, worst, current, n = 0, 0., 0., 0
    visible = []
    start = engine.calls
    for j in range(0,len(ids),512):
        idx = ids[j:j+512]
        if backend != 'native':
            y = dense(x[np.asarray(phases)[None,:],idx],p,backend == 'time64')
        else:
            state = qrun(engine, times, idx, phases)
            visible.append(state[0][:,0].copy())
            y = emit(state, x[3,idx[:,-1]], p)
        recovered, units, now = read(y,p,length)
        expected = symbols[idx]
        gold = np.stack([sum(expected[:,:-1,k].astype('<i8')*32**(len(g)-1-i)
                             for i,k in enumerate(g)) for g in cm.GROUPS],axis=-1)
        err = cm.peak(units-gold)
        curr = cm.peak(now-expected[:,-1])
        ok += cm.count((recovered == expected).all((1,2)))
        worst, current = max(worst,err), max(current,curr)
        n += len(idx)
    if backend != 'fp32':
        check(ok == n, 'input recovery')
    return dict(cases=n, exact=ok, prior_max_bin_error=worst, current_max_bin_error=current,
                native_calls=engine.calls-start,
                unique_boundary_vectors=int(len(np.unique(np.vstack(visible),axis=0))) if visible else None)


def interventions(engine, x, times, symbols, p):
    # Exhaust all equal-amplitude ordered pairs. Final frame is independent.
    i,j = np.indices((32,32)).reshape(2,-1)
    ids = np.column_stack((i,j,11+0*i))
    start = engine.calls
    def run(phases, donor=None):
        state = qrun(engine,times,ids,phases,donor)
        y = emit(state, x[3,ids[:,-1]], p)
        return read(y,p,3)[0], state
    base, state = run([0,1,3])
    reverse, _ = run([1,0,3])
    donor = (i+1)%32
    swapped, _ = run([0,1,3], donor)
    check(np.array_equal(base,symbols[ids]), 'original')
    check(np.array_equal(reverse,base[:,[1,0,2]]), 'clock order')
    check(np.array_equal(swapped[:,0], symbols[donor]) and
          np.array_equal(swapped[:,1:],base[:,1:]), 'donor isolation')
    off = qrun(engine,times,ids,[3,3,3])
    n = len(np.unique(off[0][:,0],axis=0))
    check(n == 1, 'off clock leak')
    return dict(cases=len(ids), original_distinct=len(np.unique(state[0][:,0],axis=0)),
                switched_clock_reverses=cm.count((reverse==base[:,[1,0,2]]).all((1,2))),
                switched_clock_changes=cm.count((reverse != base).any((1,2))),
                changed_first_after_boundary_swap=cm.count((swapped[:,0]!=base[:,0]).any(1)),
                same_suffix_after_boundary_swap=cm.count((swapped[:,1:]==base[:,1:]).all((1,2))),
                all_clocks_off_distinct=n,native_calls=engine.calls-start)


def main(args):
    check(not args.patch.exists() and not args.out.exists(), 'choose fresh output names')
    engine = h.CarryNative()
    x, ctrl, u, symbols, identity = events(args.stem)
    six = six_control(ctrl,u,engine)
    print('six-row collision count',six['exact_terminal_collisions'],flush=True)
    p = compile_patch(x,u,args.patch)
    times = cm.normalized(x.astype('<f8'))@p['time'].T
    mask = np.arange(K)[None,:]//7 == np.arange(4)[:,None]
    active = times.transpose(0,2,1)[mask]
    dormant = times.transpose(0,2,1)[~mask]
    c, _ = cm.coeff(dormant)
    check(np.unique(c.reshape(5,-1),axis=1).shape[1]==1, 'inactive coefficients varied')
    rng = np.random.default_rng(SEED+1)
    fresh_rng = np.random.default_rng(SEED+2)
    results = {}
    for length in [3,4]:
        equal, random = table(length,rng)
        report = {}
        fresh = fresh_rng.integers(32+W,32+2*W,size=(W,length))
        check(not np.intersect1d(random, fresh).size, 'event overlap')
        for backend in ['fp32', 'time64', 'native']:
            report[backend+'_development'] = check_group(engine,x,times,symbols,p,random,backend)
            report[backend+'_unseen'] = check_group(engine,x,times,symbols,p,fresh,backend)
        report['native_constant_grid'] = check_group(engine,x,times,symbols,p,equal,'native')
        results[str(length)] = report
        print(length,report,flush=True)
    controls = interventions(engine,x,times,symbols,p)
    receipt = dict(capacity=capacity(),parent=cm.PARENT, q38_elf=h.ELF, q38_source=h.ASSEMBLY,
                   identity=identity, six_lane_control=six, interventions=controls,
                   patch=dict(sha256=forge.sha(args.patch),bytes=args.patch.stat().st_size,
                              width=1024,rows=K,grouping=cm.GROUPS,output_scale=SCALE,
                              phase_gain=PHASE_GAIN,active_range=[float(active.min()),float(active.max())],
                              dormant_range=[float(dormant.min()),float(dormant.max())],
                              dormant_coefficient_words=c[:,0,0].tolist()),
                   replay=results,total_native_calls=engine.calls)
    with args.out.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    a = argparse.ArgumentParser()
    for name in ('stem','patch','out'):
        a.add_argument('--'+name,type=Path,required=True)
    main(a.parse_args())
