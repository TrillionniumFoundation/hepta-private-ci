"""Dependency-free compiler smoke test of all five wire modes on artificial inputs.
Uses a smooth polynomial fixture, not a financial-value verification.
"""
import array
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

def raw(values):
    data=array.array('d',values)
    if sys.byteorder!="little":
        data.byteswap()
    return data.tobytes()

def main(cpp,rust):
    assert sys.byteorder=="little"
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        rng=random.Random(15)
        tab=[.85,.05,.1,.95,.01,.04,.7,.78]
        for i in range(5120):
            x=i/1024.
            for a,k in ((1.1,0.),(.9,0.),(-.5,1.)):
                tab.extend((0.,a,2*a*x,a*x*x+k))
        (root/"table").write_bytes(raw(tab))
        (root/"weights").write_bytes(raw(rng.uniform(-.2,.2) for _ in range(1786)))
        batch=[]
        for w in (16,8):
            batch+=[4,16]
            for i in range(4):
                batch+=[i]+[rng.uniform(-2.,2.) for _ in range(w*16)]
        for mode,params in [("probe",[.1,.9,.45,.7,-.15,-.5]),("eval",[1]+batch),
                            ("step",[1]+batch),("fit",[10]+batch*10),
                            ("edit",[0,.01,.1,1]+[1]+[0]*32+[0,1]+[0]*31+[0,0,1]+[0]*30)]:
            (root/"sample").write_bytes(raw(params))
            def call(exe):
                out=subprocess.check_output([exe,mode,root/"table",root/"weights",root/"sample"])
                return array.array('d',out)
            left,right=call(cpp),call(rust)
            assert len(left)==len(right)>0
            assert all(map(math.isfinite,left)) and all(map(math.isfinite,right))
            e=max(abs(a-b) for a,b in zip(left,right))
            print(mode,len(left),e)
            assert e<1.e-9

if __name__=="__main__":
    main(*sys.argv[1:])
