"""Check archived parents from the failure proof set without NumPy, V6 or HIA."""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256,shake_256
import struct,sys
from lineage_source import check,digest,wire
from reg101_cert import read

K=F("1182.404330168")
Q=4096
CUT=2382000


def test(parent,archive):
    seed,codes,vec,mu=parent
    n=len(codes)-8
    check(n==16+8*archive[1])
    full=struct.unpack("<195f",b64decode(vec,validate=True))
    qs=[round(w*Q) for w in full[:-3]]
    biases=[round(K*Q*F(w)) for w in full[-3:]]
    check(max(map(abs,qs+biases))<=1<<27)
    digests=sorted(sha256(f"project-{seed}/entity-{sha256(f'{seed}:{i}'.encode()).hexdigest()[:12]}".encode()).digest()
                   for i in range(n))
    smallest=1<<50
    for address,label in zip(digests,codes[:n],strict=True):
        raw=shake_256(address).digest(64)
        z=[b+sum((2*r-255)*q for r,q in zip(raw,qs[k::3],strict=True)) for k,b in enumerate(biases)]
        check(sum((x>0)<<i for i,x in enumerate(z))==int(label))
        smallest=min(smallest,min(map(abs,z)))
    check(smallest>=archive[3]>=CUT)
    return n,smallest


def run():
    check(F(CUT)-F(16321,2)>F(49,100)*K*Q)
    scores=read("reg102_run.json")
    check(scores["boundary"]==dict(calls=2589,refused=2283,reads=4))
    prior=read("reg100_summary.json")
    lookup={}
    for name,start in (("known",20259),("fresh",20387)):
        entry=scores[name]
        rows=entry["rows"]
        check([v[0] for v in rows]==list(range(start,start+128)))
        for seed,total,count,low,error,pin in rows:
            check(count==sum(range(24,24+total*8,8)) and low>=CUT and error<=816050001)
            check(len(pin)==64)
        check(sum(r[2] for r in rows)==entry["calls"] and 192*entry["calls"]==entry["mac"])
        check(entry["versions"]==sum(r[1] for r in rows))
        check(entry["peak"]==max(r[4] for r in rows) and entry["min_abs"]==min(r[3] for r in rows))
        for n,eq,a in prior[name]["scores"]:
            check(sum(16+8*r[1]>=n for r in rows)==a)
        lookup.update({r[0]:r for r in rows})
    samples=[]
    for key,pin in read("reg101_index.json").items():
        block=read(key)
        check(digest(block)==pin)
        for b in block:
            samples.append([b[0],*test(b,lookup[b[0]])])
    check(len(samples)==len(set(r[0] for r in samples))==54)
    return dict(versions=len(samples),reads=sum(r[1] for r in samples),
                smallest=min(r[2] for r in samples),states=digest(samples))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
