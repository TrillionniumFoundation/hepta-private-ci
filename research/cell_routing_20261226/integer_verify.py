"""Independent exact update with rational elimination and arbitrary-precision words."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from neuron_workspace import require

HALF = 1<<23
D = 257
INPUT = "b0da1d0454cb9a42e9f1c42721ae7096838dd34eee6edd912d2b06a7e97ff27f"
WORDS = struct.Struct("<257i")


def inverse(a):
    n = len(a)
    z = [[F(x) for x in row]+[F(i==j) for j in range(n)] for i,row in enumerate(a)]
    det = F(1)
    for i in range(n):
        p = z[i][i]
        require(p>0,"non-positive pivot")
        det *= p
        z[i] = [x/p for x in z[i]]
        for k in range(n):
            if k!=i:
                q = z[k][i]
                z[k] = [x-q*y for x,y in zip(z[k],z[i],strict=True)]
    vals = [[x*det for x in r[n:]] for r in z]
    require(det.denominator==1 and all(x.denominator==1 for row in vals for x in row),"integrality")
    return int(det),[[int(x) for x in row] for row in vals]


def rounded(a,d):
    # Direct absolute value rounding, independent of the Rust offset implementation.
    u,v = divmod(abs(a),d)
    t = u+int(2*v>d or (2*v==d and u%2==1))
    return -t if a<0 else t


class Block:
    def __init__(self,x,y):
        self.y = [(2*v-1)*HALF for v in y]
        self.rows = [[(i,v) for i,v in enumerate(r) if v] for r in x]
        gram = [[sum(v*z[i] for i,v in row) for z in x] for row in self.rows]
        self.det,self.adj = inverse(gram)
        self.indices = sorted({i for row in self.rows for i,_ in row})
        self.columns = [[sum(z[j]*self.adj[i][k] for i,z in enumerate(x))
                         for k in range(len(x))] for j in self.indices]

    def numerator(self,q):
        delta = [target-sum(q[i]*v for i,v in row) for row,target in zip(self.rows,self.y,strict=True)]
        return [self.det*q[j]+sum(a*b for a,b in zip(c,delta,strict=True))
                for j,c in zip(self.indices,self.columns,strict=True)]

    def apply(self,q):
        d = self.det
        raw = self.numerator(q)
        ties = 0
        for j,v in zip(self.indices,raw,strict=True):
            q[j] = rounded(v,d)
            ties += 2*(v%d)==d
            require(abs(q[j])+HALF<=16*HALF,"head range")
        return ties


def from_data(data):
    require(sha256(data).hexdigest()==INPUT,"input")
    p = json.loads(data)
    matrix = [r+[1] for r in p["x"][1]]
    factors = []
    for j in range(78):
        ids = [i for i,g in enumerate(p["g"]) if g==j]
        factors.append(Block([matrix[i] for i in ids],[p["y"][i] for i in ids]))
    return factors,p


def part(indices,factors,p):
    rows = []
    ties = 0
    for j in indices:
        order = p["orders"][j][:32]
        q0 = [0]*D
        for i in order:
            ties += factors[i].apply(q0)
        for skip in range(len(order)):
            q = [0]*D
            for n,i in enumerate(order):
                if skip!=n:
                    factors[i].apply(q)
            rows.append(WORDS.pack(*q))
    return ties,b"".join(rows)


def check(path,native):
    body = native.read_bytes()
    report = json.loads(body)
    factors,p = from_data(path.read_bytes())
    require(report["determinants"]==[f.det for f in factors],"determinants")
    ties,buf = part(range(128),factors,p)
    require(ties==report["ties"],"history ties")
    require(len(buf)==128*32*4*D and sha256(buf).digest()==bytes(report["reference"]),"reference")
    result = dict(native=sha256(body).hexdigest(),reference=sha256(buf).hexdigest(),
                  bytes=len(buf),history_ties=ties,changed_native_histories=report["history_changed"],
                  max_det=max(report["determinants"]),max_det_bits=max(report["determinants"]).bit_length())
    rows = report["samples"]
    require(len(rows)==4096 and [(r["order"],r["skip"]) for r in rows]==
            [(i,j) for i in range(128) for j in range(32)],"enumeration")
    result["asymmetric"] = dict(cases=sum(r["asymmetric"]>0 for r in rows),words=sum(r["asymmetric"] for r in rows))
    result["methods"] = {}
    for k,key in enumerate(("discard","naive_parity","exact","upstream")):
        stats = {}
        for name in ("words","worst_word","flips","later_flips","ties"):
            if k==3 and name=="ties":
                continue
            t = [v[name][k] for v in rows]
            stats[name] = dict(nonzero=sum(x!=0 for x in t),total=sum(t),maximum=max(t))
        stats["orders_with_word_errors"] = sum(any(rows[i*32+j]["words"][k] for j in range(32))
                                              for i in range(128))
        result["methods"][key] = stats
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    check(*(Path(s) for s in sys.argv[1:]))
