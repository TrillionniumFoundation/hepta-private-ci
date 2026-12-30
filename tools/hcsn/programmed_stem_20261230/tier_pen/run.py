"""Read the exact 0.1B CTRL checkpoint and evaluate a programmed pen adapter."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
import pen_cell
import tier804 as tier

require = tier.require
digest = tier.bench.digest
N = 3498


def validate():
    prior = json.loads((ENGINE/"TIER_RESULTS.json").read_text())
    tier.bench.pinned(ENGINE/"tier804.py", prior["script"])
    tier.bench.pinned(ENGINE/"TIER_PROTOCOL_ZH.md", tier.PROTO)
    tier.bench.pinned(ENGINE/"trace804.py", prior["trace804"])
    old = json.loads((ENGINE/"PEN_TEST.json").read_text())
    for name in ("stem.py", "pen_cell.py", "hia_theta.py"):
        tier.bench.pinned(ENGINE/name, old["source_hashes"][name])
    return prior["runs"]["0.1B"], old


def restore(source, legacy, tmp, evidence):
    program, store, origin = tier.sources(source, legacy, tmp)
    checkpoint = tmp/"0.1B"
    require(shutil.disk_usage(tmp).free >= (1 << 30), "workspace capacity")
    cfg, meta = tier.build(program, store, "0.1B", checkpoint)
    for key in ("counts", "tensors", "manifest_sha256", "ordered_name_and_payload_sha256", "edited"):
        require(meta[key] == evidence[key], f"mismatch with retained CTRL checkpoint {key}")
    require((cfg.width, cfg.layers, cfg.input_dim) == (1024,24,32), "different stem")
    require(meta["counts"]["materialized_scalars"] == 100824092, "parameter count")
    weights = {}
    with store.CheckpointReader(checkpoint) as reader:
        for name, rec in reader.tensors.items():
            t = reader.read_slice(name, 0, rec["numel"]).reshape(rec["shape"])
            require(digest(t.tobytes()) == rec["payload_sha256"], "weight read mismatch")
            t.flags.writeable = False
            weights[name] = t
    require(len(weights)==208 and sum(t.size for t in weights.values())==100824092, "payload coverage")
    meta["upstream"] = origin
    return weights, cfg, meta


def adapter(weights):
    j = np.ones((1,1),np.float64)
    for _ in range(5):
        j = np.block([[j, j], [j,-j]])
    j = j[:,:24]
    require(np.array_equal(j.T@j,32*np.eye(24)), "bad frame")
    a = weights["input_projection.weight"].astype(np.float64)
    require(not np.any(weights["input_projection.bias"]), "offset")
    encoder = j.T/96.
    decoder = (192./len(a))*(a@j)
    err = np.max(abs(encoder@a.T@decoder - np.eye(24)))
    require(err < 1e-6, "poorly conditioned adapter")
    return encoder, decoder, dict(
        encoder_shape=list(encoder.shape), decoder_shape=list(decoder.shape),
        encoder_sha256=digest(encoder.astype("<f8").tobytes()),
        decoder_sha256=digest(decoder.astype("<f8").tobytes()),
        identity_max_abs=float(err), separate_f64_scalars=encoder.size+decoder.size)


def forward(events, cfg, weights, decoder, logs=None):
    used = set()
    batch, time, width = events.shape
    require(width==32 and events.dtype==np.float32 and abs(events).max()<=1., "input domain")

    def linear(x, name):
        wn, bn = name+".weight", name+".bias"
        used.update((wn,bn))
        return x@weights[wn].T+weights[bn]

    state = linear(events.reshape(-1,width), "input_projection")
    initial = state.copy()
    for layer in range(cfg.layers):
        name = f"blocks.{layer}."
        z = state/np.sqrt(np.mean(state**2,axis=1,keepdims=True)+cfg.rms_eps)
        drive = linear(z, name+"drive").reshape(batch,time,-1)
        clock = linear(z, name+"time").reshape(batch,time,-1)
        gate = tier.sigmoid(linear(z, name+"gate"))
        b = np.full((batch,cfg.width), cfg.initial_boundary, np.float32)
        a = np.full_like(b, cfg.initial_ready)
        mix = np.empty_like(drive)
        for t in range(time):
            b,a = tier.step(drive[:,t],clock[:,t],b,a,cfg)
            require(0 <= b.min() and b.max()<=1 and 0 <= a.min() and a.max()<=1, "state range")
            mix[:,t] = 6*(b-.375)
        message = linear(mix.reshape(-1,cfg.width)*gate,name+"out")
        increment = cfg.effective_residual_scale * message
        require(np.isfinite(increment).all() and np.any(increment), "inactive layer")
        state += increment
        if logs is not None:
            item = logs[layer]
            item[0] += int(increment.size)
            item[1] += float(np.sum(increment**2,dtype=np.float64))
            item[2] = max(item[2],float(abs(increment).max()))
            item[3] += int(np.count_nonzero(increment))
    probes = np.concatenate([linear(state, "heads."+head) for head in cfg.heads],axis=1)
    require(used == set(weights) and probes.shape == (batch*time,28), "missing checkpoint tensor")
    require(np.isfinite(probes).all() and np.isfinite(state).all(), "readout failure")
    # No direct path from the original 192 features into the full or projection output.
    projected = (initial.astype(np.float64)@decoder).reshape(batch,time*24)
    full = (state.astype(np.float64)@decoder).reshape(batch,time*24)
    return full, projected, probes.reshape(batch,time,28)


def observe(x, cfg, weights):
    enc, dec, meta = adapter(weights)
    y = (x.reshape(-1,8,24)@enc).astype(np.float32)
    meta["input_range"] = [float(y.min()),float(y.max())]
    meta["nonzero_by_input_column"] = np.count_nonzero(y,axis=(0,1)).tolist()
    require(min(meta["nonzero_by_input_column"]) > 0,"dead input column")
    logs = [[0,0.,0.,0] for _ in range(cfg.layers)]
    batches = []
    for start in range(0,len(y),256):
        trials = y[start:start+256]
        batches.append(forward(trials,cfg,weights,dec,logs))
        print("full-layer sequences complete",min(len(y),start+len(trials)),file=sys.stderr,flush=True)
    full, projected, probes = [np.concatenate(group) for group in zip(*batches)]
    # Re-run a distinct prefix in a differently sized batch to detect later-token leakage.
    prefix, _, pheads = forward(y[:13,:5],cfg,weights,dec)
    prefix_err = float(abs(prefix-full[:13,:5*24]).max())
    probe_err = float(abs(pheads-probes[:13,:5]).max())
    require(max(prefix_err,probe_err)<1e-4,"prefix mismatch")
    residual = full-projected
    meta.update(
        layers=cfg.layers, width=cfg.width, panel=len(y), steps=8,
        full_layer_tokens=len(y)*8, prefix_control_sequences=13, prefix_length=5,
        prefix_feature_max_abs=prefix_err, prefix_probe_max_abs=probe_err,
        individual_layer_increments=[dict(scalars=n,rms=(sq/n)**.5,max_abs=mx,nonzero=nonzero)
                                     for n,sq,mx,nonzero in logs],
        probe_sha256=digest(probes.astype("<f4").tobytes()),
        reconstructed_sha256=digest(full.astype("<f8").tobytes()),
        max_abs_only_projection=float(abs(projected-x).max()),
        max_abs_full=float(abs(full-x).max()),
        mean_l2_full=float(np.linalg.norm(full-x,axis=1).mean()),
        max_abs_body_residual=float(abs(residual).max()),
        relative_fro_body=float(np.linalg.norm(residual)/np.linalg.norm(projected)))
    require(np.any(residual) and np.isfinite(full).all(), "no body signal")
    return dict(bypass=x, projection=projected, full=full, residual_diagnostic=residual), meta


def compare(arms, labels, checkpoint, old, literal):
    name = "paired_literal" if literal else "paired"
    attr = "authored" if literal else "deployed_research_copy"
    expected = json.loads((ENGINE/"PEN_LOCK.json").read_text())["heads"]["paired"][attr]
    head = pen_cell.PenHead.load(checkpoint/(name+".npz"))
    require(head.arm=="paired" and head.digest()==expected, "checkpoint lock")
    reference = head.logits_h(arms["bypass"])
    baseline = reference.argmax(1)
    require(digest(baseline.astype("u1").tobytes())==old["results"][name]["prediction_sha256"],
            "old panel mismatch")
    top = np.partition(reference,-2,axis=1)[:,-2:]
    gap = top[:,1]-top[:,0]
    results = {}
    for tag,features in arms.items():
        scores = head.logits_h(features)
        pred = scores.argmax(1)
        change = scores-reference
        norm = np.ptp(change,axis=1)
        certified = gap>norm+1e-12
        require(np.array_equal(pred[certified],baseline[certified]), "margin diagnostic")
        err = pred!=baseline
        results[tag] = dict(
            correct=int(np.sum(pred==labels)), flips=int(err.sum()),
            newly_correct=int(np.sum((pred==labels)&err)), regressions=int(np.sum((baseline==labels)&err)),
            mean_abs_logit_change=float(abs(change).mean()), max_abs_logit_change=float(abs(change).max()),
            preserved_by_margin=int(certified.sum()), min_bypass_margin=float(gap.min()),
            predictions_sha256=digest(pred.astype("u1").tobytes()))
    return dict(head=expected, observations=results)


def run(args):
    prior, old = validate()
    xy, labels = pen_cell.read_rows(args.data,"test")
    require(len(xy)==N,"panel size")
    x = pen_cell.encode(xy, "paired")
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        weights,cfg,meta = restore(args.source,args.legacy,Path(tmp),prior)
        arms, report = observe(x,cfg,weights)
    return dict(
        scope="retrospective full 3498 pen panel, CPU F32 trunk, F64 adapter, no new fit",
        protocol=digest((HERE/"PROTOCOL_ZH.md").read_bytes()), source=digest(Path(__file__).read_bytes()),
        numpy=np.__version__, blas_threads=os.environ.get("OPENBLAS_NUM_THREADS"),
        checkpoint=meta, observations=report, source_commit=tier.MAIN,
        pen_test=pen_cell.TEST_SHA, examples=N,
        paired=compare(arms,labels,args.checkpoint,old,False),
        literal=compare(arms,labels,args.checkpoint,old,True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("legacy",type=Path)
    p.add_argument("data",type=Path)
    p.add_argument("checkpoint",type=Path)
    p.add_argument("--scratch",type=Path,default=Path.cwd())
    print(json.dumps(run(p.parse_args()),indent=2,sort_keys=True,allow_nan=False))
