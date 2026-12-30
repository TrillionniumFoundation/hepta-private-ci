"""Independent smoke readback. No import of the production tier_intent.run module."""
import argparse
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import numpy as np
from scipy.linalg import expm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/"intent_stream"))
from verify import check, digest, read_validation
from online import MODEL, select
from intent.weights import drive
from hia_theta import ThetaMemory
from tier_intent.compile import sources, materialize

PINS = {
    "tier_intent/PINS.json": "034bb2dc727c918a5b03f394bc867ea1605a91e723690e74e1eca9bcf76b5256",
    "tier_intent/compile.py": "0f4a0b2ec05b89cab29d466ecc342e7e526b7506517c79bd866c947393a7d0e4",
    "intent_stream/verify.py": "fd75e032a3e9a4cb373764f73c8be13be7fb0c9de32ff5f7de326aaf0ec9ada2",
    "intent_stream/online.py": "c8dd8e665abc2a4d56186d9e90b13bffe8b05cc861009cd14fc9d093b4ab9118",
}
# The first full smoke report, even if the production script later changes.
PRE = {
    "run_sha256": "774cd531c34256361df2d11082153825af6ef71231420eda20eedf61e307b9d6",
    "smoke_sha256": "b8767e1a4d6147e16490d79e0a4d9d6a29e20d6922aaf2a471abd58de69d3252",
    "payloads": "974749ab99005de726b9f6680219b94638f7c016c2d93e1b61e9df78a3b4690f",
    "all_outputs": "073267840f10096f64e82d535bdc9265c795cf51a06f48a2138e47d2ddcfc58f",
    "dense_both": "f8c394e1a4175ff60d08af6170ac99cc2aa3d40b3df752c82f4e1cdbc4e82138",
    "compact_both": "c0b84254776389a2bc8bd7dd901a962a4c0d68820d8dda15660cc733fbbabb0c",
    "max_token": 0.0005888938903808594, "max_pool": 0.0007585484777439255,
}
F = np.float32
TAU = (.35, .90)
A, U, W = 469/2474, 2944/11133, 640/3711
LC = .5*(3*A+6*U)+(4/27)*(A+4*U)+2*W
LB = (3*LC+27/math.e+9)/16
B_TIME = .25/(-math.expm1(-.5*.349)) + .75/(-math.expm1(-.75*.349))


def mx(a):
    return float(np.max(np.abs(a)))


def smoke(repo):
    for f, h in PINS.items():
        check(digest((ROOT/f).read_bytes()) == h, "unexpected source "+f)
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        prog, store = sources(repo, folder)
        path = folder/"smoke"
        cfg, info = materialize(prog, store, "smoke", path)
        check(info["payloads"] == PRE["payloads"], "smoke weight identity")
        manifest = store.verify_checkpoint(path)
        # Read the numpy headers and payloads ourselves after chunk verification.
        weights = {}
        for t in manifest["tensors"]:
            chunks = [np.load(path/c["file"], allow_pickle=False) for c in t["chunks"]]
            mat = np.concatenate(chunks).reshape(t["shape"])
            check(digest(mat.tobytes()) == t["payload_sha256"], "tensor digest")
            weights[t["name"]] = mat
        check(len(weights) == 32 and sum(v.size for v in weights.values()) == 37212, "smoke size")
        check(cfg.initial_boundary == cfg.initial_ready == .5 and cfg.effective_residual_scale == 2**-.5,
              "initial state")
        check(all(not val.any() for key, val in weights.items()
                  if key.endswith(("out.bias", "input_projection.bias"))
                  or (key.startswith("heads.") and key.endswith(".bias"))), "unplanned additive term")
        check(all(not weights[f"blocks.{i}.out.weight"][:7, 14:].any() for i in range(2)),
              "direct coupling into readout")
        return weights, info, prog.PRESETS


def panel(folder):
    rows = read_validation(folder)
    events = [drive(text, MODEL) for text, _ in rows]
    labels = np.asarray([y for _, y in rows])
    lengths = np.array(list(map(len, events)))
    ids = [np.where(lengths>j)[0] for j in range(max(lengths))]
    x = np.zeros((lengths.sum(), 32), F)
    col = np.vstack([events[i][t] for t, g in enumerate(ids) for i in g]).astype(F)/16
    x[:, :7] = col
    x[:, 7:14] = np.sqrt(1-col**2)
    check(x.shape == (6414, 32), "panel size")
    # Equivalent both-column control. The governing bits depend only on the input.
    suppress = np.array([(v[:, 1].max() >= 12) != (v[:, 6].max() >= 12) for v in events])
    return x, ids, labels, suppress


