"""Validate successful same-host relay runs and reconcile both restricted service clocks."""
from pathlib import Path
from hashlib import sha256
import sys,json
from reg72_review import review,transcript
from lineage_source import check,wire,digest


def collect(root,label):
    blob=(root/(label+".json")).read_bytes()
    c=json.loads(blob)
    check(blob==wire(c) and c["label"]==label and c["complete"] and c["images"] and c["variant"]==1)
    record={"relay":c}
    for role in ("actor","scorer"):
        path=root/(label+role)
        record[role]=transcript(path/"rows.jsonl")
        clocks=(path/"local_usage.json").read_bytes()
        check(clocks==wire(json.loads(clocks)))
        record[role+"_clocks"]=json.loads(clocks)
    return record


def compute(record):
    c=record["relay"]
    r=review(record)
    check(c["ix"] in (6,8) and r["count"]=={6:2,8:16}[c["ix"]])
    result={}
    for role in ("actor","scorer"):
        stamps=record[role+"_clocks"]
        status=c["status"][role]
        expected=[x[2][0] for x in record[role] if x[1]=="out"]
        check([x[0] for x in stamps]==expected)
        start=status["before"][1]
        end=status["after"]
        check(start["usage_usec"]<=stamps[0][1]["usage_usec"])
        marks=[[k,s["usage_usec"]-start["usage_usec"]] for k,s in stamps[1:-1]]
        elapsed=end["usage_usec"]-start["usage_usec"]
        check(0<=marks[0][1]<=marks[-1][1]<=elapsed)
        result[role]=dict(stages_us=marks,cpu_us=elapsed,throttles=end["nr_throttled"]-start["nr_throttled"],
                         memory=end["memory.peak"],tasks=end["pids.peak"])
    return dict(host=result,accepted=r,wall_ns=c["total_ns"],within_four=c["elapsed_ns"]<=4000000000,
                stamp=digest(record))


if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="collect":
        sys.stdout.buffer.write(wire(collect(Path(sys.argv[2]),sys.argv[3])))
    else:
        pilot=json.loads(Path("reg114_pilot.json").read_bytes())
        first=json.loads(Path("reg114_actor.json").read_bytes())
        second=json.loads(Path("reg114_scorer.json").read_bytes())
        check(set(first)=={"actor","actor_clocks","relay"} and set(second)=={"scorer","scorer_clocks"})
        both={**first,**second}
        suite=json.loads(Path("reg114_suite.json").read_bytes())
        for value,n,ref in ((pilot,6,"da5d40a432608a14c43e904cd571c7ffefdc16ee75e460a8084d8d547a93228c"),(both,8,"375d6280ff9c0e0bd368c0567d9754b1250e6d0592ae34d4d8fa4b96532d778e")):
            check(digest(value)==ref and value["relay"]["ix"]==n)
            check(value["relay"]["unit"]==suite["unit"]["sha256"] and value["relay"]["cli"]==suite["cli"]["sha256"])
            check(value["relay"]["program"]==suite["discovery"]["codex-hepta-agentd"][0])
        sys.stdout.buffer.write(wire([compute(pilot),compute(both)]))
