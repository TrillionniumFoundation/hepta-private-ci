"""Verify tiny margins and replay binary action mode on the same public rows."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np

from face_trial import build, native, predict
from face_fit import studies, train_rows, f, tr, p
from projection_select import HERE


def compile_both(temp, root):
    build(root, temp)
    run(["cc", "-std=c11", "-O3", "-ffp-contract=off", str(HERE/"face64.c"), "-lm", "-o", "precise"],
        cwd=temp, check=True)


def run64(temp, enc, theta, samples):
    bits = np.array([sum(int(v) << i for i, v in enumerate(row)) for row in samples], dtype="<u8")
    raw = b"".join(x.astype("<f8").tobytes() for x in (enc.net.gamma, enc.net.embed, theta))
    raw += len(samples).to_bytes(4, "little")+bits.tobytes()
    out = run(["./precise"], cwd=temp, check=True, capture_output=True, input=raw)
    return np.frombuffer(out.stdout, "<f8").reshape(len(samples), 512)


def comparisons(temp, enc, g):
    k = len(enc.u)
    samples = [(0,)*64]
    items = [("tie", 0, 0)]+[(name, j, sign) for name, sign in (("up", 1), ("down", -1))
                               for j in range(k)]
    out = []
    for case, j, sign in items:
        w = np.zeros((65, k), dtype=np.int64)
        w[-1, j] = sign
        expected = int(w[-1].argmax())
        theta, _ = g.compile(w, "binary", 1)
        proof = f.certify_binary(enc.net.unembed, enc.labels, theta, w)
        tr.require(proof["double_conditional"], "no margin certificate")
        pair = np.stack([theta, theta])
        py = enc.net.logits(theta[-1:])
        double = run64(temp, enc, pair, samples)
        single = native(temp, "binary", 1, pair, [(samples[0], enc.prompt(samples[0]))])
        actual = {tag: int(predict(enc, z)[0]) for tag, z in
                  (("python", py), ("c64", double), ("c32", single))}
        out.append(dict(kind=case, column=j, expected=expected, **actual))
    return out


def main(temp, root, raw):
    compile_both(temp, root)
    lock = json.loads((HERE/"face_lock.json").read_bytes())
    result = {"boundary": {}, "held": {}}
    for study, target, enc, _, g in studies(root, raw):
        if study.domain not in result["boundary"]:
            result["boundary"][study.domain] = comparisons(temp, enc, g)
        key = study.domain+"_"+target
        train, held = train_rows(study, target), study.collect(target, 2)
        w = f.train(enc, train, "binary", 1)
        theta = np.stack([g.compile(part, "binary", 1)[0] for part in w])
        tr.require(lock[key]["binary"]["fits"][0]["theta"] == p.digest(theta), "wrong adapter")
        z, expected = f.forward(enc, held, "binary", 1, w, theta)
        compiled = run64(temp, enc, theta, [r.x for r in held])
        pred = predict(enc, compiled)
        result["held"][key] = dict(rows=len(held), different=int(np.sum(pred != expected.argmax(1))),
                                   correct=sum(int(h.y == v) for h, v in zip(held, pred, strict=True)),
                                   maximum=float(np.max(np.abs(z-compiled))))
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(main(Path(tmp), *sys.argv[1:]), indent=2, sort_keys=True))
