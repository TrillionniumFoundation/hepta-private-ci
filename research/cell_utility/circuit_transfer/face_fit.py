"""Choose the multiplier from calibration only and bind the full token adapter."""
import json
import sys

import numpy as np

import face as f
from projection_select import p, tr, Network, Tokens, train_rows


def studies(root, raw):
    net, tok = Network(root), Tokens(root)
    scrambled = f.shuffled(net)
    for domain in ("airline", "retail"):
        study = tr.prepare(raw, domain)
        normal = p.ActionEncoder(net, tok, domain, study.actions)
        alternate = p.ActionEncoder(scrambled, tok, domain, study.actions)
        g = f.geometry(normal)
        for target in tr.NAMES:
            yield study, target, normal, alternate, g


def candidate(study, train, cal, enc, mode, factor, geometry):
    w = f.train(enc, train, mode, factor)
    compiled, gains = zip(*(geometry.compile(v, mode, factor) for v in w))
    theta = np.stack(compiled)
    logits, raw = f.forward(enc, cal, mode, factor, w, theta)
    chosen = logits.argmax(1)
    mapping = np.full(512, -1)
    mapping[enc.labels] = np.arange(study.actions)
    pred = mapping[chosen]
    rate = tr.mean(tr.metric(study, cal, pred))
    record = dict(factor=factor, w=p.digest(w/f.Q), theta=p.digest(theta), gain=gains,
                  changed=int(np.sum(pred != raw.argmax(1))), invalid=int(np.sum(pred < 0)),
                  calibrated=str(rate))
    if mode == "binary":
        record["proof"] = [f.certify_binary(enc.net.unembed, enc.labels, theta[i], w[i])
                           for i in (0, 1)]
    return record, w, theta


def main(root, raw):
    out = {}
    for study, target, normal, alternate, geometry in studies(root, raw):
        train = train_rows(study, target)
        cal = study.collect(target, 1)
        record = dict(train=tr.prefix.root([r.sample for r in train]), n_cal=len(cal),
                      direction=p.digest(geometry.base), span=float(abs(geometry.base).max()))
        for mode in f.MODES:
            enc = alternate if mode == "shuffle" else normal
            factors = [1] if mode == "binary" else [1, 4, 16]
            vals = [candidate(study, train, cal, enc, mode, x, geometry)[0] for x in factors]
            best = min(vals, key=lambda u: (-f.Fraction(u["calibrated"]), u["factor"]))
            record[mode] = dict(fits=vals, selected=best["factor"])
        out[study.domain+"_"+target] = record
    print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
