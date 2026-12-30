"""Export a fixed test tensor stream without ground-truth labels to a Java VM."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import numpy as np
from pen_cell import PenHead,read_rows,encode
from hia_theta import positive_grid

def export(data, checkpoint, dst):
    x,y = read_rows(data,"test")
    m = PenHead.load(checkpoint)
    if m.arm!="paired" or m.w.shape!=(810,192):
        raise ValueError("expected frozen paired geometry")
    rates,weights,_ = positive_grid()
    payload = bytearray(struct.pack(">4sI",b"HPC1",len(x)))
    for r,v in zip(rates,weights):
        payload.extend(struct.pack(">dd",-np.expm1(-2*r),v))
    hidden = encode(x,m.arm)
    pred = m.logits_h(hidden).argmax(1)
    if sha256(pred.astype("u1").tobytes()).hexdigest()!=json.loads(
            Path(__file__).with_name("PEN_TEST.json").read_text())["results"]["paired"]["prediction_sha256"]:
        raise RuntimeError("reference predictions do not match")
    logs = {}
    for bits in (8,12,16):
        scale = np.max(abs(m.w),axis=1,keepdims=True)/(2**(bits-1)-1)
        q = np.rint(m.w/scale).astype(">i2")
        arm = PenHead(m.arm,q*scale*.5,m.labels)
        p = arm.logits_h(hidden).argmax(1)
        logs[bits] = dict(agreement=int((p==pred).sum()),correct=int((p==y).sum()),
                          prediction_sha256=sha256(p.astype("u1").tobytes()).hexdigest())
    for label,unit,row in zip(m.labels,scale[:,0],q):
        payload.extend(struct.pack(">Bd",int(label),float(unit)))
        payload.extend(row.tobytes())
    payload.extend(np.rint((x+1)*50).astype("u1").tobytes())
    with dst.open("xb") as f:
        f.write(payload)
    return dict(format="HPC1",bits=16,weights=m.digest(),bytes=len(payload),
                payload_sha256=sha256(payload).hexdigest(),rows=len(x),comparisons=logs,
                contains_input_labels=False,fixed_test_posthoc=True)

if __name__=="__main__":
    print(json.dumps(export(*map(Path,sys.argv[1:])),indent=2))
