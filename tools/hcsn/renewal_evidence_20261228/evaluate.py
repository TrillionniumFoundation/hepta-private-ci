"""Replay and counterfactual checks. Data only enter after the weights exist."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from .plasticity import NativeGate, Q
from .program import encode, roles, FAST, SLOW, CONTRAST, AMPLITUDE
from .runtime import Reader, scan, linear
from ..direct_stem_20261227.program import dct_basis

ROOT = Path(__file__).resolve().parents[3]/"research/hcsn_evidence_20261228"


def scenarios():
    streams = json.loads((ROOT/"panel.json").read_text())
    n = len(streams)
    # Only the current event (not the next one) enters the model.
    x, cost, ok = np.zeros((3, n+8, 128, 4), dtype=np.float32)
    for i, stream in enumerate(streams):
        y = np.array(list(stream["y"]), dtype=np.float32)
        x[i, :len(y), i%4] = y*2-1
        ok[i, :, i%4] = 1
    rng = np.random.default_rng(72128)
    rates = np.array([.12, .35, .65, .88])
    y = np.empty((8, 129, 4))
    for i, cadence in enumerate([8, 11, 15, 19, 23, 33, 47, 128]):
        p = np.repeat([rng.permutation(rates) for _ in range(1+128//cadence)], cadence, axis=0)
        y[i] = rng.random((129, 4)) < p[:129]
    x[n:] = (y[:, :-1]*2-1) * (rng.random((8, 128, 4)) > .12)
    cost[n:] = rng.uniform(.05, .85, (8, 128, 4))
    ok[n:] = rng.random((8, 128, 4)) > .23
    return streams, encode(x, abs(x), cost, ok), y[:, 1:]


def controls(x):
    raw = x[:, :, :4]
    present = abs(raw)
    n = present.cumsum(axis=1)
    a = (raw > 0).cumsum(axis=1)
    p = {"half":np.full_like(raw, .5), "beta":(a+1)/(n+2)}
    for label, gain in [("last", 1.), ("ema", .2), ("fast", 1-np.exp(-.75*FAST)),
                        ("slow", 1-np.exp(-.75*SLOW))]:
        state = np.full_like(raw[:, 0], .5)
        result = np.empty_like(raw)
        for t in range(raw.shape[1]):
            state += gain * present[:, t] * ((raw[:, t]+1)/2-state)
            result[:, t] = state
        p[label] = result
    p["matched"] = .5 * (p.pop("fast")+p.pop("slow"))
    traces = []
    for dt in (FAST, SLOW):
        clock = np.log((dt-.05)/(1-dt)) + 4*(present-1)
        pos = scan(AMPLITUDE*raw, clock)[0]
        neg = scan(-AMPLITUDE*raw, clock)[0]
        traces.append((pos-neg)*.5/CONTRAST)
    p["compact"] = .5+.25*(traces[0]+traces[1])
    return p


def real_metrics(streams, p):
    all_loss, acc, by_stream = [], [], []
    for i, s in enumerate(streams):
        truth = np.array(list(s["y"]), dtype=float)[8:]
        forecast = p[i, 7:7+len(truth), i%4].astype(float).clip(0, 1)
        losses = (forecast-truth)**2
        all_loss.extend(losses)
        acc.extend((forecast >= .5)==truth)
        by_stream.append(float(losses.mean()))
    return dict(n=len(all_loss), brier=float(np.mean(all_loss)),
                accuracy=float(np.mean(acc)), per_stream=by_stream)


def route(scores, allowed, cost, future, fee=1.):
    # The independent host veto applies even if VERIFY fails.
    scores = np.where(allowed, scores, -np.inf)
    action = np.argmax(scores, axis=-1)
    active = scores.max(axis=-1) > 0
    reward = future - fee*cost
    gain = np.take_along_axis(reward, action[..., None], -1)[..., 0]*active
    return dict(average=float(gain.mean()), abstained=int((~active).sum()),
                episode_means=gain.mean(axis=1).tolist())


def replay(path, output):
    output.mkdir(parents=True, exist_ok=False)
    start = perf_counter()
    streams, x, y = scenarios()
    n = len(streams)
    cost, allow = x[n:, :, 8:12], x[n:, :, 12:16].astype(bool)
    ctrl_start = perf_counter()
    predictions = controls(x)
    ref_seconds = perf_counter()-ctrl_start
    rec = dict(panel_sha256=sha256((ROOT/"panel.json").read_bytes()).hexdigest(),
               controls_seconds=ref_seconds)
    load = perf_counter()
    with Reader(path) as model:
        rec.update(model=model.identity, size=model.size, counts=model.manifest["counts"],
                   verify_seconds=perf_counter()-load)
        t = perf_counter()
        h, heads, end = model.forward(x)
        rec.update(forward_seconds=perf_counter()-t, tensors_read=len(model.used),
                   total_tensors=len(model.tensors), event_positions=x.shape[0]*x.shape[1])
        if model.used != set(model.tensors):
            raise RuntimeError("incomplete model")
        t = perf_counter()
        _, reset, _ = model.forward(x, reset=True)
        rec["reset_seconds"] = perf_counter()-t
        predictions.update(dense=heads["PRED"], reset=reset["PRED"])
        g = NativeGate()
        basis = dct_basis(model.cfg.width)
        edited = {}
        for tag, fast, fee in [("slower", 0., 1.), ("faster", 1., 1.), ("fee", .5, 2.)]:
            for role in (["PRED", "CTRL", "ACT"] if tag != "fee" else ["CTRL", "ACT"]):
                w, b = model.pair("heads."+role)
                w2, b2 = roles(basis, role, fast, fee)
                word = g.cap(Q, Q//2)
                w_new = g.mix(w, w2, word)
                b_new = g.mix(b, b2, word)
                edited[tag+"_"+role] = w_new
                if not np.array_equal(b, b_new):
                    raise RuntimeError("bias should not change")
        np.savez(output/"patch.npz", **edited, parent=np.array(model.identity))
        with np.load(output/"patch.npz", allow_pickle=False) as patch:
            if str(patch["parent"]) != model.identity:
                raise RuntimeError("wrong parent")
            for name in edited:
                tag, role = name.split("_")
                w, b = model.pair("heads."+role)
                result = linear(h, patch[name], b)
                if role == "PRED":
                    predictions[tag] = result
                heads[name] = result
        rec["edit"] = dict(native_calls=g.native_calls, changed_f32={
            key:int(np.count_nonzero(val != model.pair("heads."+key.split("_")[1])[0]))
            for key, val in edited.items()}, patch_sha256=sha256((output/"patch.npz").read_bytes()).hexdigest())
        rec["parent_replay_max"] = float(abs(linear(h, *model.pair("heads.PRED"))-heads["PRED"]).max())
        rec["state_bytes"] = int(sum(a.nbytes+b.nbytes for a,b in end)//len(x))
    rec["real"] = {k:real_metrics(streams, p) for k,p in predictions.items()}
    rec["synthetic"] = {}
    for k, p in predictions.items():
        scores = p[n:]-cost
        if k == "dense":
            scores = heads["ACT"][n:]
        elif k == "reset":
            scores = reset["ACT"][n:]
        elif k in ("slower", "faster"):
            scores = heads[k+"_ACT"][n:]
        rec["synthetic"][k] = route(scores, allow, cost, y)
    rec["fee_1_5"] = {k:route(heads[k][n:], allow, cost, y, 1.5)
                      for k in ("ACT", "fee_ACT")}
    for k in ("compact","ema"):
        rec["fee_1_5"][k] = route(predictions[k][n:]-1.5*cost, allow, cost, y, 1.5)
    rec["fee_1_5"]["external_reprice"] = route(heads["ACT"][n:]-.5*cost, allow, cost, y, 1.5)
    rec["signals"] = dict(perc_max_error=float(abs(heads["PERC"]-x[:, :, :4]).max()),
        verify_errors=int(np.sum((heads["VERIFY"] > 0) != x[:, :, 12:16])),
        positive_blocked=int(np.sum((heads["ACT"][n:] > 0) & ~allow)),
        pred_min=float(heads["PRED"].min()), pred_max=float(heads["PRED"].max()),
        reset_max_delta=float(abs(predictions["dense"]-predictions["reset"]).max()))
    np.savez_compressed(output/"predictions.npz", x=x, next_outcomes=y, **predictions,
                        **heads, reset_ACT=reset["ACT"])
    rec["seconds"] = perf_counter()-start
    (output/"metrics.json").write_text(json.dumps(rec, indent=2, allow_nan=False)+"\n")
    print(rec["size"], rec["seconds"], {k:round(v["brier"], 5) for k,v in rec["real"].items()},
          {k:round(v["average"],5) for k,v in rec["synthetic"].items()}, rec["signals"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("sizes", nargs="+")
    args = parser.parse_args()
    for size in args.sizes:
        replay(args.models/size, args.output/size)
