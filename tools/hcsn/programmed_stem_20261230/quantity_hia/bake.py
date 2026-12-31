"""Offline inverse synthesis of the six-axis shared unit head. No examples or optimizer."""
from pathlib import Path
import base64,sys,zlib
from hashlib import sha256
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from stem_capacity import bank
if sha256((D.parent/"stem_capacity/bank.py").read_bytes()).hexdigest()!="251d3e34ad785c6a389f39bd310d7faba5ce95614299e9835cfe771207d998ad":
    raise ValueError("changed HCSN synthesis")

def planes():
    target=np.zeros((8,17,128),np.float64)
    for op in range(4):
        for x in range(-8,9):
            for y in range(-8,9):
                z=(x,x,x+y,x-y)[op]
                allow=x==y if op<2 else -8<=z<=8
                word=(op<<6) | ((32+z+8) if allow else 31)
                target[:,x+8,17*op+y+8]=2*((word>>np.arange(8))&1)-1
    inv,gate=bank.compiler(2560,38,17,"local")
    # One shared response, eight readout rows. 2^-12 is exactly representable.
    return np.stack([bank.assign(inv,p,gate) for p in target])*np.float32(2**-12)

if __name__=="__main__":
    w=planes()
    raw=w.tobytes()
    b,g,s=bank.factors(2560,38,17,np.float64)
    print("Q22",np.rint(np.array(bank.restrict(b))*s*2**22))
    f,g,s=bank.factors(2560,38,17)
    print("Q22-F32",np.rint(np.array(bank.restrict(f))*s*2**22))
    print(w.shape,w.min(),w.max(),len(raw),sha256(raw).hexdigest())
    packet=base64.b64encode(zlib.compress(raw,9)).decode("ascii")+"\n"
    out=D/"UNIT.z.base64"
    if out.exists():
        assert zlib.decompress(base64.b64decode(out.read_text()))==raw
    else:
        out.write_text(packet)
