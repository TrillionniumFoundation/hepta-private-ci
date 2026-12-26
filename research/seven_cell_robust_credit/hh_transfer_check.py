"""Trace every transfer action and separate household specialization from refitting."""
from collections import Counter
import json
from pathlib import Path
import sys

from exchangeable_stability import sensitivity
from household_check import result
from retention_check import raw_table
from weekly_verify import HERE,read_json,prices,require,fingerprint

ARMS = "GHQJFL"
RELATED = dict(G="G_original",H="H_original",Q="G_both",J="H_both",F="flat_original",L="slow")
PRIOR = dict(G="G",F="flat",L="slow")


def models(frozen,arm):
    records = []
    for item in frozen["records"]:
        views = item["chosen"] if arm in "HJ" else [PRIOR.get(arm,item["gepa"])]*37
        if arm=="Q":
            views = [item["gepa"]]*37
        records.append(dict(item,chosen=views))
    return dict(frozen,records=records)


def compare(rows):
    require(len(rows)==30,"experiments")
    totals = {s:Counter() for s in ARMS}
    for r in rows:
        require(len({r[s]["reads"] for s in ARMS})==1,"quota")
        for s in ARMS:
            totals[s].update(r[s])
    def change(k,left,right):
        return totals[left][k]-totals[right][k]
    effects = {}
    for k in ("loss","hits"):
        a,b = change(k,"J","Q"),change(k,"H","G")
        effects[k] = dict(joint_household=a,raw_household=b,interaction=a-b,
                          train_group=change(k,"Q","G"),train_household=change(k,"J","H"))
    gain = {s:sensitivity([dict(r,H_both=r["J"]) for r in rows],s) for s in ARMS if s!="J"}
    checks = {s:v["total"][0]>0 and v["total"][1]>=0 for s,v in gain.items()}
    checks.update(wins=gain["G"]["wins"]>=24,periods=all(v>0 for v,h in gain["G"]["full_periods"]))
    return dict(totals=totals,effects=effects,comparisons=gain,checks=checks,passed=all(checks.values()))


def check(root,parts):
    frozen = read_json("hh_transfer_fits.json")
    period = []
    rows = []
    for w in range(3):
        planned = frozen[str(w)]
        source = read_json(f"retention_results{w}.json")
        require(planned["prior"]==source["training"],"original training")
        terms = prices(raw_table(parts,w,"A",140))
        c = raw_table(parts,w,"C",168)
        bills = {}
        scores = {}
        hits = {}
        for arm in ARMS:
            group,choices,record = result(root,w,arm,models(planned,arm),terms,c)
            if arm in PRIOR:
                require([r[PRIOR[arm]] for r in source["groups"]]==group,"old totals")
                require(record["paid"]==source["traces"][PRIOR[arm]],"old responses")
            bills[arm],scores[arm],hits[arm] = record,group,choices
        require(len({x["inputs"] for x in bills.values()})==1,"visible inputs")
        changes = {k:Counter() for k in ARMS if k!="J"}
        for k in changes:
            for j,(base,hit,loss) in hits[k].items():
                picked,correct,fee = hits["J"][j]
                swaps = sum(a!=b for a,b in zip(base,picked,strict=True))
                require(sum(base)==sum(picked) and swaps%2==0,"weekly parity")
                changes[k].update(swaps=swaps//2,changed=int(swaps!=0),loss=fee-loss,hits=correct-hit)
            for sign in ("loss","hits"):
                require(changes[k][sign]==sum(a[sign]-b[sign] for a,b in
                                               zip(scores["J"],scores[k],strict=True)),"paired change")
        period.append(dict(wave=w,bills=bills,changes=changes))
        rows.extend({s:scores[s][j] for s in ARMS} for j in range(10))
    other = []
    for i,trial in enumerate(read_json("exchangeable_trials.json")["groups"]):
        w,g = divmod(i,10)
        require([trial["wave"],trial["group"]]==[w,g],"other homes")
        slow = read_json(f"coverage_results{w}.json")["groups"][g]["slow"]
        other.append({s:slow if s=="L" else trial["results"][key] for s,key in RELATED.items()})
    return dict(waves=period,rows=rows,transfer=compare(rows),earlier_development=compare(other),
                train=fingerprint(HERE/"hh_transfer_fits.json"))


if __name__=="__main__":
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
