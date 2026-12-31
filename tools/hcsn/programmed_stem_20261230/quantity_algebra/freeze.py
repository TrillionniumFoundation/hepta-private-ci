"""Computes aggregate prediction commitments. Never reads references."""
import json
import sys
from pathlib import Path
import numpy as np
from program import field
from compose import digest,packed,predict,read_data,PRIMARY

D=Path(__file__).resolve().parent


def evaluate(root,physical):
    for line in (D/"MODEL.sha256").read_text().splitlines():
        value,name=line.split()
        if digest((D/name).read_bytes())!=value:
            raise ValueError("source lock")
    layer=field()
    if physical:
        new=np.fromfile(root/"algebra.u8","u1").reshape(2560,28)
        if not np.array_equal(new,layer):
            raise ValueError("readback")
        layer=new
    q,p=read_data(root)
    return predict(layer,q,p)


def record(answers):
    return dict(primary=PRIMARY,layer=digest(field().tobytes()),lock=digest((D/"MODEL.sha256").read_bytes()),
                arms={k:dict(sha256=digest(packed(v)),attempted=sum(x is not None for x in v),
                              total=len(v)) for k,v in answers.items()})


if __name__=="__main__":
    answers=evaluate(Path(sys.argv[1]),"--physical" in sys.argv)
    doc=record(answers)
    if "--pipe" in sys.argv:
        if doc!=json.loads((D/"PREDICTIONS.json").read_bytes()):
            raise ValueError("prediction digest")
        # Used only by review.py's in-memory pipe; no prediction files.
        sys.stdout.buffer.write(packed(answers))
    else:
        print(json.dumps(doc,sort_keys=True,indent=2))
