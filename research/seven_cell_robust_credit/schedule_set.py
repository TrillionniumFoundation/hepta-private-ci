"""Rebuild and remap all 18 numeric libraries, then repeat the paid order decisions."""
from collections import Counter
import json
from pathlib import Path
import platform
import subprocess
import sys

import artifact_set
import batch_price
import family_set
import mixed_set
import rank_boxes
from replay import digest,read,same
from seven_roles import encode,freeze,names,pin
from stream_votes import ask,load

LOCK="schedule_lock.json"
EXTRAS={"batch_cost":5,"rank_guard":4}
MODULES={**mixed_set.MODULES,**{k:k for k in EXTRAS}}
ARITIES={**mixed_set.ARITIES,**EXTRAS}


def pins():
    return {**mixed_set.pins(),"rank_guard":rank_boxes.LIB,"batch_cost":batch_price.LIB}


class Package(mixed_set.Package):
    def __init__(self,path):
        self.load_set(path,read(LOCK),LOCK,MODULES,ARITIES,pins())


class Charge(batch_price.Charge):
    def __init__(self,api):
        self.fn=api.ops["batch_cost"]
        self.calls=0


class Guard(rank_boxes.Guard):
    def __init__(self,api):
        self.fn=api.ops["rank_guard"]
        self.calls=0


def build(compiler,path):
    fresh=artifact_set.build_pinned(compiler,path,MODULES,ARITIES,pins())
    for key,v in read(mixed_set.LOCK)["artifacts"].items():
        same(fresh["artifacts"][key],v,"prior module")
    return fresh


def reproduction(api,trial):
    visible=trial/"visible.json"
    # This recomputes the old numeric decisions with matching prior modules.
    # freeze includes the prior package ID. The enclosing measurement records the new one.
    selection,tally,tickets=freeze(visible,api.ops)
    same(selection,read("seven_live_lock.json"),"A/B policy")
    rows={name:[tickets[name](j) for j in range(42)] for name in names}
    old=read("seven_live_agentd.json")["pre_format_test"]["acquisition"]
    same(dict(tally),old["counts"],"all seven roles")
    same(pin(encode(rows)),old["orders"],"order digest")
    for k in ("provided","predictions"):
        same(digest(trial/(k+".json")),read("seven_live_predictions.json")[k],"source")
    paid=load(trial/"provided.json")
    choices=read("batch_price_lock.json")
    c=read("batch_price_runs.json")
    guard,charge=Guard(api),Charge(api)
    src=load(visible)
    predicted=load(trial/"predictions.json")
    episodes=0
    for tab in names:
        rules=choices["choices"][tab]
        prior=[i for i,n in enumerate(rules["counts"]) for _ in range(n)]
        for tax in batch_price.TAXES:
            trial_rules=batch_price.schedule(rules["width"],prior,tax,charge)
            same(trial_rules,rules["rules"][str(tax)],"schedule")
            for name,policy in trial_rules.items():
                visited=rounds=0
                for i,g,y,amount in rows[tab]:
                    if not amount:
                        prediction=y
                    else:
                        query=list(src[tab]["c"][i])
                        prediction=ask(src[tab]["bank"],query,guard)
                        origin=0
                        for j in policy:
                            if prediction is not None:
                                break
                            query.extend(paid[tab][str(i)][origin:j])
                            visited+=j-origin
                            origin=j
                            rounds+=1
                            prediction=ask(src[tab]["bank"],query,guard)
                    same(prediction,predicted[tab][i],"classification")
                    episodes+=1
                same(dict(bytes=visited,rounds=rounds,quarters=4*visited+tax*rounds,policy=policy),
                     c["reports"][tab]["results"][str(tax)][name],"cost")
    same(charge.calls,choices["cost_calls"],"all cost updates")
    return dict(episodes=episodes,calls={**tally,"rank_guard":guard.calls,"batch_cost":charge.calls})


def probe(folder,replay,root,trial):
    api=Package(folder)
    result=family_set.exercise(folder,replay,root,api,read(LOCK))
    for k,v in mixed_set.run_mixture(api,root/"fpp2").items():
        result["calls"][k]=result["calls"].get(k,0)+v
    old=read("mixed_runs.json")["per_worker"]
    for k in old:
        if k not in ("lock","sealed","text_bytes","elf_bytes"):
            same(result[k],old[k],k)
    recent=reproduction(api,trial)
    result["order_predictions"]=recent["episodes"]
    result["calls"]=dict(Counter(result["calls"])+Counter(recent["calls"]))
    same(sorted(result["calls"]),sorted(ARITIES),"all exports")
    return result


def qualify(compiler,replay,root,trial,folder):
    same(build(compiler,folder),read(LOCK),"fresh build")
    def execute():
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,"probe",folder,replay,root,trial]))
    status=execute()
    same(status,execute(),"new worker")
    return dict(workers=2,per_worker=status)


if __name__=="__main__":
    same((platform.system(),platform.machine()),("Linux","x86_64"),"ABI")
    job={"build":build,"probe":probe,"qualify":qualify}[sys.argv[1]]
    print(json.dumps(job(*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
