"""Isolated qualification bridge, one bounded numerical call per process."""
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PINS = {
    "decay_sum": "262aaaacd2532f745e8a8f8a1ff8a497e89a81d3c50646ef0e3183f5b973ceb3",
    "decay_term": "589485d536a91dfefe34af6a7f15f9d9d6370c589acff6306ef99a5dfa074e87",
    "decay_update": "249df325108acfd78db68741b02191f1c8b805a9cd64055de6e6b8257cf6e028",
    "decay_vote": "fac90723f7b10329eebe7cbe0cdbb92bd73bf494b7a7b16b32f630dfeab06bd6"
}
U = 1<<22
M = 1<<52


def store(name,data):
    with (ROOT/(name+".json")).open("xb") as f:
        f.write(json.dumps(data,separators=(",",":"),sort_keys=True).encode()+b"\n")
        f.flush()
        os.fsync(f.fileno())


def run(frame):
    number,loss,scores,y = frame
    if not (type(number)==int and 0<=number<32 and len(loss)==len(scores)==9
            and all(type(x)==int and 0<=x<=1<<48 for x in loss)
            and all(type(x)==int and 0<=x<=U for x in scores)
            and type(y)==int and y in (-1,0,1)):
        raise ValueError("numeric frame")
    call = {}
    for name,identity in PINS.items():
        path = ROOT/(name+".so")
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=identity:
            raise ValueError("HIA library")
        fn = getattr(ct.CDLL(str(path)),name)
        fn.argtypes = [ct.c_uint64]*(2 if name=="decay_vote" else 3)
        fn.restype = ct.c_uint64
        call[name] = fn
    store(f"{number:02}-begin",frame)
    trace = []
    def invoke(k,*args):
        result = call["decay_"+k](*args)
        trace.append([k,*args,result])
        if result==(1<<64)-1:
            raise ValueError("rejected")
        return result
    if y<0:
        num = den = 0
        for old,p in zip(loss,scores,strict=True):
            w = M
            for k in range(8,0,-1):
                w = invoke("term",old-min(loss),w,k)
            for _ in range(7):
                w = invoke("term",w,w,0)
            num = invoke("sum",num,w,p)
            den = invoke("sum",den,w,1)
        value = invoke("vote",num,den)
    else:
        value = [invoke("update",old,p,y) for old,p in zip(loss,scores,strict=True)]
    store(f"{number:02}-return",dict(value=value,trace=trace))
    print(json.dumps(value))


if __name__=="__main__":
    run(json.loads(sys.stdin.buffer.read(2048)))
