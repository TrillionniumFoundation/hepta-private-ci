"""One-sided lower bounds in both directions, with a fail-closed tie."""
from collections import Counter
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ONE = 1 << 32
CAP = 200*ONE
LEVELS = (1,2,4,8,12)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def step_ref(w, encoded, bound, stake):
    if not (0<=w<=CAP and 1<=bound<=4096 and 1<=stake<=12 and 0<=encoded<=2*bound):
        return CAP+1
    return min(CAP, (w*(16*bound+stake*(encoded-bound)))//(16*bound))


class Evidence:
    def __init__(self,folder):
        manifest = json.loads((HERE/"evidence_build.json").read_bytes())["modules"]
        self.entries = {}
        self.calls = Counter()
        for name,n in (("evidence_tick",4),("evidence_verdict",6)):
            path = (folder/(name+".so")).resolve(strict=True)
            check(sha256(path.read_bytes()).hexdigest()==manifest[name]["shared_sha256"],"kernel pin")
            f = getattr(ct.CDLL(str(path)),name)
            f.argtypes = [ct.c_uint64]*n
            f.restype = ct.c_uint64
            self.entries[name] = f

    def tick(self,w,e,m,k):
        self.calls["ticks"] += 1
        got = self.entries["evidence_tick"](w,e,m,k)
        check(got==step_ref(w,e,m,k),"Q32 step")
        return got

    def verdict(self,vector,left):
        check(len(vector)==5,"exact width")
        expected = (3 if not (0<=left<=4096 and all(0<=v<=CAP for v in vector))
                    else 1 if sum(vector)>=CAP else 0 if left else 2)
        self.calls["verdicts"] += 1
        got = self.entries["evidence_verdict"](*vector,left)
        check(got==expected,"verdict")
        return got


class Duel:
    def __init__(self,kernel,bound,limit):
        check(type(bound) is int and 0<bound<=4096 and type(limit) is int and
              0<limit<=4096, "decision domain")
        self.kernel = kernel
        self.bound = bound
        self.left = limit
        self.values = [[ONE]*5,[ONE]*5]
        self.state = "continue"

    def push(self,delta):
        check(self.state=="continue" and type(delta) is int and abs(delta)<=self.bound,
              "late or invalid observation")
        self.state = "interrupted"
        self.left -= 1
        outcomes = []
        for sign,vector in zip((1,-1),self.values,strict=True):
            encoded = self.bound+sign*delta
            for i,k in enumerate(LEVELS):
                v = self.kernel.tick(vector[i],encoded,self.bound,k)
                check(v<=CAP,"tick refused")
                vector[i] = v
            code = self.kernel.verdict(vector,self.left)
            check(code<3,"invalid evidence")
            outcomes.append(code)
        promote, reject = outcomes
        self.state = ("adopt" if promote==1 and reject!=1 else
                      "reject" if reject==1 and promote!=1 else
                      "hold" if promote==1 or self.left==0 else "continue")
        return self.state


def verify(folder):
    lib = Evidence(folder)
    for w in (0,1,ONE-1,ONE,ONE+1,CAP-1,CAP,CAP+1,(1<<64)-1):
        for b in (0,1,36,105,4096,4097):
            for k in (0,1,2,3,4,8,12,13):
                for x in (0,b,2*b,2*b+1,(1<<64)-1):
                    lib.tick(w,x,b,k)
    for index in range(5):
        for w in (0,ONE,CAP-1,CAP,CAP+1,(1<<64)-1):
            vector = [0]*5
            vector[index] = w
            for left in (0,1,4096,4097):
                lib.verdict(vector,left)
    for k in range(-1,2):
        lib.verdict([CAP//5+k]+[CAP//5]*4,0)
        lib.verdict([CAP//5+k]+[CAP//5]*4,1)
    boundary_calls = dict(lib.calls)
    rng = random.Random(6122408)
    counts = Counter()
    checked = 0
    for m in (1,36,105,4096):
        for j in range(30):
            d = Duel(lib,m,128)
            exact = [[Fraction(1)]*5 for _ in range(2)]
            for i in range(128):
                delta = (m if j==0 else -m if j==1 else 0 if j==2 else rng.randint(-m,m))
                state = d.push(delta)
                for r,sign in enumerate((1,-1)):
                    for ix,k in enumerate(LEVELS):
                        exact[r][ix] *= Fraction(16*m+sign*k*delta,16*m)
                        check(d.values[r][ix] <= exact[r][ix]*ONE,"overstates evidence")
                        checked += 1
                if state != "continue":
                    if state in ("adopt","reject"):
                        check(sum(exact[int(state=="reject")])>=200,"premature")
                    counts[state] += 1
                    try:
                        d.push(0)
                    except ValueError:
                        break
                    raise AssertionError("extra read")
    check(sum(counts.values())==120 and min(counts[k] for k in ("adopt","reject","hold"))>0,"paths")
    return dict(seed=6122408,boundary_calls=boundary_calls,calls=dict(lib.calls),paths=dict(counts),
                exact_coordinate_comparisons=checked,overstatements=0,early_crossings=0)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
