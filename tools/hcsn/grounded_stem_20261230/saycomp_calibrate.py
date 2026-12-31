"""Construct a fixed descriptor table exclusively from 168 ordered calibration signals."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
SENSOR = "55f431caab7d0fb0a0602609fa184d813d933097214558381b9e0f0bc5ebbd93"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return sha256(raw).hexdigest()


def key(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":")).encode("ascii")


def make(data):
    need(sha((HERE/"human_digit.py").read_bytes())==SENSOR,"sensor")
    sys.path.insert(0,str(HERE))
    import human_digit as ear
    source = json.loads(data)
    need(key(source)+b"\n"==data and len(source)==168 and len(set(source))==168,"calibration")
    encoded = []
    for line in source:
        b = base64.b64decode(line,validate=True)
        need(len(b)==16000,"frames")
        feat = ear._features(b,(1.,))
        need(feat is not None and feat.ndim==3 and feat.shape[0]==1 and feat.shape[2]==27,"feature")
        matrix = np.asarray(feat[0],dtype="<f8",order="C")
        need(np.isfinite(matrix).all(),"numeric")
        encoded.append(base64.b64encode(matrix.tobytes()).decode("ascii"))
    original = dict(sensor=SENSOR,source="c3f274bb0f809da4df33b17eaea849a6e53127a4baede62543a4654486ebb16f",
                    calibration=sha(key(source[:60])+b"\n"),layout="3x10x2-f64le-27",templates=encoded[:60])
    prior = sha(key(original)+b"\n")
    return dict(sensor=SENSOR,source=sha(Path(__file__).read_bytes()),calibration=sha(data),
                prior=prior,layout="6x10x2+6x4x2-f64le-27",templates=encoded)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==1,"use -IB")
    b = sys.stdin.buffer.read(3800001)
    need(len(b)<=3800000,"size")
    sys.stdout.buffer.write(key(make(b))+b"\n")
