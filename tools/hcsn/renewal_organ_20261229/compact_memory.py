"""Six boundary states in the 0.1B HCSN last layer. No first-frame readout.

Every earlier layer is evaluated from its original initial condition for EACH
event. Only layer 23 carries state. The 70-bit variant is a lossy state codec,
not a bit-exact reproduction of the native trajectory.
"""
import argparse
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from scipy.linalg import hadamard
from scipy.special import expit, logit
import batched
import forge
import forward
import hia_q38 as h
from tools.hcsn.renewal_organ_20261229 import hia_joint as joint

Q, S = h.Q, h.S
PARENT = 'c1b046e0e54098d90faaac554495f862fdfc2db80376043949ce4efcf6a06caf'
SEED = 290163
GAIN, SCALE = 1.5, 512.
GROUPS = ((8, 0, 1), (9, 2, 3), (10, 4, 5), (11, 6, 7), (12, 13))
WIDTHS = tuple(5*len(g) for g in GROUPS)
LEVELS = 2**np.array(WIDTHS)
CFG = forge.program.config_for('0.1B')


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(x):
    return sha256(x.tobytes()).hexdigest()


def peak(x):
    return float(np.abs(x).max())


def count(x):
    return int(np.count_nonzero(x))


def protocol():
    # The first row is a zero-symbol calibration input, excluded from evaluation.
    rng = np.random.default_rng(SEED)
    s = np.zeros((3073, 2, 14), dtype='u1')
    s[1:1025, 0] = np.repeat(np.arange(32), 32)[:, None]
    s[1:1025, 1] = np.tile(np.arange(32), 32)[:, None]
    s[1025:] = rng.integers(32, size=s[1025:].shape, dtype='u1')
    x = np.ones((len(s), 2, 32), dtype='<f4')
    x[:, :, :14] = s/32
    return x, s[1:]


def normalized(x):
    return x/np.sqrt(np.mean(x*x, axis=-1, keepdims=True)+CFG.rms_eps)


def reset_layer(x, w):
    # Evaluate every event in parallel as a first event from the genuine b,a.
    def dense(z, key):
        return batched.linear(z, w[key+'.weight'], w[key+'.bias'])
    u = normalized(x)
    db, g, rb, _, _ = forward.coefficients(dense(u, 'drive'), dense(u, 'time'), CFG)
    b = db*CFG.initial_boundary + g*CFG.initial_ready + rb
    return x + CFG.effective_residual_scale*dense(6*(b-.375)*expit(dense(u, 'gate')), 'out')


