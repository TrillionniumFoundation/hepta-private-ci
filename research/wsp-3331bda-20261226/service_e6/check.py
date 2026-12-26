"""Check archived interval identities and summaries. No model or data download."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json


def check():
    here = Path(__file__).resolve().parent
    old = json.loads((here/"results.json").read_bytes())
    new = json.loads((here/"fresh.json").read_bytes())
    assert old["development"]==new["development"]
    original = json.loads((here.parent/"risk_e6/results.json").read_bytes())
    assert old["prior_pins"]==new["prior_pins"]
    for file,pin in old["prior_pins"].items():
        assert sha256((here.parent/"risk_e6"/file).read_bytes()).hexdigest()==pin
    assert sha256((here/"service.py").read_bytes()).hexdigest()==old["source"]["sha256"]==new["source"]["sha256"]
    assert not old["smoke"] and not old["fresh"] and not new["smoke"] and new["fresh"]
    def verify(c,n):
        cells=c["cells"]
        assert cells[0][0]==-10**8 and cells[-1][1]==3*10**8
        assert all(x[0]<x[1] for x in cells)
        assert all(x[1]==y[0] for x,y in zip(cells,cells[1:]))
        assert c["bound_denominator"]==n*10**8
        lo=F(c["j_lower_trillionths"],10**12)
        hi=F(c["upper_exact"])
        assert F(max(x[2] for x in cells),n*10**8)==hi
        assert 0<=hi-lo==F(c["gap_upper_exact"])
        return lo,hi
    verify(old["development"],16)
    for label,panel in old["panels"].items():
        o=original["panels"][label]
        assert panel["public_sha256"]==o["public_sha256"]!=new["panels"][label]["public_sha256"]
        assert panel["policy_sha256"]["e6"]==o["plans"]["e6"]
        for law in ("learned","nominal"):
            result=panel[law]["analysis"]
            a=verify(o["laws"][law]["full"],64)
            b=verify(result["service"],64)
            h=verify(o["laws"][law]["restricted"],64)
            assert a[0]>b[1] and b[0]>h[1]
            for name,x,y in (("abstention",a,b),("label",b,h),("total",a,h)):
                assert list(map(F,result["decomposition"][name]))==[x[0]-y[1],x[1]-y[0]]
            for record in (panel,new["panels"][label]):
                for key,row in record[law].items():
                    if key=="analysis":
                        continue
                    assert row["completion"]==1
                    q=row["metrics"]
                    assert abs(q["mean"]-.25*q["pooled_CVaR95"]-.01*q["calls"]-q["J"])<1e-12
                    assert row["finite_cohort_pass"] == (
                        all(row["within"].values()) and row["delta"]["J"]>0)
                    if key in ("suffix","dual_reference") or (key=="single_screen" and law=="learned"):
                        assert row["stop_loss_violations"]==0
    print("Validated service bounds, paired panel identities, completion and budget aggregates.")

if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    check()
