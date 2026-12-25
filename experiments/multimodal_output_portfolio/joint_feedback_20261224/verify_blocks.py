"""Check the benchmark design, batched calls and aggregate counts against original receipts."""
from statistics import median
from hashlib import sha256
from pathlib import Path
import json

from verify_spoken import read,sha,sources,require
from holdbatch_work import workload


def verify():
    h=read("holdbatch-build.json")
    e=read("holdback-build.json")
    cases=workload()
    payload=json.dumps(cases,separators=(",",":"))+"\n"
    require(sha256(payload.encode()).hexdigest()==h["workload"] and sha("holdbatch.hia")==h["source"] and
            len(cases["cases"])==343 and h["catalog"]==e["catalog"] and h["installation"]==e["installation"]
            and h["profiles"]==e["profiles"] and h["objective"]==sha("objective.json"))
    cost=Path("cost.json").read_bytes().replace(b"1260",b"1029")
    require(h["cost"]==sha256(cost).hexdigest() and h["backend"]=="hia-direct" and h["core_admitted"] and
            not h["adopted"] and h["bytes"]==13720 and len(bytes.fromhex(h["shared"]))==32)
    require([v["claim"]for v in h["checks"]]==["core_admission","encoding_check","lowering_refinement"]
            and all(v["status"]=="proved" and not v["global_safety_proved"]
                    and not v["execution_authority_granted"] for v in h["checks"]))
    for file,times,key,groups,columns,count in (
            ("debit-timing.json","ns","medians","measurements",4,24),
            ("block-timing.json","durations","median_ns","rows",10,20)):
        q=read(file)
        sources(q)
        require(q["generated_numbers_only"] and len(q[groups])==6 and q["clock"]=="thread_cpu")
        for v in q[groups]:
            require(v["refusal"]==(v["length"]>v["visited"]) and 0<v["visited"]<=v["length"] and
                    len(v[key])==columns and list(map(median,v[times]))==v[key] and
                    all(len(r)==count and min(r)>0 for r in v[times]))
            if columns==10:
                a=v["links"]
                require(a[:5]==a[5:] and a[0]==v["visited"] and v["widths"]==[1,16,64,256,v["length"]])
                for width,visits in zip(v["widths"],a[:5],strict=True):
                    blocks=(v["visited"]+width-1)//width
                    require(blocks<=visits<=blocks+((width-1).bit_length() if v["refusal"] else 0))
    require(len(workload(True)["cases"])==q["workload"]==729 and q["comparisons"]==21216
            and q["insufficient"]==19956)
    for phase in ("training","evaluation"):
        p=read("block-"+phase+".json")
        sources(p)
        ref=read("exposure-"+phase+".json")
        require(p["phase"]==phase and p["n"]==8 and p["clock"]=="thread_cpu" and p["repeats"]==8)
        n=[sum(r[x] for rows in ref["offers"].values() for r in rows) for x in ("offers","partial")]
        for k,t in enumerate(("success","failure")):
            for tag in ("scalar","hia64","c64"):
                v=p["stats"][tag][k]
                require(v["orders"]==n[k] and v["coordinates"]==ref["calls"][t] and v["ns"]>0)
                if tag=="scalar":
                    require(v["links"]==v["coordinates"])
                else:
                    require(v["links"]==p["stats"]["hia64"][k]["links"] and
                            v["coordinates"]/64<=v["links"]<=v["coordinates"]/64+k*7*n[k])
            print(phase,t,[(tag,round(rows[k]["ns"]/p["repeats"]/rows[k]["coordinates"],3))
                           for tag,rows in p["stats"].items()])


if __name__=="__main__":
    verify()