def spans(ids):
    offset = 0
    for index in ids:
        yield slice(offset, offset+len(index)), index
        offset += len(index)


def factors(x, t, version):
    """Decompose by coefficients, varying only the near-gap term and call product."""
    z = .825-x
    y = np.maximum(z, 0)
    r = np.exp(-y)
    zz = r*r
    d = -np.expm1(-y)
    term = y*r*r*r*r if version in ("original", "series_only") else y*zz*zz
    c = np.clip(d*d*(A*(2+r)+U*(3+2*r+zz))+W*(term-d), 0, 1)
    p = np.clip((1+3*y)*np.exp(-3*y), 0, 1)
    h = np.where(z>=0, (.625+.5*y)*zz, 1-.375*np.exp(2*np.minimum(z, 0)))
    lam = .5+h
    eq = .5/lam
    target = (3*c+9*p+4*eq*h)/16
    db, da = np.exp(-.75*t), np.exp(-lam*t)
    gap = (lam-.75)*t
    near = np.abs(gap) < 1.e-4
    u = np.zeros_like(gap) if version == "original" else np.where(near, gap, 0)
    small = db*(1+u*(-.5+u*(1/6-u/24)))
    tail = np.where(gap>=0, db, da)*(-np.expm1(-np.abs(gap))/np.where(near, 1, np.abs(gap)))
    g = .1875*h*(t*np.where(near, small, tail))
    rb, ra = -np.expm1(-.75*t)*target-g*eq, -np.expm1(-lam*t)*eq
    return (db, g, rb, da, ra), near


def evolution(coeff, groups):
    db, g, rb, da, ra = coeff
    b = np.full((len(groups[0]), g.shape[1]), .5, g.dtype)
    a = b.copy()
    bs, ready = np.empty_like(g), np.empty_like(g)
    for s, idx in spans(groups):
        b[idx], a[idx] = (db[s]*b[idx]+g[s]*a[idx]+rb[s], da[s]*a[idx]+ra[s])
        bs[s], ready[s] = b[idx], a[idx]
    check(min(bs.min(), ready.min()) >= 0 and max(bs.max(), ready.max()) <= 1, "state bounds")
    return bs, ready


def compact(x, groups, version):
    bipolar = .8*np.hstack((x[:, :7], -x[:, :7]))
    values = []
    for t in TAU:
        c, _ = factors(bipolar, np.full((len(x), 1), t, dtype=x.dtype), version)
        b, _ = evolution(c, groups)
        values.append(6*(b-.375))
    v = (values[0]+values[1])/2
    return (v[:, :7]-v[:, 7:])*(4./6)


def scalar_bound(i, layers, width):
    sigma = math.sqrt(7/64+1.e-6)
    u = math.sqrt(7)/8
    rho = .00375*i/math.sqrt(layers)
    floor = math.sqrt(max(u-rho, 0)**2+1.e-6)
    role = 7/width*(i/layers)**2
    norm = (2*u*rho+rho*rho+role)/(floor*(sigma+floor))
    return .8*(norm+8*sigma*rho/floor)


