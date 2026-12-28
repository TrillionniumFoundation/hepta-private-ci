"""Open outcomes only after verifying the complete precommitted forecast roster."""
import json
from pathlib import Path
import sys

from room_data import HERE, PRICES, Q, SIZES, TEST, check, digest, encode, items
from room_forecast import ARMS, load_policy


def preflight(folder,index):
    data = {}
    for name in TEST:
        for fee in PRICES:
            for arm in ARMS:
                key = f"{name}-{fee}-{arm}.json"
                raw = (folder/key).read_bytes()
                rows = json.loads(raw)
                rec = index["files"][name]["records"][key]
                check(rec["pin"]==digest(raw) and len(rows)==SIZES[name]==rec["rows"]
                      and sum(r[1] for r in rows)==rec["reads"],"forecast identity")
                data[name,fee,arm] = rows
    return data


def score(source,rows,policy,price,arm):
    action = policy["rules"][str(price)]
    loss = correct = changes = paid0 = paid1 = 0
    for j,(x,z,y) in enumerate(source):
        p,read,light,k = rows[j]
        first = j%2==0
        if first:
            a = x
            taken = arm=="first"
            if arm in {"myopic","two","forget"}:
                m = "m" if j==len(rows)-1 or arm=="myopic" else "f"
                taken = action[m+str(a)]
            paid0 += taken
            hold = z if taken else None
            expected = f"b{a}{z}" if taken else f"a{a}"
        else:
            changes += int(y!=source[j-1][2])
            taken = False
            if hold is None:
                if arm in {"myopic","two","forget"}:
                    taken = action[f"s{a}{x}"]
                else:
                    taken = arm=="second"
            paid1 += taken
            expected = f"d{a}{x}{z}" if taken else f"c{a}{x}"
            if arm!="forget" and hold is not None:
                expected = f"e{a}{hold}{x}"
        check(int(taken)==read and light==(z if taken else None) and
              k==expected and p==policy["probs"][expected] and 0<=p<=Q,"decision audit")
        loss += (p-Q*y)**2
        correct += (2*p>=Q)==bool(y)
    total = loss+(paid0+paid1)*price*Q
    n = len(rows)
    return dict(first=paid0,second=paid1,correct=correct,accuracy=correct/n,
                transitions_in_pairs=changes,brier_q44=loss,cost_q44=total,
                brier=loss/(Q*Q*n),paid=total/(Q*Q*n))


def run(archive,store,freeze):
    pin,t = load_policy()
    frozen = json.loads(freeze)
    check(frozen["policy"]==pin,"policy")
    forecasts = preflight(store,frozen)
    report = {}
    passed = True
    for name in TEST:
        data = [(x,z,int(row[-1])) for x,z,row in items(archive,name)]
        check(all(y in (0,1) for x,z,y in data),"labels")
        check(digest(encode([[x,z] for x,z,y in data]))==frozen["files"][name]["features"],"feature join")
        report[name] = dict(rows=len(data),positive=sum(y for x,z,y in data),
                            switches=sum(a[2]!=b[2] for a,b in zip(data,data[1:])),prices={})
        for p in PRICES:
            scores = {arm:score(data,forecasts[name,p,arm],t,p,arm) for arm in ARMS}
            base = ("never","first","second")
            best = min(base,key=lambda k:scores[k]["cost_q44"])
            beats = all(scores["two"]["cost_q44"]<scores[k]["cost_q44"] for k in (*base,"myopic"))
            if p==Q//32:
                passed &= beats
            report[name]["prices"][str(p)] = dict(scores=scores,best_static=best,beats_all=beats)
    return dict(forecasts=digest(freeze),panels=report,primary_passed=passed,
                policy=pin,risks=t["risks"],choices=t["choices"],mismatches=t["disagreements"])


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],Path(sys.argv[2]),(HERE/"room_frozen.json").read_bytes()),
                     sort_keys=True,indent=2))
