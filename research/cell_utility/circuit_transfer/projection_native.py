"""Re-run the four locked edit families and the full retained coalition in C."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json
import struct
import sys

import numpy as np

from projection_select import HERE, PROTECT, selected, inputs, p, tr
from projection_check import check_all, decode_matrix, expand, w
from projection_ray_fit import delta_for, prefer, FAMILIES
from tiny_story import checked


def compile_worker(root, tmp):
    if sys.byteorder != "little":
        raise ValueError("little endian only")
    for f in ("stories260K.bin", "run.c"):
        (tmp/f).write_bytes(checked(root, f))
    (tmp/"verify.c").write_bytes((HERE/"projection_native.c").read_bytes())
    run(["cc", "-std=gnu11", "-O3", "-ffp-contract=off", "verify.c", "-lm", "-o", "verify"],
        cwd=tmp, check=True)


def stream(enc, test):
    seen = {}
    loc = []
    for row in test:
        loc.append(seen.setdefault(row.x, len(seen)))
    data = bytearray(struct.pack("<i", len(seen)))
    tokens = 0
    for x in seen:
        ids = enc.prompt(x)
        data.extend(struct.pack("<%di" % (len(ids)+1), len(ids), *ids))
        tokens += len(ids)
    return data, np.array(loc), tokens, len(seen)


def compare(tmp, packet, d, enc, batch):
    blob, index, n, unique = packet
    proc = run(["./verify"], cwd=tmp, input=d.astype("<f4").tobytes()+blob,
               capture_output=True, check=True)
    z = np.frombuffer(proc.stdout, dtype="<f4").reshape(unique, 512)[index]
    expected = batch.logits(d, enc.net.unembed)
    mask = z[:, enc.labels].argmax(1)
    raw = z.argmax(1)
    return dict(tokens=n, unique=unique, rows=len(index), maximum=float(np.max(np.abs(z-expected))),
                mask_changed=int(np.sum(mask != expected[:, enc.labels].argmax(1))),
                raw_changed=int(np.sum(raw != expected.argmax(1))),
                mask_correct=int(np.sum(mask == batch.y)),
                raw_correct=int(np.sum(raw == enc.labels[batch.y])))


def evaluate(tmp, scene, i, exact, lock, rays):
    enc, study = scene.enc, scene.study
    name = tr.NAMES[i]
    old = p.language(enc.net, enc.tok, PROTECT)
    a, _, spec, _ = inputs(study, name, enc)
    held = study.collect(name, 2)
    test = enc.batch(held)
    key = study.domain+"_"+name
    edits = {tag: selected(lock, key, spec, tag, a, enc.u, old.x) for tag in ("direct", "bp")}
    for fam in FAMILIES:
        entry = rays[key][fam]
        point = min(entry["points"], key=lambda v: prefer(v, fam))
        d = delta_for(point, a, enc, old, fam)
        tr.require(p.digest(d) == entry["sha256"], "locked scaling")
        edits["ray_"+fam] = d
    for kind in ("full", "removed"):
        edits[kind] = expand(scene, decode_matrix(exact[kind], scene)/w.Q)
    packet = stream(enc, held)
    return {tag: compare(tmp, packet, d, enc, test) for tag, d in edits.items()}


def main(root, raw):
    scenes, values, cases, _ = check_all(root, raw)
    w.check(cases == json.loads((HERE/"projection_fleet.json").read_bytes())["cases"], "replay")
    lock = json.loads((HERE/"projection_lock.json").read_bytes())
    rays = json.loads((HERE/"projection_ray_lock.json").read_bytes())
    out = {}
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        compile_worker(root, tmp)
        for domain, scene in scenes.items():
            for i, name in enumerate(tr.NAMES):
                receipt = values[(i+1) % 4][domain+"_"+str(i)]
                out[domain+"_"+name] = evaluate(tmp, scene, i, receipt, lock, rays)
    print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
