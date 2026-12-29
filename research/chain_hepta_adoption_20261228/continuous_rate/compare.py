"""Numeric identity comparison, no live provider calls."""
from fractions import Fraction
from pathlib import Path
import hashlib,sys,subprocess,runpy,json

def h(x):
    return hashlib.sha256(x).hexdigest()

def generate():
    S=1<<62
    A=1<<75
    d=runpy.run_path(str(Path(__file__).with_name('euler377.py')))
    pairs=list(d['inputs']())
    cases=bytearray()
    exp=bytearray()
    base=bytearray()
    for j,(rate,dt) in enumerate(pairs+[(0,1),(2**128-1,2**64-1),(1,1)]):
        a=d['coef'](rate,dt)
        if j<len(pairs):base+=f"{a}\n".encode()
        for old,drive in ((-A,1<<27),(A,-(1<<27)),(A-j,-1),(j-3171,0)):
            target=drive<<48
            y=round(Fraction((old-target)*a,S)+target)
            if not -A<=y<=A:raise ValueError("bound")
            cases+=f"{rate} {dt} {old} {drive}\n".encode()
            exp+=f"{a} {y}\n".encode()
    return bytes(cases),bytes(exp),h(bytes(base))

if __name__=='__main__':
    c,e,b=generate()
    result=dict(cases=c.count(b'\n'),input=h(c),exact=h(e),coeff=b)
    if len(sys.argv)==2:
        r=subprocess.run([sys.argv[1]],input=c,capture_output=True,timeout=40,check=True)
        if e!=r.stdout:raise ValueError("mismatch")
        result.update(native=h(r.stdout),binary=h(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(result,sort_keys=True))
