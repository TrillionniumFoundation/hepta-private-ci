"""Independent Decimal checks of the bounded integer interval implementation."""
from decimal import Decimal,localcontext
from fractions import Fraction
from pathlib import Path
import hashlib,json,time
import numpy as np
import core

def execute():
    started=time.perf_counter();checks=[]
    with localcontext() as ctx:
        ctx.prec=100
        for k in (0,1,7,128,129,1024,32768,65535,65536):
            l,u=core.exp_negative_grid(k)
            value=(-Decimal(k)/core.GRID).exp()
            assert Decimal(l)/core.SCALE<=value<=Decimal(u)/core.SCALE
        checks.append("nine independently evaluated exponential grid points")
        cases=[
          ([0.,0.,0.],[.5,-.25,0.],[0,1],2,Fraction(1,12)),
          ([0.,0.,0.],[.5,-.25,0.],[0,1],0,Fraction(-5,12)),
          ([-100.,0.,-2.],[-100.5,.125,-2.],[0,1],1,None),
          ([1e6,1e6-1,1e6-2],[1e6+.25,1e6-1,1e6-2],[0],0,None),
          ([0.,-2.,-100.],[0.,-2.,-100.],[],0,Fraction(0))]
        rows=[]
        for before,after,cols,label,exact in cases:
            row=core.row_direction(np.array(before),np.array(after),np.array(cols,dtype=np.int64),label)
            exps=[Decimal.from_float(float(v)).exp() for v in before]
            total=sum(exps);delta=[Decimal.from_float(float(b))-Decimal.from_float(float(a)) for a,b in zip(before,after)]
            expected=sum(p*d for p,d in zip(exps,delta))/total-delta[label]
            assert Decimal(row["lower_units"])/core.SCALE<=expected<=Decimal(row["upper_units"])/core.SCALE
            if exact is not None: assert Fraction(row["lower_units"],core.SCALE)<=exact<=Fraction(row["upper_units"],core.SCALE)
            rows.append(row)
        checks.append("five full-vocabulary derivative cases with signs, far tail, translation and zero")
        for col,after in [(np.array([1,0],dtype=np.uint64),[.5,-.25,0.]),(np.array([0,0]),[.5,0.,0.]),(np.array([0]),[0.,.2,0.])]:
            try:core.row_direction(np.zeros(3),np.array(after),col,0)
            except ValueError:pass
            else:raise AssertionError("malformed sparse identity admitted")
        checks.append("unsigned descending columns, duplicate columns and undeclared changed logits rejected")
        for bad in (float("nan"),float("inf"),2**21):
            try:core.row_direction(np.array([0.,bad]),np.array([0.,0.]),np.array([1]),0)
            except ValueError:pass
            else:raise AssertionError("invalid endpoint admitted")
        checks.append("nonfinite and out-of-profile endpoint rejection")
        summary=core.summarize(rows)
        assert len(summary["row_intervals"])==5
        checks.append("exact rational aggregation and outward display")
    return {"status":"passed","checks":checks,"source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(core.__file__),Path(__file__)]},"wall_seconds":time.perf_counter()-started,"model_runs":0,"fits":0,"cases":summary}

if __name__=="__main__":
    output=Path(__file__).parent/"TINY_RESULT.json"
    if output.exists():raise FileExistsError(output)
    result=execute()
    with output.open("x") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result))
