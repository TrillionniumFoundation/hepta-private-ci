"""Verify the precommitted gated comparisons and compute leave-one-source-out contrasts."""
from fractions import Fraction
import json

from disc_data import HERE,check,h,load,BASES,NAMES,FINAL


def audit(sub,n):
    rows=sub["totals"]
    check(len(rows)==132 and len(sub["accepted"])==128 and
          all(0<=x<=n//FINAL for x in sub["accepted"]),"operator count")
    for i,(hits,paid,net) in enumerate(rows):
        check(0<=hits<=n and 0<=paid<=n and net==16*hits-paid<=sub["clairvoyant"][2],"utility")
        if str(i) in sub["per_task"]:
            blocks=sub["per_task"][str(i)]
            check(len(blocks)==n//FINAL and list(map(sum,zip(*blocks,strict=True)))==[hits,paid,net]
                  and all(k==16*c-r and 0<=c<=FINAL and 0<=r<=FINAL for c,r,k in blocks),"per task")
    check(rows[0][1]==0 and rows[1][1]==n and
          sub["clairvoyant"][2]==16*sub["clairvoyant"][0]-sub["clairvoyant"][1],"fixed baselines")
    return rows


def main():
    lock=load(HERE/"disc_freeze.json")
    from disc_data import js
    from disc_freeze import choose,operators
    bounds=load(HERE/"disc_bound.json")
    partial=load(HERE/"three_masks.json")
    check(bounds["scale"]==20 and bounds["lock"]==h(js(lock)) and
          lock["archive"]==h((HERE/"disc_targets.json").read_bytes()),"action lock")
    versions,policies=operators(load(HERE/"disc_fit.json"))
    check(set(bounds["panels"])==set(lock["panels"])==set(NAMES[3:]),"targets")
    for name in ("wifi","image","wave"):
        check(lock["panels"][name]==partial["freeze"]["panels"][name] and
              bounds["panels"][name]==partial["bounds"]["panels"][name],"first three masks")
    scored=load(HERE/"disc_scores.json")
    check(scored["predictions"]==h((HERE/"disc_freeze.json").read_bytes()),"lock")
    for path,pin in lock["code"].items():
        check(pin==h((HERE/path).read_bytes()),"pinned contributor")
    panels={}
    stats={b:[] for b in BASES}
    for name in NAMES[3:]:
        item=scored["panels"][name]
        setup=lock["panels"][name]
        choice=setup["choice"]
        check(choice==choose(versions,policies,setup["scores"],setup["support"]*2*FINAL),
              "reconstruct all proposals")
        n=item["rows"]
        check(n==(setup["meta"]["tasks"]-setup["support"])*FINAL,"support")
        menu=choice["rows"]
        carried=[r["cross"][i] for i,r in enumerate(menu)]
        panels[name]={}
        for base in BASES:
            v=item["bases"][base]
            rows=audit(v,n)
            for i,row in enumerate(menu):
                checked=[sum(rows[k][j] for k in row["exact_random"]) for j in range(3)]
                check(checked==v["random_sum"][i],"replayed twenty choices")
                required={row["hold"],row["all_six"],*row["cross"],*row["exact_random"],
                          0,1,2,3,choice["exhaustive"]}
                check(set(map(str,required))<=set(v["per_task"]),"trace coverage")
            grid=[[rows[j][2] for j in m["cross"]] for m in menu]
            diag=[rows[j][2] for j in carried]
            latest=menu[3]
            expected=[sum(rows[j][i] for j in latest["exact_random"]) for i in range(3)]
            check(expected==v["random_sum"][3],"exact uniform")
            rivals=dict(never=0,always=1,constant=2,threshold=3,all_six=latest["all_six"],
                        exhaustive=choice["exhaustive"],unchanged=latest["hold"])
            deltas=dict(operator=Fraction(grid[3][3]-grid[3][0]),
                        uniform=Fraction(20*grid[3][3]-expected[2],20),
                        first=Fraction(diag[1]-diag[0]),second=Fraction(diag[2]-diag[1]),
                        third=Fraction(diag[3]-diag[2]),total=Fraction(diag[3]-diag[0]),
                        parent=Fraction(grid[3][0]-grid[0][0]),
                        interaction=Fraction(grid[3][3]-grid[3][0]-grid[0][3]+grid[0][0]))
            deltas.update({k:Fraction(diag[3]-rows[j][2]) for k,j in rivals.items()})
            check(deltas["total"]==deltas["parent"]+deltas["operator"],"path decomposition")
            gates=("operator","uniform","first","second","third","never","always","constant","threshold","all_six","exhaustive")
            predicted=bounds["panels"][name][base]
            check(n==predicted["rows"] and set(predicted["pairs"])==set(deltas)-{"interaction"},
                  "all sharp bounds")
            for k,r in predicted["pairs"].items():
                lo,hi=r["low"],r["high"]
                check(0<=r["informative"]<=min(predicted["disagreements"],r["changed"]) and
                      r["changed"]<=n and abs(r["net_more"])<=20*r["changed"] and
                      lo+hi==-2*r["net_more"] and
                      32*r["informative"]<=hi-lo<=640*r["informative"] and
                      lo<=20*deltas[k]<=hi,"pre-outcome sharp bound")
                if not r["changed"]:
                    check(not deltas[k],"same actions")
            tests={k:deltas[k]>0 for k in gates}
            panels[name][base]=dict(rows=n,passed=all(tests.values()),gates=tests,grid=grid,
                selected=rows[carried[3]],before=rows[menu[3]["cross"][0]],diagonal=diag,
                net_gain={k:str(x) for k,x in deltas.items()},uniform_twenty=expected,
                comparison={k:rows[j] for k,j in rivals.items()})
            stats[base].append({k:x/(16*n) for k,x in deltas.items()})
    summary={}
    for base,items in stats.items():
        summary[base]={}
        for k in items[0]:
            values=[i[k] for i in items]
            mean=sum(values)/len(values)
            deletions=[(sum(values)-x)/(len(values)-1) for x in values]
            summary[base][k]=dict(mean=float(mean),leave_one=[float(min(deletions)),float(max(deletions))],
                                  wins=sum(x>0 for x in values),losses=sum(x<0 for x in values))
    return dict(panels=panels,macro=summary,
                passed=all(m["passed"] for r in panels.values() for m in r.values()))


if __name__=="__main__":
    print(json.dumps(main(),indent=2,sort_keys=True))
