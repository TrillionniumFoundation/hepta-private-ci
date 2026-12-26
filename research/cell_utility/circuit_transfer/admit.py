"""Two-phase count-only gate for the 15 by 16 by 512 clustered study."""
from fractions import Fraction as F
from math import comb
from pathlib import Path
import struct

M,B,G = 15,8192,16
START,CUT = 175,101475
Q,P,D = F(243934234,277063967),F(293,330),F(1,250)
HERE = Path(__file__).resolve().parent
ENTRY = struct.Struct("<BH")
WIDTH = M*ENTRY.size+1


def require(ok):
    if not ok:
        raise ValueError("count, source or phase")


def decisions(rows,final):
    n = len(rows)
    require(n in (M,M-1))
    def side(field,total,k):
        positives = sum(r[field] for r in rows)
        bound = -(-k*n//(M-1))
        return 1 if positives>=bound else 2 if n*total-positives>=bound else 0
    pilot = side(0,G,START)
    if not final:
        return pilot
    return pilot if pilot==side(1,B,CUT) else 0


def reference(frame):
    require(len(frame)==WIDTH and frame[0] in (0,1))
    final = frame[0]
    rows = list(ENTRY.iter_unpack(frame[1:]))
    require(all(p<=G and (p<=n<=p+B-G if final else n==0) for p,n in rows))
    return bytes([decisions(rows,final)]+[decisions(rows[:i]+rows[i+1:],final) for i in range(M)])


def pack(early,totals=None):
    require(len(early)==M and (totals is None or len(totals)==M))
    return bytes([int(totals is not None)])+b"".join(
        ENTRY.pack(int(p),0 if totals is None else int(totals[i])) for i,p in enumerate(early))


class Epoch:
    """An in-memory simulated round. The caller must supply trusted, ordered keys."""
    def __init__(self,kernel):
        self.kernel = kernel
        self.early = None
        self.versions = None
        self.withdrawn = None

    def invoke(self,frame):
        status,out = self.kernel.call(frame,16)
        require(status==0 and len(out)==16 and max(out)<=2)
        return out

    def pilot(self,entries):
        require(self.early is None)
        self.validate(entries,G)
        early = tuple(x[1] for x in entries)
        out = self.invoke(pack(early))
        self.early = early
        if any(out):
            return True
        self.versions = bytes(M+1)
        self.early = ()
        return False

    @staticmethod
    def validate(entries,maxval):
        require(len(entries)==M)
        for i,(j,k) in enumerate(entries):
            require(type(j) is int and i==j and type(k) is int and 0<=k<=maxval)

    def finish(self,suffix):
        require(self.early is not None and self.versions is None)
        self.validate(suffix,B-G)
        hits = tuple(k+self.early[i] for i,k in suffix)
        self.versions = self.invoke(pack(self.early,hits))
        self.early = ()

    def use(self):
        require(self.versions is not None)
        return self.versions[0]

    def withdraw(self,source):
        require(type(source) is int and 0<=source<M and self.versions is not None
                and self.withdrawn is None)
        self.versions = self.versions[source+1:source+2]
        self.withdrawn = source
        return self.use()


def pilot_bound():
    n = (M-1)*G
    miss = M*sum(comb(n,i)*P**i*(1-P)**(n-i) for i in range(START))
    advance = 2*M*F(sum(comb(n,i) for i in range(START,n+1)),2**n)
    total = M*G+advance*M*(B-G)
    return dict(miss=str(miss),null_continue=str(advance),null_expected=str(total))
