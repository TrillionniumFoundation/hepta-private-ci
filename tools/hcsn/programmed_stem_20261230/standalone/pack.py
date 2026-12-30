"""Centre UCI Optdigits support by subtracting the first pixel, omit that pixel."""
from pathlib import Path
import sys
import zlib
import json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from digit_pipeline.pipeline import opt, ENGINE, check, tag

def pack(file):
    data=Path(file).read_bytes()
    check(tag(data)==json.loads((ENGINE/'optical/RESULTS.json').read_text())['data_sha256'][0])
    x=opt.sensor(data,3823).reshape(3823,64)
    delta=x[:,1:]-x[:,:1]
    check(abs(delta).max()<=16)
    return zlib.compress(delta.astype('i1').tobytes(),9)

if __name__=='__main__':
    b=pack(sys.argv[1])
    with Path(sys.argv[2]).open('xb') as f:
        f.write(b)
    print(len(b),tag(b))
