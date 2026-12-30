"""Independent scoring of actual role, terminal value, abstention and objective cost."""
import sys,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import HERE,launch,check,BINARY
SEMANTICS=("+","+-","+*","-*","*+","-+")
GOLD=(4,3,21,14,18,9)
OPS="+-*"


def sha(obj):
    return hashlib.sha256(json.dumps(obj,separators=(",",":"),sort_keys=True).encode()).hexdigest()


def validate():
    files=json.loads((HERE/"LOCK.json").read_bytes())
    for name,h in files.items():
        check(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==h,"changed file")
    software=json.loads((HERE.parent/"action_live"/"SMOKE.json").read_bytes())["sha256"]
    for path in (Path(BINARY),Path("/etc/X11/app-defaults/XCalc"),Path("/usr/share/man/man1/xcalc.1.gz")):
        check(hashlib.sha256(path.read_bytes()).hexdigest()==software[path.name],"application mismatch")


def measure(raw):
    profiles={}
    calls={"direct":0,"hia":0}
    differences=[]
    for profile,item in raw.items():
        pair={}
        for arm,d in item["reg"].items():
            calls[arm]+=d["calls"]
            pair[arm]=[{k:v for k,v in t.items() if k!="calls"} for t in d["trials"]]
        if pair["direct"]!=pair["hia"]:
            differences.append(profile)
        d=item["reg"]["hia"]
        roles=["".join(profile[OPS.index(k)] for k,v in t["observations"] if k in OPS)
               for t in pair["hia"]]
        values=[t["value"] for t in pair["hia"]]
        check(len(values)==6,"regression scope")
        profiles[profile]=dict(installed=d["code"],changes=d["delta"],task_left=d["task"],
                               probe_left=d["calibration"],values=values,roles=roles,
                               values_correct=sum(x==y for x,y in zip(values,GOLD)),
                               roles_correct=sum(x==y and a==b for x,y,a,b in zip(values,GOLD,roles,SEMANTICS)),
                               sha256=sha(pair["hia"]),witness=d["witness"])
    dynamic=raw["*-+"]["extra"]
    summaries={}
    for arm,events in dynamic.items():
        status={}
        for name,t in events.items():
            true=OPS if name=="between" else "*-+"
            k=t["key"]
            if k is None:
                executed=None
            else:
                executed=true[OPS.index(k)]
            accepted=t["accepted"]
            value=t["screen"][-2] if k else None
            status[name]=dict(left=t["left"],actual=executed,accepted=accepted,installed=t["code"],
                              edits=t["edits"],confirm=t["confirm"],value=value,fault=t["corruption"],
                              wrong_action=k is not None and executed!="+",
                              false_success=accepted and (executed!="+" or value!=4),
                              strict_success=accepted and executed=="+" and value==4)
        summaries[arm]=dict(rows=status,left=sum(t["left"] for t in events.values()),
                            calls=sum(t["calls"] for t in events.values()),
                            accepted=sum(t["accepted"] for t in status.values()),
                            strict=sum(t["strict_success"] for t in status.values()),
                            false_success=sum(t["false_success"] for t in status.values()),
                            wrong_actions=sum(t["wrong_action"] for t in status.values()))
    def visible(events):
        return {n:{k:v for k,v in t.items() if k!="calls"} for n,t in events.items()}
    br=dynamic["bracket"]
    return dict(profiles=profiles,regression_calls=calls,regression_differences=differences,
                challenge=summaries,paired_dynamic=visible(dynamic["hia"])==visible(dynamic["direct"]),
                indistinguishable=br["between"]["observed"]==br["pulse"]["observed"],
                traces={"bracket_normal":br["between"]["observed"],"bracket_pulse":br["pulse"]["observed"],
                        "bracket_change":br["after_check"]["observed"],"short_fault":dynamic["short"]["one_read"]["observed"],
                        "hia_fault":dynamic["hia"]["one_read"]["observed"]},
                total_left=sum(x["left"] for x in raw.values()),raw_sha256=sha(raw))


if __name__=="__main__":
    validate()
    print(json.dumps(measure(launch("study")),indent=2,sort_keys=True))