def body(folder, events):
    manifest = folder/'manifest.json'
    check(forge.sha(manifest) == PARENT, 'parent identity')
    m = json.loads(manifest.read_text())
    check(m['source'] == forge.pin() and m['preset'] == '0.1B', 'parent source')
    used = set()
    def take(name):
        path = folder/(name+'.npy')
        check(forge.sha(path) == m['tensors'][name]['sha256'], name)
        v = np.load(path, allow_pickle=False)
        check(v.dtype == '<f4' and np.isfinite(v).all(), name)
        used.add(name)
        return v
    u = take('input_projection.weight')
    x = batched.linear(events, u, take('input_projection.bias'))
    for i in range(23):
        w = {s+'.'+t:take(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
             for t in ('weight','bias')}
        # A literal identical-event step_pair is an independent reset reference.
        for t in range(2):
            probe = x[:8, t:t+1].repeat(2, axis=1)
            test = reset_layer(probe, w)
            ref = batched.layer(probe, w, CFG)
            check(np.array_equal(test[:, 0], ref[:, 0]) and
                  np.array_equal(test[:, 0], test[:, 1]), 'reset semantics')
        for j in range(0, len(x), 256):
            x[j:j+256] = reset_layer(x[j:j+256], w)
        if i in (0, 10, 22):
            print('reset body', i+1, flush=True)
    check(len(used) == 186 and np.array_equal(x[0, 0], x[0, 1]), 'body coverage')
    cases = x[1:1025].reshape(32, 32, 2, 1024)
    check((cases[:, :, 1] == cases[:1, :, 1]).all(), 'prior event leaked')
    check((cases[:, :, 0] == cases[:, :1, 0]).all(), 'future event leaked')
    return x, u, dict(tensors=len(used), coefficients=sum(m['tensors'][k]['count'] for k in used),
                      state_sha256=sha(x), reset_layers=23, repeated_second_frames=1024)


def compile_rows(u, anchor, path):
    d = u.T.astype('<f8')/16.
    h0 = hadamard(32)[:, [8, 10, 12, 14, 15, 16]]
    v = np.tile(np.vstack((h0, h0[::-1])), (16, 1)).astype('<f8')/32
    check(np.array_equal(v.T@v, np.eye(6)) and not count(d@v), 'readout geometry')
    # All 18 non-message slots contain the constant one at both events.
    ref = d[14:].mean(0)
    ref /= ref@anchor
    code = np.array([sum(d[j]/32**i for i, j in enumerate(group)) for group in GROUPS])
    corrected = code - (code@anchor)[:, None]*ref
    wtime = GAIN*np.vstack((corrected - .5*ref, .5*ref))
    wout = SCALE/(3*CFG.effective_residual_scale)*v
    bias = -v@(v.T@anchor)/CFG.effective_residual_scale
    parts = dict(decoder=d, V=v, time=wtime, out=wout, bias=bias,
                 drive_bias=np.array(-64.), gate_bias=np.array(0.))
    with path.open('xb') as f:
        np.savez_compressed(f, parent=np.array(PARENT), **{k:a.astype('<f4') for k,a in parts.items()})
    with np.load(path, allow_pickle=False) as z:
        check(z['parent'].item() == PARENT, 'patch parent')
        data = {k:z[k] for k in parts}
    check(all(np.array_equal(data[k], parts[k].astype('<f4')) for k in parts), 'patch contents')
    return data


def dense_last(x, parts):
    # Replaces every parameter of block 23. 1018 rows have no outgoing edges.
    w = {k+'.weight':np.zeros((1024, 1024), dtype='<f4')
         for k in ('drive', 'time', 'gate', 'out')}
    w.update({k+'.bias':np.zeros(1024, dtype='<f4') for k in ('drive','time','gate','out')})
    w['drive.bias'][:] = parts['drive_bias']
    w['gate.bias'][:] = parts['gate_bias']
    w['time.weight'][:6] = parts['time']
    w['out.weight'][:, :6] = parts['out']
    w['out.bias'][:] = parts['bias']
    y = np.empty_like(x[:, 1, :])
    for j in range(0, len(x), 256):
        sl = slice(j, j+256)
        y[sl] = batched.layer(x[sl], w, CFG)[:, 1]
    return y


def coeff(t):
    raw = np.stack(forward.coefficients(np.full_like(t, -64.), t, CFG))
    check(np.isfinite(raw).all() and raw.min() >= 0 and raw.max() <= 1, 'coefficient range')
    c = np.rint(raw*S).astype('<i8')
    check(not c[1].any(), 'ready still affects boundary')
    # At this drive, lambda=.5 in binary64. The ready row should sum to 1.
    # Enforce the exact complement for the unused ready update if necessary.
    fix = S-c[3]-c[4]
    check(peak(fix) <= 1, 'ready quantization')
    c[4] += fix
    return c, count(fix)


def init(shape):
    u = np.full((shape[0], 2, shape[1]), Q//2, dtype='<i8')
    return u, np.zeros_like(u)


def native(engine, t, prev=None):
    c, n = coeff(t)
    result = joint.native_step(engine, c, *(prev if prev is not None else init(t.shape)))
    return result, n


def inverse(b, dt2):
    dt1 = -4/3*np.log((b-.1875)/.3125)-dt2
    p = (dt1-CFG.dt_min)/(CFG.dt_max-CFG.dt_min)
    check(np.isfinite(p).all() and p.min() > 0 and p.max() < 1, 'inverse domain')
    return logit(p)


def code_units(t):
    check(t[:, -1].min() > 0, 'reference')
    return (.5 + t[:, :-1]/(2*t[:, -1:]))*LEVELS


def read(y, parts):
    # This function receives the second output only. It sees no b1, a1, x1
    # or packed state. Remove the rank-six component before recomputing dt2.
    y = y.astype('<f8')
    v = parts['V']
    tail = y@v
    b = .375 + tail/SCALE
    t2 = normalized(y - tail@v.T)@parts['time'].T
    dt2 = CFG.dt_min+(CFG.dt_max-CFG.dt_min)*expit(t2)
    previous = code_units(inverse(b, dt2))
    current = (y@parts['decoder'][:14].T)*32
    return previous, current, t2


def pack(data, widths):
    check(data.shape[1] == len(widths) and (data >= 0).all()
          and (data < (2**np.asarray(widths))).all(), 'packet overflow')
    nbytes = (sum(widths)+7)//8
    output = bytearray()
    for row in data.tolist():
        value = 0
        for word, width in zip(row, widths):
            value = (value << width)|word
        output.extend(value.to_bytes(nbytes, 'little'))
    return bytes(output)


def unpack(data, widths):
    nbytes = (sum(widths)+7)//8
    check(len(data)%nbytes == 0, 'packet length')
    a = np.empty((len(data)//nbytes, len(widths)), dtype='<i8')
    for i in range(len(a)):
        x = int.from_bytes(data[i*nbytes:(i+1)*nbytes], 'little')
        for j in reversed(range(len(widths))):
            a[i,j] = x & ((1 << widths[j])-1)
            x >>= widths[j]
        check(x == 0, 'nonzero pad')
    return a


def encode_state(first, mode):
    b, carry = [a[:, 0] for a in first]
    if mode == 'exact':
        check(not count(carry % (Q//2)), 'first carry lattice')
        words = (b-Q//4)*2**15+carry//(Q//2)
        widths = (37,)*6
    elif mode.startswith('q'):
        p = int(mode[1:])
        words = np.rint((b-Q//4)/2**(24-p)).astype('<i8')
        widths = (p-2,)*6
    else:
        # A lossy log-time vector quantizer. Neither raw event participates.
        words = np.rint(code_units(inverse(b/Q, 0))).astype('<i8')
        widths = WIDTHS
        if mode == 'codec69':
            words[:, -1] //= 2
            widths = widths[:-1]+(widths[-1]-1,)
    return pack(words, widths), widths


def decode_state(engine, packet, widths, mode):
    words = unpack(packet, widths)
    if mode.startswith('codec'):
        if mode == 'codec69':
            words[:, -1] *= 2
        # Pick a canonical common scale. Re-enter the true recurrence from
        # its initial state, then hand the result to event 2, not to the reader.
        time = np.column_stack((2*words/LEVELS-1., np.ones(len(words))))
        return native(engine, time)
    state = np.zeros((len(words), 2, 6), dtype='<i8')
    residual = np.zeros_like(state)
    if mode == 'exact':
        state[:, 0] = words//2**15 + Q//4
        residual[:, 0] = (words % 2**15)*(Q//2)
    else:
        state[:, 0] = words*2**(24-int(mode[1:])) + Q//4
    return (state, residual), 0


def assess(y, parts, s, real_t2):
    codes, current, t2 = read(y, parts)
    gold = np.array([sum(s[:, 0, j].astype('<i8')*32**(len(g)-1-i)
                         for i,j in enumerate(g)) for g in GROUPS]).T
    code = np.rint(codes).astype('<i8')
    prev = np.zeros_like(s[:, 0], dtype='<i8')
    for j, group in enumerate(GROUPS):
        for i, idx in enumerate(group):
            prev[:, idx] = (code[:, j]//32**(len(group)-1-i))%32
    bad = (code != gold).any(1)
    bad_now = (np.rint(current) != s[:, 1]).any(1)
    return dict(prior_exact=int(len(s)-count(bad)), current_exact=int(len(s)-count(bad_now)),
                both_exact=int(len(s)-count(bad|bad_now)), prior_wrong_symbols=count(prev != s[:, 0]),
                prior_out_of_domain=count((code < 0)|(code >= LEVELS)),
                prior_wrong_constant_pairs=count(bad[:1024]), prior_wrong_random=count(bad[1024:]),
                peak_bin_error=peak(codes-gold), per_group_peak=np.max(abs(codes-gold),axis=0).tolist(),
                current_peak_bin_error=peak(current-s[:, 1]), t2_recompute_error=peak(t2-real_t2),
                prediction_sha256=sha(np.column_stack((code, np.rint(current).astype('<i8')))))


def exhaustive(engine):
    # Independent scalar coverage. Three fixed RMS values and three fixed t2
    # stress values, all 32^3 levels. The 32^2 grid is every 32nd row.
    k = np.arange(32768)[:, None]
    rms = np.repeat([.5, .625, .75], 3)[None, :]
    t2 = np.tile([-1.5, 0., 1.5], 3)[None, :]
    start = engine.calls
    t = GAIN*(k/32768-.5)/rms
    prev, n1 = native(engine, t)
    state, n2 = native(engine, np.broadcast_to(t2, t.shape), prev)
    ref, n3 = native(engine, .5*GAIN/rms)
    ref2, n4 = native(engine, t2, ref)
    delta = -np.diff(state[0][:, 0], axis=0)
    delta_pair = -np.diff(state[0][::32, 0], axis=0)
    check(delta.min() > 0, 'collapsed levels')
    dt2 = .05 + .95*expit(t2)
    recovered = inverse(state[0][:, 0]/Q, dt2)
    recovered_ref = inverse(ref2[0][:, 0]/Q, dt2)
    code = (.5+recovered/(2*recovered_ref))*32768
    check(peak(code-k) < .5, 'amplitude replay')
    lower = .3125*np.exp(-1.5)*.75*.95*expit(-1.5)*expit(1.5)*GAIN/.75
    return dict(levels=32768, rms=rms.ravel().tolist(), time2=t2.ravel().tolist(),
                native_calls=engine.calls-start, second_words=int(delta.size+t.shape[1]),
                min_gap_q24=int(delta.min()), min_gap_q24_each_case=delta.min(0).tolist(),
                pair_min_gap_q24=int(delta_pair.min()), peak_bin_error=peak(code-k),
                ideal_derivative_lower=float(lower),
                ideal_gap_lower_q24=float(lower*Q/32768),
                ready_complement_adjustments=n1+n2+n3+n4)


def evaluate(x, u, s, patch, engine):
    parts = compile_rows(u, x[0, 0].astype('<f8'), patch)
    x = x[1:]
    t = normalized(x.astype('<f8'))@parts['time'].T
    print('running full FP32 layer 23', flush=True)
    results = {'dense_fp32':assess(dense_last(x, parts), parts, s, t[:, 1])}
    start = engine.calls
    first, n1 = native(engine, t[:, 0])
    second, n2 = native(engine, t[:, 1], first)
    fixes = n1+n2
    def emit(second):
        b = second[0][:, 0]/Q
        return x[:, 1].astype('<f8') + CFG.effective_residual_scale*(
            (3*(b-.375))@parts['out'].T+parts['bias'])
    results['full_q38'] = assess(emit(second), parts, s, t[:, 1])
    for mode in ['exact', 'q24', 'q21', 'q20', 'q19', 'codec70', 'codec69', 'reset', 'shuffle']:
        before = engine.calls
        kind = mode if mode not in ('reset', 'shuffle') else 'codec70'
        packet, widths = encode_state(first, kind)
        if mode == 'reset':
            packet = bytes(len(packet))
        elif mode == 'shuffle':
            packet = packet[9:]+packet[:9]
        prior, n0 = decode_state(engine, packet, widths, kind)
        actual, n = native(engine, t[:, 1], prior)
        fixes += n+n0
        if mode == 'exact':
            check(all(np.array_equal(a[:,0], b[:,0]) for a,b in zip(second,actual)),
                  'b or residual changed')
        r = assess(emit(actual), parts, s, t[:, 1])
        r.update(bits=sum(widths), padded_bytes=len(packet)//len(s),
                 packet_sha256=sha256(packet).hexdigest(),
                 first_boundary_words_changed=count(prior[0][:,0] != first[0][:,0]),
                 second_boundary_words_changed=count(actual[0][:,0] != second[0][:,0]),
                 native_calls_after_first=engine.calls-before)
        results[mode] = r
        print(mode, r['both_exact'], r['peak_bin_error'], flush=True)
    rms = np.sqrt((x.astype(float)**2).mean(-1)+CFG.rms_eps)
    check(all(results[k]['both_exact'] == len(s) for k in
              ['dense_fp32','full_q38','exact','codec70']), 'message mismatch')
    return dict(cases=len(s), constant_pairs=1024, random_pairs=len(s)-1024, seed=SEED,
                groups=GROUPS, group_widths=WIDTHS, time_gain=GAIN, output_scale=SCALE,
                input_constants=18, active_boundary_count=6, amplitude_sha256=sha(s),
                rms_range=[float(rms.min()), float(rms.max())],
                time_range=[float(t.min()), float(t.max())],
                active_input_times=sha(t), patch_sha256=forge.sha(patch), bytes=patch.stat().st_size,
                q38_calls=engine.calls-start, ready_complement_adjustments=fixes, results=results)


def main(args):
    check(not args.out.exists() and not args.patch.exists(), 'choose fresh outputs')
    check(CFG.width == 1024 and CFG.layers == 24 and CFG.initial_boundary == .5 and
          CFG.initial_ready == .5 and CFG.dt_min == .05 and CFG.dt_max == 1., 'config')
    engine = h.CarryNative()
    stress = exhaustive(engine)
    print('minimum Q24 spacing', stress['min_gap_q24'], flush=True)
    events, s = protocol()
    x, u, info = body(args.stem, events)
    result = evaluate(x, u, s, args.patch, engine)
    report = dict(parent=PARENT, q38_elf=h.ELF, q38_source=h.ASSEMBLY, body=info, replay=result,
                  amplitude_stress=stress, total_native_calls=engine.calls)
    with args.out.open('x') as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ('stem','out','patch'):
        p.add_argument('--'+key, required=True, type=Path)
    main(p.parse_args())
