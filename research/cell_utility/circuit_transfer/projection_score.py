"""Replay the locked matrices, old-language transfer, and unseen task components."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import numpy as np

from projection_select import HERE, Network, Tokens, PROTECT, p, selected, studies, inputs, train_rows, tr
from projection_passages import TRANSFER
from tiny_verify import build, compare


def summary(study, rows, pred, seen):
    y = np.array([r.y for r in rows])
    novel = [i for i, r in enumerate(rows) if r.x not in seen]
    groups = tr.metric(study, rows, pred)
    tool = tr.metric(study, rows, pred, tools=True)
    return dict(total=len(rows), correct=int(np.sum(y == pred)), macro=float(tr.mean(groups)),
                by_component={k: [v.numerator, v.denominator] for k, v in groups.items()},
                tools=float(tr.mean(tool)), novel=len(novel),
                novel_correct=int(np.sum(y[novel] == pred[novel])))


def stats(study, train, held, enc, a, b, u, lang, d):
    pred = b.logits(d, enc.u).argmax(1)
    summary0 = summary(study, held, pred, {r.x for r in train})
    allz = b.logits(d, u)
    np.testing.assert_array_equal(allz[:, enc.labels].argmax(1), pred)
    raw = allz.argmax(1)
    return dict(**summary0, train_correct=int(np.sum(a.logits(d, enc.u).argmax(1) == a.y)),
                raw_correct=int(np.sum(raw == enc.labels[b.y])),
                raw_valid=int(np.isin(raw, enc.labels).sum()), language=p.movement(lang, u, d))


def evaluate(m, t, lock, lang, protect, key, study, target, enc, tmp):
    a, _, spec, _ = inputs(study, target, enc)
    changes = {name: selected(lock, key, spec, name, a, enc.u, protect.x) for name in p.GRIDS}
    refs = {name: compare(m, t, tmp, TRANSFER[0], d) for name, d in changes.items()}
    training = train_rows(study, target)
    held = study.collect(target, 2)
    b = enc.batch(held)
    outer = p.outer(a, enc.u)
    changes.update(base=np.zeros_like(outer), outer_sum=outer, outer_mean=outer/len(training))
    out = {name: stats(study, training, held, enc, a, b, m.unembed, lang, d)
           for name, d in changes.items()}
    heads = tr.train(tr.block(training, study.actions), separate=True)
    ridge, _, _ = tr.predict(held, heads)
    for name, pred in {"reply": np.zeros(len(held), dtype=int), "ridge": ridge}.items():
        out[name] = summary(study, held, pred, {r.x for r in training})
    mov = out["direct"]["language"]
    out["reference"] = refs
    out["gates"] = dict(eligible=lock[key]["direct"]["eligible"],
                        preservation=mov["changed"]*20 <= mov["tokens"],
                        bp=out["direct"]["macro"] >= out["bp"]["macro"],
                        ridge=out["direct"]["macro"] >= out["ridge"]["macro"])
    return out


def main(root, raw):
    lock = json.loads((HERE/"projection_lock.json").read_bytes())
    m, t = Network(root), Tokens(root)
    protect, lang = (p.language(m, t, texts) for texts in (PROTECT, TRANSFER))
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        build(root, tmp)
        results = {args[0]: evaluate(m, t, lock, lang, protect, *args, tmp)
                   for args in studies(raw, m, t)}
    print(json.dumps(results, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
