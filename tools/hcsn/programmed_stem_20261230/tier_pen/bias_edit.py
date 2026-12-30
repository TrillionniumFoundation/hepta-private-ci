"""Fold the zero-input offset into the existing 810 scalar biases only."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np

import run


def execute(args):
    reference = json.loads((run.HERE/"VERIFY.json").read_text())
    prior, _ = run.validate()
    with tempfile.TemporaryDirectory(dir=args.scratch) as folder:
        weights, config, _ = run.restore(args.source, args.legacy, Path(folder), prior)
        _, decoder, _ = run.adapter(weights)
        zero = np.zeros((1,8,32), np.float32)
        offset = run.forward(zero, config, weights, decoder)[0].reshape(-1)
    head = run.pen_cell.PenHead.load(args.checkpoint/"paired.npz")
    report = json.loads((run.HERE/"RESULTS.json").read_text())
    run.require(head.digest()==report["paired"]["head"], "parent")
    # The complete edit is determined without reading the pen observations.
    after = head.b + head.w@offset
    payload = after.astype("<f8").tobytes()
    saved = run.digest(payload)
    candidate = np.frombuffer(payload, "<f8")
    x,y = run.pen_cell.read_rows(args.data,"test")
    h = run.pen_cell.encode(x, "paired")
    scores = h@head.w.T+candidate
    a = head.labels[np.argmax(scores,axis=1)]
    digest = run.digest(a.astype("u1").tobytes())
    run.require(digest==reference["scores"]["full"]["prediction_sha256"], "different predictions")
    run.require(digest==reference["scores"]["fixed_only"]["prediction_sha256"], "folding mismatch")
    return dict(script=run.digest(Path(__file__).read_bytes()), parent=head.digest(),
                role="retrospective affine explanation, no deployment", dtype="<f8",
                bias_elements=len(after), changed=int((candidate!=head.b).sum()),
                bias_bytes=len(payload), bias_sha256=saved, bias_f64=after.tolist(),
                zero_offset_sha256=run.digest(offset.astype("<f8").tobytes()),
                compared=len(y), correct=int((a==y).sum()), predictions_sha256=digest,
                agreements_with_saved_full_predictions=len(y))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source","legacy","data","checkpoint"):
        p.add_argument(name, type=Path)
    p.add_argument("--scratch",type=Path,default=Path.cwd())
    print(json.dumps(execute(p.parse_args()),indent=2,sort_keys=True,allow_nan=False))
