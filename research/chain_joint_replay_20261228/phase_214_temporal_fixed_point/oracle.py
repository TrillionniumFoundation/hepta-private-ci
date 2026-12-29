"""Check a Rust implementation through the public snapshot/advance API."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import hashlib, json, random, subprocess, sys

S = 1 << 37
H = 1 << 27
T = 86400000000
def digest(b):return hashlib.sha256(b).hexdigest()
def check(t):
    if not t:raise ValueError('oracle mismatch')
def batch():
    B = H*S
    for x,d,t,h in product(sorted({-B,-B+1,-S-1,-S,-S+1,-1,0,1,S-1,S,S+1,B-1,B}),
              [-H,-H+1,-1,0,1,H-1,H],[1,2,1024,T],[1,3,1023,2**32,2**63,2**64-1]):
        yield t,x,[(h,d)]
    rng=random.Random(214)
    for i in range(120):
        tau=[1,T,rng.randint(1,T)][i%3]
        x=rng.randint(-B,B)
        steps=[(rng.choice([1,10,32,1000000,2**43]),rng.randint(-H,H))for _ in range(48)]
        yield tau,x,steps
def main(exe):
    lines=[];output=[];corner=[];count=0
    peak=Fraction(0,1);peak_public=Fraction(0,1)
    for tau,x,steps in batch():
        lines.append(' '.join(map(str,[tau,x]+[v for pair in steps for v in pair])))
        ideal=Fraction(x,S)
        for h,d in steps:
            ideal=(tau*ideal+h*d)/(tau+h)
            x=int(Fraction(tau*x+h*d*S,tau+h))
            projected=int(Fraction(x,S))
            output.append(f'{x} {projected}\n')
            if len(steps)==1:
                corner.append(f'{x}\n')
            peak=max(peak,abs(Fraction(x,S)-ideal))
            peak_public=max(peak_public,abs(projected-ideal))
            count+=1
    check(peak<Fraction(T+1,S) and peak_public<1+Fraction(T+1,S))
    b=('\n'.join(lines)+'\n').encode()
    expected=''.join(output).encode()
    observed=subprocess.run([str(Path(exe).resolve())],input=b,capture_output=True,check=True,timeout=60)
    check(not observed.stderr and observed.stdout==expected)
    record=dict(corners=len(corner),steps=count,paths=len(lines),digest_corners=digest(''.join(corner).encode()),inputs=digest(b),outputs=digest(expected),peak=float(peak),peak_public=float(peak_public))
    check(record['digest_corners']=='4de1846c6ba0a5ced877fcc9133714a39e37d7c4b070f5ccac84b1ed95e2187f')
    print(json.dumps(record,sort_keys=True))
if __name__=='__main__':main(sys.argv[1])
