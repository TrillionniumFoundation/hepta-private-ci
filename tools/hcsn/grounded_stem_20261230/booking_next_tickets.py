"""Zero-fill-free adapter of synthetic independent reference approvals into offline tickets."""
from pathlib import Path
from booking_desk_gate import lines,canonical,grants,SLOTS,decide
from booking_next import REFERENCE,pin
import argparse,json
from bitod_eval import require


def issue(file):
    refs=lines(file,REFERENCE)
    result=[]
    for i,r in enumerate(refs):
        y=r["expected"]
        require(i==r["row"] and type(y["commit"]) is bool,"reference")
        if y["commit"]:
            result.append(dict(row=i,epoch=1,scope="draft_only",start=0,stop=2,details={k:y[k] for k in SLOTS}))
    require(len(grants(result))==64,"invalid authorization")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reference",type=Path)
    a=p.parse_args()
    for row in issue(a.reference):
        print(canonical(row))
