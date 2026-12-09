"""Tighten each inactive risk-cap certificate without changing any frozen portfolio."""
import json
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np

from model import Portfolio
from solve import dyadic


def certify(source, policies, output):
    result={}
    frozen=json.loads(policies.read_bytes())
    for role,rec in frozen.items():
        model=Portfolio(source,role=="static")
        candidates=[(model.evaluate(v,True)[0],i) for i,v in enumerate(model.vertices)]
        minimum,i=min(candidates)
        vertex=model.vertices[i]
        value=model.evaluate(vertex,True)
        entries={}
        for cap,original in rec["caps"].items():
            if original["status"]!="feasible":
                continue
            x=np.array(list(map(F,original["policy"]["x"])),dtype=object)
            w,_,risk,_,c=model.evaluate(x,True)
            assert c<=134 and risk<=F(cap) and minimum<=w
            entries[cap]={"exact_continuous_global_inverse":str(minimum) if value[2]<=F(cap) else None,
                          "global_inverse_lower":str(minimum),"frozen_primal_inverse_upper":str(w),
                          "frozen_primal_gap_upper":float(w-minimum),"risk_at_continuous_vertex":float(value[2])}
        result[role]={"eligible_vertices":len(model.vertices),"continuous_minimizer_weights":model.weights(vertex).astype(str).tolist(),
                      "cap_certificates":entries}
    output.write_text(json.dumps(result,indent=2)+"\n")
    print({k:[v["frozen_primal_gap_upper"] for v in r["cap_certificates"].values()] for k,r in result.items()})


if __name__=="__main__":
    certify(*(Path(p) for p in sys.argv[1:]))
