"""Rebuild the same full trunk and bound the score rounding for every paired case."""
import argparse
import json
import tempfile
from pathlib import Path

import numpy as np
import run

Q = 1 << 24


def confirm(h, head):
    H, W, B = [np.rint(arr*Q).astype(np.int64) for arr in (h, head.w, head.b)]
    run.require(abs(H).max()<=8*Q and abs(W).max()<=4*Q and abs(B).max()<=64*Q, "range")
    score = H @ W.T + B*Q
    best = score.argmax(1)
    predicted = head.labels[best]
    # With half-ulp rounding on both h and w, 2*Q**2 times score error
    # is bounded by sum(|H|+|W|)+192/2+Q.
    d = np.abs(H).sum(1)[:,None] + np.abs(W).sum(1)[None,:] + 96 + Q
    hi = np.where(head.labels != predicted[:,None], 2*score+d, np.iinfo(np.int64).min)
    gap = (2*score-d)[np.arange(len(score)),best]-hi.max(1)
    float_labels = head.logits_h(h).argmax(1)
    run.require(np.all(predicted[gap>0] == float_labels[gap>0]),"inconsistent score decision")
    return float_labels, dict(certified=int(np.count_nonzero(gap>0)), denominator=2*Q*Q,
                   min_margin_numerator=int(gap.min()), max_error_numerator=int(d.max()),
                   prediction_sha256=run.digest(float_labels.astype("u1").tobytes()))


def execute(args):
    prior, old = run.validate()
    raw = (run.HERE/"RESULTS.json").read_bytes()
    evidence = json.loads(raw)
    run.require(evidence["source"] == run.digest(Path(run.__file__).read_bytes()), "source")
    xy, y = run.pen_cell.read_rows(args.data,"test")
    x = run.pen_cell.encode(xy,"paired")
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        weights, cfg, manifest = run.restore(args.source, args.legacy, Path(tmp), prior)
        features, report = run.observe(x, cfg, weights)
        run.require(report == evidence["observations"] and manifest == evidence["checkpoint"],
                    "state or probe replay failed")
        _, decoder, _ = run.adapter(weights)
        zeros = np.zeros((1,8,32), np.float32)
        fixed, _, _ = run.forward(zeros, cfg, weights, decoder)
    views = {"bypass":x, "full":features["full"], "fixed_only":x+fixed,
             "full_minus_fixed":features["full"]-fixed}
    model = run.pen_cell.PenHead.load(args.checkpoint/"paired.npz")
    run.require(model.digest()==evidence["paired"]["head"],"head identity")
    answers, stats = {}, {}
    for name, value in views.items():
        prediction, item = confirm(value, model)
        if name in ("bypass","full"):
            saved = evidence["paired"]["observations"][name]
            run.require(saved["predictions_sha256"]==item["prediction_sha256"],"vote replay")
        answers[name] = prediction
        item["correct"] = int((prediction==y).sum())
        item["flips_vs_bypass"] = int((prediction!=answers["bypass"]).sum())
        stats[name] = item
    combined = np.column_stack(list(answers.values()))
    changes = np.flatnonzero(np.any(combined!=combined[:,:1],axis=1))
    rows = []
    for i in changes:
        rows.append(dict(index=int(i),label=int(y[i]),**{k:int(v[i]) for k,v in answers.items()}))
    return dict(original_sha256=run.digest(raw), script=run.digest(Path(__file__).read_bytes()),
                protocol=run.digest((run.HERE/"FOLLOWUP_ZH.md").read_bytes()),
                exact_aggregate_replay=True, full_zero_input_sequences=1,
                zero_probe_l2=float(np.linalg.norm(fixed)), scores=stats, differing_rows=rows)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("source","legacy","data","checkpoint"):
        p.add_argument(arg,type=Path)
    p.add_argument("--scratch",type=Path,default=Path.cwd())
    print(json.dumps(execute(p.parse_args()),indent=2,sort_keys=True,allow_nan=False))
