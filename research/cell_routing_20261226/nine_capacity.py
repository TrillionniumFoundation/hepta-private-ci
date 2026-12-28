"""A distribution-free upper bound on what the old empirical certificate can report."""
from fractions import Fraction as F
from hashlib import sha256
from math import ceil
from pathlib import Path
from types import ModuleType
import json
import sys

from massive_panel import body,require

BASE=Path(__file__).resolve().parent.parent
MODEL=BASE/"wsp_continuation_20261226_29b5"/"nine_readout"
SUPPORT=BASE/"wsp_continuation_20261225_3b67"/"paired_statistics"
PROGRAM="410e0078dba6f6f7cb64954e00410b89c84cca1669eaee1dac65ddb0dcb02a8f"
SUMMARY="3db41c81437f315226a2c7692ca66ce13d50fbff3f0852d24debc95fefcc800e"
BINDING="baa6f15f21df71fefc22ca28edd82b50adb28196251e009acf757a211a3bd606"


def fixed(path,pin):
    b=path.read_bytes()
    require(sha256(b).hexdigest()==pin,"identity")
    return b


def reference():
    path=MODEL/"nine_readout_statistics.py"
    m=ModuleType("_nine_v1")
    m.__file__=str(path)
    exec(compile(fixed(path,PROGRAM),str(path),"exec"),m.__dict__)
    return m


def original(m):
    config=json.loads(fixed(MODEL/"STATISTICAL_BINDING.json",BINDING))
    data=json.loads(fixed(MODEL/"PAIRED_STATISTICS.json",SUMMARY))
    engine=m.NineReadoutPairStatistics(SUPPORT,expected_pairs=config["expected_pairs"],
        evidence_scope=config["evidence_scope"],candidate_eta=m.COHORT_ETA_TEXT,
        candidate_bindings=config["candidate_bindings"])
    require(engine.binding==config==data["binding"] and data["pairs"]==512,"same design")
    require(data["interval_coordinates"]==109080 and m.GRID_PENALTY==F(1,2**38) and
            m.LOG_UPPER==20 and m.TAIL_MASS==F(1,20),"constants")
    return engine,data


def capacity(m,engine,cohort):
    u=engine.upper[cohort]
    delta=m.GRID_PENALTY
    t=engine.grid[cohort][-1]
    eta=F(m.COHORT_ETA_TEXT[cohort])
    require(eta<u<=t<u+delta,"last threshold")
    width=20*(u-eta)
    last=len(engine.grid[cohort])-1
    offsets=[last+i*(last+3) for i in range(len(m.GROUPS))]
    require(all(engine.widths[cohort][i]==width and engine.widths[cohort][i+2]==12
                for i in offsets),"source widths")
    require(all(engine.etas[cohort,law,c]==eta for law,c,_ in m.GROUPS),"eta")
    def bound(n):
        # The parent's positive part vanishes here. A nonnegative candidate
        # hinge and a nonnegative square-root radius can only lower the result.
        score=t-eta-delta-F(7*20,3*(n-1))*width
        numerical=engine.core.empirical_bernstein_lower(t-eta,F(0),width,m.LOG_UPPER,n)-delta
        require(score==numerical,"same arithmetic")
        return score
    first=1+ceil(7*20*width/(3*(t-eta-delta)))
    require(bound(first-1)<0<=bound(first),"minimal necessary count")
    return dict(support=str(u),threshold=str(t),eta=str(eta),width=str(width),necessary=first,
                caps={str(n):str(bound(n)) for n in (512,first-1,first)},covered=len(offsets))


def audit():
    m=reference()
    engine,record=original(m)
    caps={c:capacity(m,engine,c) for c in m.COHORTS}
    expected={(k,*r) for k in m.COHORTS for r in m.GROUPS}
    counts=dict.fromkeys(("mean","risk","calls","J"),0)
    for row in record["summaries"]:
        c=row["cohort"]
        key=(c,row["law"],row["candidate"],row["parent"])
        require(key in expected and row["independent_observations"]==512,"coverage")
        expected.remove(key)
        b={k:F(v) for k,v in row["lower_bounds"].items()}
        require(b["risk"]<=F(caps[c]["caps"]["512"])<0 and
                b["J"]==b["mean"]+b["risk"]/4+b["calls"]/100,"bound and objective")
        require(row["finite_sample_inequalities_pass"] is False,"original result")
        for k in counts:
            counts[k]+=int(b[k]<0)
    require(not expected and engine.verify_inputs_unchanged(),"all comparisons")
    return dict(source=PROGRAM,summary=SUMMARY,binding=BINDING,cohorts=caps,
                negative=counts,old_passes=0,
                equal_calls_cap_at_512=str(-F(7*12*20,3*511)))


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit())+b"\n")
