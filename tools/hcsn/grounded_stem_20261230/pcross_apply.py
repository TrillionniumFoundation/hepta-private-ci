"""Optional post-seal fusion on the old acoustic evaluation fold and pinned image counts."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import pacoustic_data as d
import pacoustic_score as s

PINS = {
    "margin_dev_results.json":"b67430625a94f67baee813a4572dc6bc804aaa9a9a8ccb880d1c1669e48c70b3",
    "margin_transfer_results.json":"b251cb46c130fcc1078550c7cd12114f33a99e35c6b8e5ff1a61820a4c754cc9",
    "pcross_plan.json":"a60a9f093f8ecf65e33b67bbb2ced32b78faeeff08b4b3de119223eff4c610d0",
    "pcross_results.json":"33ccfe3959036e90392f2e7f2ebbcbfac19499c211e696e6fed448f00e595171",
    "pcross_budget.json":"636eedf5a4e9e5ff40b07bd890e37b3b4f6d0ec0793d8d4390102ca6eb51c6b8",
}


def read(name):
    return d.checked(HERE/(name+".json"),PINS[name+".json"])


def reports(records,table,weights,plan):
    bins=[table["routes"][t]["visual"]["true_by_pred_then_reject"] for t in plan["levels"]]
    ns=list(map(sum,bins[0]))
    d.need(all(list(map(sum,b))==ns for b in bins),"visual counts")
    n=sum(ns)
    denom=[sum(ns[y] for y,r,z in records if y>=0),sum(n-ns[y] for y,r,z in records if y>=0),
           sum(n for y,r,z in records if y<0)]
    d.need(sum(denom)==n*len(records) and min(denom)>0,"counts")
    result={}
    for tag,w in weights.items():
        result[tag]={}
        for arm in ("raw","openmic","initial","joint","protected","guarded"):
            good=[0]*10
            wrong=conflict=other=issued=0
            for y,r,z in records:
                p=z[arm]
                if p<0:
                    continue
                v,k=w[p]
                vote,gap=r["old"][2],r["old"][4]
                if k>0 and (not vote or gap<plan["audio"][k]):
                    continue
                col=[row[p] for row in bins[v]]
                total=sum(col)
                issued+=total
                if y<0:
                    other+=total
                    continue
                conflict+=total-col[y]
                if y==p:
                    good[p]+=col[y]
                else:
                    wrong+=col[y]
            d.need(sum(good)+wrong+conflict+other==issued,"accounting")
            result[tag][arm]=dict(correct=sum(good),digits=sum(x>0 for x in good),matched_wrong=wrong,
                conflict=conflict,unknown=other,all_error=wrong+conflict+other,
                balanced10=(sum(good)-10*wrong)/denom[0]-10*(conflict/denom[1]+other/denom[2]))
    return dict(denominator=denom,arms=result)


def run(path,cache,pin,out,receipt):
    proof=json.loads(receipt.read_bytes())
    d.need(proof["version"]==1 and proof["cache"]==d.file_sha(pin),"run binding")
    model=d.checked(out/"model.json",proof["model"])
    pred=d.checked(out/"predictions.json",proof["predictions"])["valid"]
    rows=d.load(cache,pin)["valid"]
    buckets,y=d.split(path,rows,stage="score")
    d.need(set(model["arms"])==set(s.ARMS) and len(y)==proof["counts"]["valid"],"denominators")
    records=[]
    for i,z in zip(y,pred,strict=True):
        r=rows[i]
        records.append((y[i],r,s.verify(r,z,model["arms"])))
    plan=read("pcross_plan")
    weights=read("pcross_results")["weights"]
    choices={k:weights[k] for k in ("main","robust","vote")}
    choices.update(read("pcross_budget")["weights"])
    panels={n:reports(records,read(k),choices,plan)
            for n,k in (("USPS","margin_dev_results"),("UCI","margin_transfer_results"))}
    return dict(schema="pcross.apply.v1",acoustic_predictions=proof["predictions"],model=proof["model"],
                held=len(records),panels=panels)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
