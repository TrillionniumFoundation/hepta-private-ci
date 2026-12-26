"""Run the frozen four-way comparison and native 512-logit replay."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json
import struct
import sys
import numpy as np

from projection_select import HERE
from projection_passages import TRANSFER
from projection_score import summary
from face_fit import studies, candidate, f, train_rows, tr, p
from tiny_story import checked


def build(root, temp):
    tr.require(sys.byteorder == "little", "native order")
    for path in ("run.c", "stories260K.bin"):
        (temp/path).write_bytes(checked(root, path))
    (temp/"driver.c").write_bytes((HERE/"face_native.c").read_bytes())
    run(["cc", "-O3", "-ffp-contract=off", "-std=gnu11", "driver.c", "-lm", "-o", "check"],
        cwd=temp, check=True)


def native(temp, mode, mult, theta, samples):
    code = f.MODES.index(mode) if mode in f.MODES else 4
    tr.require(code != 4 or mode == "language", "mode")
    data = bytearray(struct.pack("<iii", code, mult, len(samples)))
    if mode == "shuffle":
        data.extend(f.permutation().astype("<i4").tobytes())
    if code != 4:
        data.extend(theta.transpose(0, 2, 1).astype("<f4").tobytes())
    for x, ids in samples:
        bits = sum(int(t) << j for j, t in enumerate(x))
        data.extend(struct.pack("<Q%dI" % (len(ids)+1), bits, len(ids), *ids))
    result = run(["./check"], cwd=temp, input=data, capture_output=True, check=True)
    return np.frombuffer(result.stdout, "<f4").reshape(len(samples), 512)


def language(temp, enc):
    samples = []
    for s in TRANSFER:
        ids = enc.tok.encode(s)
        samples.extend(((), ids[:j]) for j in range(2, len(ids)))
    a = native(temp, "language", 1, None, samples)
    b = p.language(enc.net, enc.tok, TRANSFER)
    z = b.logits(np.zeros((172, 64)), enc.net.unembed)
    return dict(count=len(a), diff=int(np.sum(a.argmax(1) != z.argmax(1))),
                maximum=float(np.max(np.abs(a-z))))


def predict(enc, scores):
    mapping = np.full(512, -1, dtype=int)
    mapping[enc.labels] = np.arange(len(enc.labels))
    return mapping[scores.argmax(1)]


def measure(temp, study, mode, enc, held, seen, w, theta, factor):
    z, readout = f.forward(enc, held, mode, factor, w, theta)
    expected = readout.argmax(1)
    double = predict(enc, z)
    idx, order = {}, []
    for row in held:
        order.append(idx.setdefault(row.x, len(idx)))
    samples = [(x, enc.prompt(x)) for x in idx]
    other = native(temp, mode, factor, theta, samples)[order]
    single = predict(enc, other)
    ranked = np.sort(z[:, enc.labels], axis=1)
    margins = ranked[:, -1]-ranked[:, -2]
    outside = ranked[:, -1]-np.delete(z, enc.labels, axis=1).max(1)
    matches = readout == readout.max(1, keepdims=True)
    ties = matches.sum(1) > 1
    values = dict(factor=factor, unique=len(idx), ties=int(ties.sum()),
                  minimum_allowed=float(margins.min()), minimum_other=float(outside.min()),
                  maximum_difference=float(np.max(np.abs(other-z))),
                  single_changed_on_ties=int(np.sum(ties & (expected != single))))
    for name, output in (("double", double), ("single", single), ("linear", expected)):
        values[name] = dict(**summary(study, held, output, seen),
                            invalid=int(np.sum(output < 0)), diff=int(np.sum(output != expected)),
                            reply=int(np.sum(output == 0)),
                            tools_correct=sum(int(a == r.y and r.y != 0)
                                              for a, r in zip(output, held, strict=True)))
    return values


def run_all(root, raw, temp):
    lock = json.loads((HERE/"face_lock.json").read_bytes())
    original = json.loads((HERE/"projection_score.json").read_bytes())
    out = {}
    build(root, temp)
    for study, target, normal, alt, g in studies(root, raw):
        if not out:
            diagnostics = language(temp, normal)
        key = study.domain+"_"+target
        train = train_rows(study, target)
        cal, held = study.collect(target, 1), study.collect(target, 2)
        seen = {r.x for r in train}
        rec = {}
        for mode in f.MODES:
            spec = lock[key][mode]
            best = min(spec["fits"], key=lambda v: (-f.Fraction(v["calibrated"]), v["factor"]))
            factor, enc = spec["selected"], alt if mode == "shuffle" else normal
            result, w, theta = candidate(study, train, cal, enc, mode, factor, g)
            tr.require(factor == best["factor"] and result["w"] == best["w"]
                       and result["theta"] == best["theta"] and result["calibrated"] == best["calibrated"],
                       "frozen selection")
            scores = measure(temp, study, mode, enc, held, seen, w, theta, factor)
            if mode == "binary":
                recorded = json.loads(json.dumps(scores["linear"]))
                tr.require(all(recorded[k] == v for k, v in original[key]["ridge"].items()),
                           "linear reference")
            rec[mode] = scores
        out[key] = rec
    return dict(language=diagnostics, cases=out)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        report = run_all(*sys.argv[1:], Path(tmp))
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
