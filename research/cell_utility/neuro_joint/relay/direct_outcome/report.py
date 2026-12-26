import json
from pathlib import Path
from statistics import mean,median


HERE = Path(__file__).resolve().parent


def read(key):
    return json.loads((HERE/key).read_bytes())


def present(data):
    panels = data["panels"]
    print("success",data["success"])
    for k,p in panels.items():
        print(k,p["counts"],p["forecast"]["mix"]["unseen_masks"])
        print("fitted",[(a,round(v["fitted"]["brier"],6)) for a,v in p["forecast"].items()])
        print("mix",p["forecast"]["mix"])
        print("upper",[(a,round(v["interval"][1],6)) for a,v in p["contrasts"].items()])
    for model in next(iter(panels.values()))["forecast"]:
        print(model,[round(mean(p["forecast"][model][arm]["brier"] for p in panels.values()),6)
                     for arm in ("fitted","moved","constant")])
    for name in ("local","source","constant"):
        print(name,"wins",sum(p["contrasts"][name]["delta"]<0 for p in panels.values()),"adjusted",
              sum(p["contrasts"][name]["interval"][1]<0 for p in panels.values()))
    for k,p in panels.items():
        v = p["switch"]["mix"]["same"]
        print(k,p["other"],v["count"],"saved/lost",v["saved"],v["lost"],"unequal",v["unequal_masks"],
              v["changed_on_switch"],"turns",v["opening_on_switch"],v["second_turns"],
              v["avoided_original_turns"],"freq",v["frequency"])
        print("  base,always,gate,uniform,within,shift,local",
              *(round(v[key],5) for key in ("base","always","gate","uniform","within")),
              round(p["switch"]["mix"]["shift"]["gate"],5),round(p["switch"]["local"]["same"]["gate"],5))


def clock(record):
    print("wall/CPU s",*[round(x/1e9,4) for x in record["total"]])
    for field in (record["training"]["projection"],record["evaluation_projection"],record["scoring"]):
        print("stage",*[round(x/1e9,4) for x in field])
    for n in ("32","64"):
        clocks = [x["fitted"] for t in record["training"]["fits"].values()
                  for k,x in t.items() if k.endswith("16")== (n=="64")]
        print(n,[(key,[round(median(x[key][j] for x in clocks)/1e3,3) for j in (0,1)])
                 for key in clocks[0]])


if __name__=="__main__":
    present(read("results.json"))
    for file in ("timing.json","timing_repeat.json"):
        clock(read(file))
