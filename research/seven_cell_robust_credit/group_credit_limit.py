from group_credit_review import ARMS,FIXED,MENU,WEIGHTS,bounds,cases,evidence,total
import json
def limits(label):
    groups = evidence(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda a:(total(rows,a,0),-total(rows,a,1),a))
    for r,g in zip(rows,groups,strict=True):
        r["E"] = r[g["best"]]
        g["all"] = MENU
    return bounds(rows,groups,"all",best)

if __name__=="__main__":
    print(json.dumps({k:limits(k) for k in ("retention","coverage")},sort_keys=True,indent=2))
