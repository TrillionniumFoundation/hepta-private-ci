"""Receiver sensitivity over the frozen spline table and a fixed-state probe."""
from pathlib import Path
import json
import sys

from decode import Decoder
from train import Kernel, TABLE, T, np, init, read, data


def max_slope(columns):
    a,b,c,_=columns.T
    extremum=np.divide(-b,3*a,out=np.zeros_like(a),where=(a!=0))
    h=1/1024.
    arg=np.stack([np.zeros_like(a),np.full_like(a,h),np.clip(extremum,0,h)])
    return float(np.abs((3*a*arg+2*b)*arg+c).max())


def main(path):
    lc,lp=max_slope(TABLE[:,:4]),max_slope(TABLE[:,4:])
    factor=1.35/(2.6*.171)*(1.62+.38*(.8*lc+1.3*lp))
    train,_,_,_=read(path)
    op=Decoder()
    p=init(13)
    tokens=train[:64*T].reshape(-1,T)
    wire,tape,_=Kernel.move(op,"hx",p["e"][tokens],p["w"])
    ref=tape[:,:,1]
    max_abs=float(np.abs(wire).max())
    payload=dict(hash=data.HASH,lc=lc,lp=lp,global_bound=factor,
                 max_wire=max_abs,peak_abs_drive=float(np.abs(ref).max()),entries=int(wire.size),probes=[])
    for bits in (4,6,8,10,12,16):
        step=max_abs/(2**(bits-1)-1)
        rounded=np.rint(wire/step)*step
        recovered,_=op.receive(rounded)
        err=recovered-ref
        dm=float(np.abs(wire-rounded).max())
        limit=dm*factor
        maximum=float(np.abs(err).max())
        if maximum>limit+1e-11:
            raise ValueError("perturbation bound exceeded")
        payload["probes"].append(dict(bits=bits,step=step,wire_error=dm,max_error=maximum,
                                      rms_error=float(np.sqrt(np.mean(err**2))),
                                      bound=limit,abs_ge_one=int((np.abs(recovered)>=1).sum())))
    print(json.dumps(payload,indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
