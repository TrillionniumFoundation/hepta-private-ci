"""A bounded failure outside an HIA convex row, before native execution."""
import json
import numpy as np
from internal_memory import CFG,check,forward,S


def diagnose():
    data={}
    for name,dtype in (("fp32","<f4"),("fp64","<f8")):
        raw=forward.coefficients(np.array([-200.],dtype=dtype),np.zeros(1,dtype=dtype),CFG)
        coeff=np.rint(np.stack(raw)*S).astype("<i8")[:,0]
        excess=int(coeff[3]+coeff[4])-S
        data[name]=dict(q38=coeff.tolist(),ready_excess=excess,admitted=excess<=0)
    # The low plateau has an exact unit-DC ready update in real arithmetic.
    check(not data["fp32"]["admitted"] and data["fp64"]["ready_excess"]==0,"numeric profile changed")
    return data


if __name__=="__main__":
    print(json.dumps(diagnose(),indent=2))
