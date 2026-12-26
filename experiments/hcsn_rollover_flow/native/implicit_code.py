"""Sharp alphabets for asynchronous two-read mode recovery."""
from fractions import Fraction as Q
import itertools
import json
from pathlib import Path
import sys

from implicit import tube
from native import relay_check


def run():
    assert __debug__
    tube.smooth()
    report=json.loads((Path(__file__).parent/"relay_verification.json").read_text())
    assert all(report[k]==v for k,v in relay_check.verify().items())
    assert [r["claim"] for r in report["checks"] if r["status"]=="proved"]==[
        "core_admission","encoding_check","lowering_refinement"]
    gate=relay_check.check_source()
    codes={}
    for base,quiet in ((2,0),(3,1)):
        n=0
        for a,b,c,d in itertools.product(range(base),repeat=4):
            f=not a==b==quiet
            g=not c==d==quiet
            assert gate((a,b,c,d,quiet,quiet))==(f!=g)
            n+=1
        codes[str(base)]=n
    # A fixed quiet band separates both modes with strict rounding room.
    margin=Q(".0145")
    assert tube.REST_S/(1-tube.REST_S)+tube.READ_ERROR < margin
    assert margin < Q(32,1032)-tube.READ_ERROR
    # Actual high trajectory from rest with one write, then no other inputs.
    cur=(Q(0),tube.R0,[])
    seq=[(0,0)]
    for i in range(1,252):
        cur=tube.push(cur,Q("-.5") if i==1 else 0,0)
        seq.append(tube.extent(cur))
    near=(141,213)
    common=Q('.006')
    assert 0<common<tube.READ_ERROR
    log=[]
    for i in near:
        a,b=seq[i]
        assert 0<a<=b<1 and b/(1-b)<common+tube.READ_ERROR
        log.append([i,float(a),float(b)])
    rows=[]
    for lag in tube.LAGS:
        # Either near-zero reading can be reported as +.006, also possible at rest.
        # The other reading has both signs, whether it occurs earlier or later.
        before,after=[[seq[i+offset] for i in near] for offset in [-lag,lag]]
        assert near[0]-lag>=103
        assert before[0][0]>0 and before[1][1]<0
        assert after[0][1]<0 and after[1][0]>0
        rows.append(dict(lag=lag,prior_positive=float(before[0][0]),prior_negative=float(before[1][1]),
                         later_negative=float(after[0][1]),later_positive=float(after[1][0])))
    return dict(near=log,common=float(common),code_cases=codes,sign_bounds=rows)


if __name__=="__main__":
    record=run()
    file=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        file.write_text(json.dumps(record,indent=2)+"\n")
    assert json.loads(file.read_text())==record
    print(record)
