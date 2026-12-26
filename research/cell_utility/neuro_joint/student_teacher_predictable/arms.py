"""A finite family of nonnegative multipliers and conservative integer logs."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..student_teacher_anytime import train as source
from ..student_teacher_compact import codec
from ..student_teacher_evidence import scales

a,b,check = source.r.a,source.b,source.check
MODE = codec.models()[0]
ALPHABET = MODE.alphabet
RATES = (224,232,240,244,248,252,255)
UNIT = 1<<32
FIX = RATES.index(240)
N = 512
PREFIX = 32
PEOPLE = 48
BLOCKS = N//PREFIX
PRIOR = (15,0,0,0,1)
HERE = Path(__file__).parent
FILES = ("PLAN.md","arms.py","test_arms.py","../student_teacher_anytime/certificate.json",
         "../student_teacher_anytime/online.py","../student_teacher_compact/codec.py",
         "../student_teacher_compact/lower.json","../student_teacher_evidence/scales.py")


def digest(data):
    return sha256(data).hexdigest()


def identity():
    posted = json.loads((source.HERE/"certificate.json").read_bytes())
    check(posted["files"]==source.cert.identity())
    check(MODE.id==0 and codec.MODES[0]==a.PRE and ALPHABET==(0,1,2,3,6))
    return {name:digest((HERE/name).read_bytes()) for name in FILES}


def multiplier(rate,code):
    check(rate in RATES and code in ALPHABET)
    q,r = F(rate,256),a.RATIOS[code]
    check(a.Q0<q<1)
    if r is None:
        return (1-q)/(1-a.Q0)
    return (q+(1-q)*r)/(a.Q0+(1-a.Q0)*r)


@lru_cache
def directed(x):
    check(x>0)
    y = F(x)
    power = 0
    while y<1:
        y *= 2
        power -= 1
    while y>=2:
        y /= 2
        power += 1
    lo,hi = scales.enclosure(y)
    a0,a1 = scales.enclosure(F(2))
    l,r = sorted((power*a0,power*a1))
    x0,x1 = (lo+l)*UNIT,(hi+r)*UNIT
    check(x0//1==x1//1)
    return x0//1


TARGET = directed(F(a.BUDGET))


@lru_cache
def weights():
    result = np.array([[directed(multiplier(k,j)) for j in ALPHABET] for k in RATES],dtype=np.int64)
    check((N+sum(PRIOR)+15*PREFIX)*int(np.max(np.abs(result)))<2**63)
    check(int(np.max(result))*PREFIX<TARGET and TARGET==scales.create(32).threshold)
    check(tuple(result[FIX])==tuple(scales.create(32).down[k] for k in ALPHABET))
    check(int((result@np.asarray(PRIOR)).argmax())==FIX)
    result.setflags(write=False)
    return result


def certificate():
    files = identity()
    posted = json.loads((source.HERE/"certificate.json").read_bytes())["audit"]
    prior = posted["modes"][a.PRE]["moments"]
    check(len(prior)==132 and posted["vertices"]==81)
    data = {}
    for index,rate in enumerate(RATES):
        scale = (F(rate,256)-a.Q0)/(a.Q1-a.Q0)
        check(scale>0)
        factors = tuple(multiplier(rate,j) for j in ALPHABET)
        for code,z in zip(ALPHABET,factors,strict=True):
            check(z>0 and z==1+scale*(a.FACTORS[code]-1))
        moments = []
        for row in prior:
            m,y = (1+scale*(F(t)-1) for t in row)
            check(0<y<=m and a.Q0*m+(1-a.Q0)*y==1)
            moments.append((m,y))
        blind = max(range(len(moments)),key=lambda j:moments[j][0])
        color = max(range(len(moments)),key=lambda j:moments[j][1])
        private = a.Q0*moments[blind][0]+(1-a.Q0)*moments[color][1]
        check(private>1)
        # Invalid if allowed to choose a stake after observing the current intent.
        hidden = a.Q0*(F(255,256)/a.Q0)+(1-a.Q0)*(1-F(224,256))/(1-a.Q0)
        check(hidden==F(287,256))
        data[str(rate)] = dict(scale=str(scale),factors=list(map(str,factors)),
                               logs=weights()[index].tolist(),max_blind=str(moments[blind][0]),
                               max_color=str(moments[color][1]),private_selection=str(private),
                               private_teacher=[blind,color])
    check(max(multiplier(r,0) for r in RATES)**PREFIX<a.BUDGET)
    # Fixed teacher zero. On the boundary the only ambiguous pre-feedback class has r=1/16.
    color_only = (1-a.Q0)*F(95,96)
    after = 1+color_only*(multiplier(224,6)-multiplier(255,6))
    check(after>1)
    return dict(files=files,target=TARGET,unit=UNIT,prior=PRIOR,alphabet=ALPHABET,
                posthoc_pre_feedback=str(after),
                max_count=N+sum(PRIOR)+15*PREFIX,teachers=len(prior),checked_moments=len(prior)*len(RATES),
                current_intent_selection=str(hidden),rows=data)


if __name__=="__main__":
    print(json.dumps(certificate(),indent=2,sort_keys=True))
