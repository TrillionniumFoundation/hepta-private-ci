"""Verify every score and the previously unobserved tail directly on the B arrays."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from group_credit import fit,first,second
from group_credit_check import loss
from group_complete_review import MENU,expanded
from price_dual_check import terms
from weekly_verify import read_json,require


def check_phase(root,label,w,groups):
    load = first if label=="retention" else second
    source = read_json(f"group_credit_{label}{w}.json")
    target = read_json(f"group_complete_{label}{w}.json")
    a,b = [load(root/label/"parts",w,k,n) for k,n in [("A",140),("B",112)]]
    price = {col:terms(seq) for col,seq in a.items()}
    scores,_,artifact,prediction = fit(a,b,price)
    require(artifact==source["models"] and prediction==source["predictions"],"same models")
    count = Counter()
    for i,g in enumerate(groups):
        current = target["groups"][i]
        checks = []
        for k in MENU:
            weekly = []
            for j in (0,1,2):
                paid = 0
                for h,col in enumerate(range(1+i,371,10)):
                    pos = (j+1)*28
                    p,cut = price[col]
                    task = (b[col][pos-28:pos],p,cut,col,pos)
                    amount = loss(scores[i][k][h,j].tolist(),task,b)
                    checks.append(amount)
                    paid += amount
                    count["scores"] += 1
                    count["previously_missing"] += int(k in current["added"] and j==2)
                weekly.append(paid)
            require(weekly==g["early"][k]+[g["tail"][k]],"three weeks")
        digest = sha256(json.dumps(checks,separators=(",",":")).encode()).hexdigest()
        require(len(checks)==1998 and digest==current["trace"],"task order")
    return count


if __name__=="__main__":
    result = {}
    for label in ("retention","coverage"):
        records,stats = expanded(label)
        result[label] = sum((check_phase(Path(sys.argv[1]),label,w,records[10*w:10*w+10])
                             for w in range(3)),Counter())
        require(result[label]["scores"]==59940 and
                result[label]["previously_missing"]==stats["completion"],"coverage")
    print(json.dumps(result,sort_keys=True,indent=2))
