"""Audit JSON-decoded probe inputs before accepting any native comparison."""
import hashlib
import json
import os
from pathlib import Path
import struct

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def numbers(x):
    if type(x) in (float,int):
        yield float(x)
    else:
        for v in x:
            yield from numbers(v)


def compare(folder,src):
    m=json.loads((folder/"manifest.json").read_text())
    assert m["inputs"]==digest(src) and m["outputs"]==digest(folder/"native.jsonl")
    a=list(map(json.loads,src.read_bytes().splitlines()))
    b=list(map(json.loads,(folder/"native.jsonl").read_bytes().splitlines()))
    assert len(a)==len(b)==8
    fields={}
    def bit(x):
        return struct.unpack(">Q",struct.pack(">d",x))[0]
    for name in ("model_parameters","encoder_parameters","features","inputs"):
        errors=[(abs(x-y),abs(bit(x)-bit(y))) for r,s in zip(a,b,strict=True)
                for x,y in zip(numbers(r[name]),numbers(s[name]),strict=True)]
        fields[name]=dict(count=len(errors),changed=sum(z!=0 for _,z in errors),
                          distance=max(z for _,z in errors),absolute=max(x for x,_ in errors))
    return dict(manifest=m,fields=fields,identity=not any(z["changed"]for z in fields.values()))


if __name__=="__main__":
    root=Path(os.environ["QVI_SOURCE"])
    first=compare(root/"default82",root/"inputs.jsonl")
    fixed=compare(root,root/"inputs.jsonl")
    if first["identity"] or not fixed["identity"]:
        raise ArithmeticError("expected observed failure and fix")
    result=dict(default=first,roundtrip=fixed,feature="serde_json/float_roundtrip",
                sources={k:digest(Path(k))for k in ("qvi_wire_check.py","qvi_probe.py","qvi-check.json")})
    with open("qvi-wire.json","x")as f:
        json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")
    print(first["fields"],fixed["fields"])
