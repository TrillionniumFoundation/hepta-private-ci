"""Monotone transformation of the simultaneous inverse-utility interval with a feasible reference range."""
from fractions import Fraction as F
import hashlib,json
from pathlib import Path
def solve():
    scale=10**15
    # last two entries are rounded outward in observations' original 3186-cluster one-shot exact interval.
    wlo,whi=F(-2139292222613,scale),F(-827653792116,scale)
    dcost=F(190-140,760);depth=F(3,16)
    ref_low=1/(2+dcost+depth);ref_high=1/(1+dcost+depth)
    # For improvement h=-DeltaW>0, f(h,w)=1/(w-h)-1/w increases in h and decreases in w.
    assert 0 < -whi <= -wlo < ref_low <= ref_high
    vals=(1/(ref_high+whi)-1/ref_high,1/(ref_low+wlo)-1/ref_low)
    low,high=vals;assert low>0 and high>low
    res={"computed_on":"Exact stored-original statistical readout 45d70b46f1e17857c7ecd04515e370620d725fa7fbc0af4cc8520b5216d220c7","assumptions":"Reference same deterministic cost 140 and exactly depth 3; external k in [0,1], positive public inverse utility; existing joint confidence event, not a new test.","formula":"W0 in [1/(2+50/760+3/16),1/(1+50/760+3/16)]; DeltaU=h/(W0*(W0-h)) increasing in h, decreasing in W0.","gross_reference_W_range":[str(ref_low),str(ref_high)],"DeltaU_exact_rational_endpoints":[str(v) for v in vals],"DeltaU_outward_over_1e15":[int(low*scale//1),int(-((-high*scale)//1))],"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    print(json.dumps(res,indent=2,sort_keys=True))
if __name__=="__main__":solve()