def layer_diagnostics(h, initial, x, d, dt, b, ready, i, group, coeff, read):
    # Decompose actual F32 drive using F64 identities on the stored intermediate data.
    want = .8*np.hstack((x[:, :7], -x[:, :7])).astype(float)
    ref_t = TAU[i%2]
    q = math.sqrt(7/64+1.e-6)
    norm = lambda v: np.sqrt(1.e-6+np.mean(v*v, axis=1, keepdims=True))
    h = h.astype(float)
    initial = initial.astype(float)
    sigma = norm(h)
    tail_sigma = norm(np.hstack((np.zeros_like(h[:, :7]), h[:, 7:])))
    role_den = want*q*(1/sigma-1/tail_sigma)
    other_den = want*(q/tail_sigma-1)
    projection = ((h-initial)[:, 7:] @ read[:14, 7:].astype(float).T)/sigma
    err = d[:, :14]-want
    residual = err-(role_den+other_den+projection)
    v, _ = factors(want, np.full_like(want, ref_t), "repaired")
    bc, ac = evolution(v, group)
    names = ("db", "g", "rb", "da", "ra")
    delta = {k: mx(a[:, :14]-c) for k, a, c in zip(names, coeff, v)}
    time = mx(dt[:, :14].astype(float)-ref_t)
    # Direct comparison for the exact real recurrence on the observed F32 inputs.
    actual, _ = factors(d[:, :14].astype(float), dt[:, :14].astype(float), "repaired")
    bf, af = evolution(actual, group)
    bound = LB*mx(err)+B_TIME*time
    check(mx(bf-bc) < bound+1.e-13, "input-to-state bound")
    return dict(layer=i+1, drive_error=mx(err), time_error=time, role_denominator=mx(role_den),
                tail_denominator=mx(other_den), projected_tail=mx(projection), f32_remainder=mx(residual),
                joint_identity_bound=mx(role_den)+mx(other_den)+mx(projection)+mx(residual),
                equation_error=delta, boundary64=mx(bf-bc), ready64=mx(af-ac),
                f32_boundary_remainder=mx(b[:, :14]-bf), f32_ready_remainder=mx(ready[:, :14]-af),
                observed_input_bound64=bound, a_priori_ideal_drive=scalar_bound(i, 2, 64))


def dense(w, x, idx, version, feedback="full", diagnostics=False):
    def linear(z, name):
        return z@w[name+".weight"].T+w[name+".bias"]
    initial = linear(x, "input_projection")
    h = initial.copy()
    logs = []
    for i in range(2):
        key = f"blocks.{i}."
        if feedback == "fixed":
            source = initial
        elif feedback == "role":
            source = np.hstack((h[:, :7], initial[:, 7:]))
        elif feedback == "tail":
            source = np.hstack((initial[:, :7], h[:, 7:]))
        else:
            source = h
        normalized = source/np.sqrt(np.mean(source**2, 1, keepdims=True)+1.e-6)
        d = linear(normalized, key+"drive")
        dt = .05+.95/(1+np.exp(-linear(normalized, key+"time")))
        gate = 1/(1+np.exp(-linear(normalized, key+"gate")))
        check(np.all(gate[:, :14] == .5), "programmed gate")
        coeff, near = factors(d, dt, version)
        b, a = evolution(coeff, idx)
        if diagnostics:
            info = layer_diagnostics(h, initial, x, d, dt, b, a, i, idx, coeff, w[key+"drive.weight"])
            better, _ = factors(d, dt, "repaired")
            info.update(near_total=int(near.sum()), near_programmed=int(near[:, :14].sum()),
                        repaired_g_minus_used=mx(better[1]-coeff[1]))
            logs.append(info)
        h += 2**-.5*linear(6*(b-.375)*gate, key+"out")
    out = {key.split(".")[1]: linear(h, key[:-7])
           for key in sorted(w) if key.startswith("heads.") and key.endswith(".weight")}
    check(len(out) == 7 and all(np.isfinite(mat).all() for mat in out.values()), "seven heads")
    token = np.hstack((out["PRED"], out["CTRL"][:, :3]))
    return token, out, logs


def heads_digest(out):
    return digest(b"".join(out[k].tobytes() for k in sorted(out)))


