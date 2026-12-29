"""Independent exact reference. Never used by the Rust process to obtain a hidden value."""
from hashlib import sha256
from fractions import Fraction
from pathlib import Path
from struct import pack, unpack
import json
import sys

P = Path(__file__).resolve().parent
N, WIDTH, Q, U, S = 151, 256, 1<<24, 1<<48, 1<<102
TIMES = (10, 20, 39, 65)
PIN = "d613cc71f340fc81d9099f84e10f0c673bbd0b9a9956d1e082a90004b9fbde5f"
WEIGHTS = "913a9dd113e996ad8b70f6c4b0511843721608941f39218b5fc27820080a0e73"
SERIES = "4c94173f191d7e971f1b73a29e30625563e37d5411c7adb1a9b949beec92c63a"
LABELS = ("q120", "q72", "q61", "q24", "per_coordinate_q61", "per_coordinate_q24")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return sha256(b).hexdigest()


def tables(path):
    buf = path.read_bytes()
    check(sha(buf)==SERIES, "P427 projection")
    src = json.loads(buf)
    def items(k):
        return [Fraction(v) for v in unpack(">151d", bytes.fromhex(src[k]))]
    f = items("final_bits")
    total = sum(f)
    exact = [U*x/total for x in f]
    w = [int(x) for x in exact]
    for j in sorted(range(N),key=lambda i:(w[i]-exact[i],i))[:U-sum(w)]:
        w[j] += 1
    check(sum(w)==U and min(w)>0 and sha(b"".join(v.to_bytes(6,"big") for v in w))==WEIGHTS,"Q48")
    r = [round(v*S/1_000_000) for v in items("rate_bits")] + [0]*(WIDTH-N)
    rates = b"".join(v.to_bytes(16,"big") for v in r)
    context = sha256(b"head").digest()+sha256(b"normalizer").digest()+bytes.fromhex(WEIGHTS)+pack(">QQ",1,WIDTH)
    check(sha(b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"+context+rates)==PIN, "new pin")
    return w,r


def value(old,drive,r,dt):
    if dt == 0:
        return old
    exponent = Fraction(r*dt,S)
    if exponent>64:
        return drive*U
    shift = next(k for k in range(9) if exponent <= Fraction(1<<k,4))
    z = round(exponent*S/(1<<shift))
    c = S
    for k in range(20,0,-1):
        c = S-round(Fraction(z*c,S*k))
    for _ in range(shift):
        c = round(Fraction(c*c,S))
    return drive*U+round(Fraction((old-drive*U)*c,S))


def demand(i,j):
    if j < 28:
        return Q//2 if j == 1 else 0 if j == 4 else Q
    if i and 40 <= j < 151:
        return Q if i==2 and 90<=j<131 else -Q
    return 0


def point(i,j,r):
    anchor, since = demand(0,j)*U, TIMES[0]
    for step in range(1, i+1):
        if demand(step,j) != demand(step-1,j):
            anchor = value(anchor,demand(step-1,j),r,TIMES[step-1]-since)
            since = TIMES[step-1]
    drive = demand(i,j)
    row = anchor.to_bytes(10,"big",signed=True)+pack(">Qii",since,drive,drive)
    return row, value(anchor,drive,r,TIMES[i]-since)


def ref(path):
    w,r = tables(path)
    result = []
    for i,t in enumerate(TIMES):
        rows, state = zip(*(point(i,j,v) for j,v in enumerate(r)))
        out = [round(Fraction(x,U)) for x in state]
        def agg(shift):
            return sum(c*round(Fraction(x,1<<shift)) for x,c in zip(state,w))
        acc = agg(0)
        values = [acc,round(Fraction(acc,U)),round(Fraction(acc,1<<59)),round(Fraction(acc,1<<96)),
                  round(Fraction(agg(11),U)), round(Fraction(agg(48),U))]
        check(abs(acc)<=1<<123 and not any(state[151:]), "weighted state")
        result.append(dict(sequence=i+1,micros=t,rows=sha(b"".join(rows)),
                           hidden=sha(b"".join(x.to_bytes(16,"big",signed=True) for x in state)),
                           visible=sha(pack(">256q",*out)),
                           positive=sum(x>0 for x in out),negative=sum(x<0 for x in out),
                           hidden_only=sum(x!=0 and y==0 for x,y in zip(state,out)),
                           **dict(zip(LABELS,values))))
    return result


if __name__ == "__main__":
    path = Path(sys.argv[1]) if sys.argv[1:] else P.parent/"work427/inputs427.json"
    print(json.dumps(ref(path),indent=2,sort_keys=True))
