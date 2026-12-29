"""Reconstruct all six auxiliary heads and optionally retain new .npy files."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import numpy as np

from increment import HERE, BUDGET, PINS, load, check, digest, calibration, edit, targets, Native, F


def build(folder=None):
    baseline = json.loads((HERE/"INCREMENT.json").read_bytes())["results"]
    paired = json.loads((HERE/"DELAY.json").read_bytes())["results"]
    if folder is not None:
        folder.mkdir(mode=0o700,exist_ok=False)
    x,protect = calibration()
    report = {}
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        for size,r,s in zip(PINS,baseline,paired,strict=True):
            m = load(size)
            h,state = m.run(x,native=op)
            later,_ = m.run(np.zeros_like(x),state,native=op)
            keys = h[protect].reshape(18,-1)
            blank = np.zeros((28,m.d+1),F)
            def odd(array):
                return ((array[5:33]-array[37:65])*.5).reshape(112,-1)
            first = edit(blank,h[~protect].reshape(112,-1),targets(x)[~protect].reshape(112,28),
                         keys,max_norm=BUDGET)[0]
            four = edit(blank,odd(np.concatenate((h,later),1)),
                        odd(targets(np.pad(x,((0,0),(0,2),(0,0))))),keys,max_norm=BUDGET)[0]
            for suffix,w,source in (("-aux.npy",first,r),("-odd.npy",four,s)):
                name = size+suffix
                check(source["size"]==size and digest(w)==source["stored"],"array identity")
                buf = BytesIO()
                np.save(buf,w,allow_pickle=False)
                payload = buf.getvalue()
                report[name] = dict(bytes=len(payload),npy_sha256=sha256(payload).hexdigest(),
                                    shape=list(w.shape),array_sha256=digest(w))
                if folder is not None:
                    with (folder/name).open("xb") as f:
                        f.write(payload)
                    check((folder/name).read_bytes()==payload,"stored bytes")
                if (HERE/name).is_file():
                    check((HERE/name).read_bytes()==payload,"pre-existing weights differ")
            print("weights",size,file=sys.stderr,flush=True)
    return report


if __name__=="__main__":
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--out",type=Path)
    print(json.dumps(build(cmd.parse_args().out),sort_keys=True,indent=2,allow_nan=False))