def expm_sentence(w, x):
    """F64 reference per channel via a 3x3 generator, no affine scan code above."""
    def linear(z, k):
        return np.einsum("ij,kj->ki", w[k+".weight"].astype(float), z)+w[k+".bias"]
    h = linear(x.astype(float), "input_projection")
    count = 0
    for i in range(2):
        key = f"blocks.{i}."
        coef = h / np.sqrt(np.sum(np.square(h), axis=1, keepdims=True)/64+1.e-6)
        stim = linear(coef, key+"drive")
        tau = .05+.95/(1+np.exp(-linear(coef, key+"time")))
        gates = 1/(1+np.exp(-linear(coef, key+"gate")))
        state = np.empty_like(stim)
        for j in range(64):
            prev = np.array([.5, .5, 1.])
            for t in range(len(x)):
                z = .825-float(stim[t, j])
                y = max(0., z)
                r, d = math.exp(-y), 1-math.exp(-y)
                c = d*d*(A*(2+r)+U*(3+2*r+r*r))+W*(y*math.exp(-4*y)-d)
                p = (1+3*y)*math.exp(-3*y)
                hit = (.625+.5*y)*math.exp(-2*y) if z >= 0 else 1-.375*math.exp(2*z)
                matrix = np.array([[-.75, .1875*hit, .75*(3*min(1., max(0., c))+9*p)/16],
                                   [0, -.5-hit, .5], [0, 0, 0]])
                prev = expm(tau[t, j]*matrix)@prev
                state[t, j] = prev[0]
                count += 1
        h += linear(6*(state-.375)*gates, key+"out")/math.sqrt(2)
    return {name: linear(h, "heads."+name)
            for name in ("PRED", "CTRL", "VERIFY", "ACT", "PERC", "LEARN", "MEM")}, count


def by_length(values, groups):
    """Actual HIA high limbs, one independent batch per observed length, zero padding work."""
    weights = ThetaMemory(backend="hia48")
    length = np.zeros(len(groups[0]), dtype=int)
    row_id = np.full((len(length), len(groups)), -1)
    for j, (s, ix) in enumerate(spans(groups)):
        length[ix] += 1
        row_id[ix, j] = np.arange(s.start, s.stop)
    result = np.empty((len(length), 7))
    for n in np.unique(length):
        requested = np.where(length == n)[0]
        indexes = row_id[requested, :n].astype(int)
        check(np.min(indexes) >= 0, "unpacked sample")
        weights.reset()
        peak = np.full((len(requested), 7), -np.inf)
        total = np.zeros_like(peak)
        for t in range(n):
            q = values[indexes[:, t]]
            inp = np.full((len(q), 8), .5)
            inp[:, :7] += q.astype(float)/8
            tail = weights.step(inp, 1.)
            delta = 8*(tail[:, :7]-tail[:, 7:])
            reading = (.81*q+.19*delta)*(1+.08*np.exp(-t/4))
            total += reading
            peak = np.maximum(peak, reading)
        result[requested] = .72*peak+.28*total
    check(weights.native_calls == len(values)*8*27, "call count")
    return result, weights.native_calls


def decisions(pool, mask):
    child = pool.copy()
    child[mask, 5] = 0.
    return np.asarray([[select(z) for z in row] for row in (pool, child)], dtype="i1")


def metrics(y, p, baseline, no_signal):
    record = {}
    for key, current, old in zip(("parent", "both"), p, baseline):
        changed = current != old
        record[key] = dict(correct=int(np.sum(y == current)), abstain=int(np.sum(current == -1)),
                           changed=int(changed.sum()), recovered=int(np.sum(changed & (y == current))),
                           regressed=int(np.sum(changed & (y == old))),
                           broken_abstention=int(np.sum(changed & (old == -1))),
                           changed_without_evidence=int(np.sum(changed & no_signal)),
                           predictions=digest(current.tobytes()))
    return record


