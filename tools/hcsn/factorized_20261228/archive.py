"""Compile once from verified physical arrays. Reload the pinned dual-version field package."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np

from .engine import Engine, FAMILIES, PINS, RESEARCH, digest, need, prepare
from ..renewal_evidence_20261228.runtime import Reader,config_for

SCHEMA = "renewal.folded.first.v1"
HERE = RESEARCH/"hcsn_factorized_20261228"
NAMES = ("drive","time","gate")


def pack(base,edited):
    need(base.parent==edited.parent and base.fields is None and edited.fields is not None,
         "profile mismatch")
    for k in NAMES[1:]:
        np.testing.assert_array_equal(base.folded[k],edited.folded[k])
    result = dict(input_w=base.embedding[0],input_b=base.embedding[1],
                  local_drive=edited.folded["drive"],local_fields=edited.fields)
    for k in NAMES:
        result["folded_"+k] = base.folded[k]
        result["bias_"+k] = base.bias[k]
    for k in FAMILIES:
        result[k+"_w"],result[k+"_b"] = base.readouts[k]
    return result


def read(raw,size,local,pin):
    need(size in PINS and type(local) is bool and pin["schema"]==SCHEMA and pin["size"]==size
         and pin["parent"]==PINS[size]["parent"] and pin["edit"]==PINS[size]["manifest"]
         and sha256(raw).hexdigest()==pin["artifact_sha256"], "archive identity")
    model = Engine.__new__(Engine)
    model.cfg = config_for(size)
    model.parent = pin["parent"]
    model.profile = "event-physical+signed-spectrum-v1"
    model.identity = pin["local" if local else "base"]
    d = model.cfg.width
    with np.load(BytesIO(raw),allow_pickle=False) as z:
        def field(name, shape, dtype="<f4"):
            a = z[name]
            need(a.shape==shape and a.dtype==np.dtype(dtype) and np.isfinite(a).all(), "invalid "+name)
            return a
        model.embedding = field("input_w",(d,32)),field("input_b",(d,))
        model.readouts = {k:(field(k+"_w",(4,d)),field(k+"_b",(4,))) for k in FAMILIES}
        model.bias = {k:field("bias_"+k,(d,)) for k in NAMES}
        model.folded = {k:field("local_drive" if local and k=="drive" else "folded_"+k,
                                 (d,32),"<f8") for k in NAMES}
        model.fields = field("local_fields",(4,d)) if local else None
    if local:
        need(digest(model.fields)==PINS[size]["factors"],"factor identity")
    model._constants()
    return model


def load(root,size,local=True):
    pins = {r["size"]:r for r in map(json.loads,(HERE/"pins.jsonl").read_text().splitlines())}
    need(size in PINS and size in pins,"unsupported size")
    return read((root/(size+".npz")).read_bytes(),size,local,pins[size])


def compile_pair(parent,drives,output,size):
    with Reader(parent/size) as m:
        a = prepare(size,m)
        b = prepare(size,m,drives)
    file = output/(size+".npz")
    with file.open("xb") as f:
        np.savez(f,**pack(a,b))
    raw = file.read_bytes()
    pin = dict(schema=SCHEMA, size=size, parent=a.parent, edit=PINS[size]["manifest"],
               base=a.identity, local=b.identity, artifact_sha256=sha256(raw).hexdigest(),
               bytes=len(raw))
    x = np.random.default_rng(846).uniform(-1.,1.,(2,4,32)).astype("<f4")
    keys = np.arange(0,765,7)
    for local,expected in ((False,a),(True,b)):
        restored = read(raw,size,local,pin)
        h,y,s = expected.forward(x)
        q,t,r = restored.forward(x)
        need(expected.identity==restored.identity,"profile identity")
        for left,right in [(h,q),(np.asarray(s),np.asarray(r)),(expected.probe(keys)[0],restored.probe(keys)[0]),
                           *((y[k],t[k]) for k in FAMILIES)]:
            need(left.tobytes()==right.tobytes(),"archive replay changed")
    return pin


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("models","drives","destination"):
        p.add_argument(name,type=Path)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    a.destination.mkdir(parents=True,exist_ok=False)
    records = []
    for size in PINS:
        entry = compile_pair(a.models,a.drives,a.destination,size)
        records.append(json.dumps(entry,allow_nan=False)+"\n")
        if not a.check:
            print(records[-1],end="",flush=True)
    if a.check:
        need("".join(records)==(HERE/"pins.jsonl").read_text(),"archive differs")
        print("Matched three field packages")