def ablate(w, x, group, labels, mask):
    frozen, original, logs = dense(w, x, group, "original", diagnostics=True)
    check(heads_digest(original) == PRE["all_outputs"], "first full smoke readback")
    series, series_out, _ = dense(w, x, group, "series_only")
    revised, fixed_out, after = dense(w, x, group, "repaired", diagnostics=True)
    # Four combinations on the same corrected tensor rows and fixed group ordering.
    ctrl = compact(x, group, "repaired")
    check(mx(frozen-compact(x, group, "original")) == PRE["max_token"], "original delta")
    values = {"compact": ctrl, "original": frozen, "full": revised}
    for k in ("fixed", "role", "tail"):
        values[k] = dense(w, x, group, "repaired", k)[0]
    no_signal = np.ones(len(labels), dtype=bool)
    for s, g in spans(group):
        no_signal[g] &= ~x[s, :7].any(1)
    pools = {}
    comparison = {}
    base = None
    for k, token in values.items():
        pool, calls = by_length(token, group)
        pools[k] = pool
        p = decisions(pool, mask)
        if k == "compact":
            base = p
        row = metrics(labels, p, base, no_signal)
        row.update(token_delta=mx(token-ctrl), pooled_delta=mx(pool-pools["compact"]),
                   calls=calls, raw_score_digest=digest(pool.astype("<f8").tobytes()))
        comparison[k] = row
    check(comparison["compact"]["both"]["predictions"] == PRE["compact_both"], "compact decision")
    check(comparison["original"]["both"]["predictions"] == PRE["dense_both"], "dense decision")
    check(abs(mx(pools["original"]-pools["compact"])-PRE["max_pool"]) <= 2.e-14, "padded pool")
    # A long genuine sentence chosen by length only. Compare all heads at all positions.
    rows = np.array([s.start+list(g).index(group[-1][0]) for s, g in spans(group)])
    direct, count = expm_sentence(w, x[rows])
    err = {k: mx(v[rows]-direct[k]) for k, v in fixed_out.items()}
    check(max(err.values()) < 5.e-6, "expm independent comparison")
    prior = len(group[0])*len(group)*8*27
    return {"original": {"output_sha256": heads_digest(original), "layers": logs},
            "series_only": {"output_sha256": heads_digest(series_out), "token_change": mx(frozen-series)},
            "corrected": {"output_sha256": heads_digest(fixed_out), "layers": after,
                          "token_change": mx(frozen-revised)},
            "controls": comparison, "zero_drive_sentences": int(no_signal.sum()),
            "calls_original_per_arm": prior, "calls_saved_per_arm": prior-calls,
            "paired_token_changes": {k: mx(values[k]-values["fixed"]) for k in ("role", "tail", "full")},
            "max_interaction": mx(values["full"].astype(float)-values["role"]-values["tail"]+values["fixed"]),
            "single": {"row_rule": "first maximum length, validation hash order",
                       "length": len(rows), "input_sha256": digest(x[rows].tobytes()), "expm_calls": count,
                       "head_error": err, "selected_scalars": len(rows)*28}}


def role_only(x, group, pres):
    """14-channel real arithmetic control with role feedback but zero tail updates.
    No large model or synthetic large weights are built here.
    """
    p = .8*np.hstack((x[:, :7], -x[:, :7])).astype(float)
    sigma = math.sqrt(7/64+1.e-6)
    v = compact(x.astype(float), group, "repaired")
    out = {}
    for k, (layers, width) in pres.items():
        check(layers%2 == 0, "clock balance")
        r = np.zeros((len(x), 7))
        e, rho, role_bounds = [], [], []
        for i in range(layers):
            drive = p*(sigma/np.sqrt(sigma**2+np.sum(r*r, axis=1, keepdims=True)/width))
            delta = mx(drive-p)
            role_bound = .8*(1-sigma/math.sqrt(sigma**2+7/width*(i/layers)**2))
            check(delta <= role_bound+1.e-14, "role denominator upper limit")
            f, _ = factors(drive, np.full((len(x), 1), TAU[i%2]), "repaired")
            b, _ = evolution(f, group)
            r += (b[:, :7]-b[:, 7:])/layers
            rho.append(scalar_bound(i, layers, width))
            e.append(delta)
            role_bounds.append(role_bound)
        q = 4*r
        check(mx(v-q) <= 8*LB*np.mean(e)+1.e-13, "reprojection limit")
        out[k] = dict(width=width, layers=layers, observed_ideal_role_drive=max(e),
                      ideal_role_drive_bound=max(role_bounds), ideal_token_delta=mx(v-q),
                      ideal_observed_drive_to_token_bound=8*LB*float(np.mean(e)),
                      ideal_general_drive_bound=max(rho), ideal_general_token_bound=8*LB*float(np.mean(rho)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    w, info, presets = smoke(args.repo)
    x, group, labels, flags = panel(args.data)
    result = dict(program=digest(Path(__file__).read_bytes()), smoke=info, first_references=PRE,
                  audit=ablate(w, x, group, labels, flags),
                  ideal_role_controls=role_only(x, group, presets), constants=dict(LC=LC, LB=LB, time=B_TIME))
    encoded = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(encoded)
    else:
        check((HERE/"RESULTS.json").read_text() == encoded, "saved numerical replay")
    print("Verified smoke tensors, full validation, role controls and independent matrix exponential.")


if __name__ == "__main__":
    main()
