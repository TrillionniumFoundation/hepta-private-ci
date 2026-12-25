"""Rebuild and exercise 15 native HIA libraries together in two clean processes."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import artifact_set as original
import expanded_set as expanded
import coupled_int
import lineage
import lineage_reach
import lineage_audit
import lineage_paths
from evaluate import require
from paid import write
from replay import digest, read, same
from swap import encode

EXTRAS={"coupled_q24":6,"lineage_pick":5,"lineage_edge":5}
MODULES={**expanded.SOURCES,**{k:k for k in EXTRAS}}
ARITIES={**expanded.ARITIES,**EXTRAS}
LOCK="family_lock.json"


def pins():
    return {**expanded.pins(),"coupled_q24":coupled_int.PIN,
            "lineage_pick":lineage.PICK,"lineage_edge":lineage_reach.PIN}


def build(compiler,out):
    manifest=original.build_pinned(compiler,out,MODULES,ARITIES,pins())
    for k,row in read(expanded.LOCK)["artifacts"].items():
        same(manifest["artifacts"][k],row,"previous package")
    return manifest


class Joined(expanded.Expanded):
    def __init__(self,folder):
        self.load_set(folder,read(LOCK),LOCK,MODULES,ARITIES,pins())


class MappedStep(coupled_int.Step):
    def __init__(self,api):
        self.fn=api.ops["coupled_q24"]
        self.calls=0


class MappedChoice(lineage.Choice):
    def __init__(self,api):
        self.fn=api.ops["lineage_pick"]
        self.calls=self.rounding=0


def programs(root,api,out):
    step,select=MappedStep(api),MappedChoice(api)
    rules=read("lineage_F_scores.json")["programs"]
    files=[]
    frames={}
    for g in ("D","E","F"):
        records=lineage.fit(g,root,step,select)
        if g!="D":
            lock=read("lineage_"+g+"_lock.json")
            same(lock["scripts"],lineage.pins(),"source lock")
            actual=encode(records)
            same(sha256(actual).hexdigest(),lock["mask"],"all frozen policies")
            files.append(out/g)
            write(files[-1],actual)
        scores=lineage.evaluate(g,root,step,records)
        if g=="D":
            first=lineage.mutate(g,0,scores,select)
            same(first,rules["inherited"],"first transformation")
        elif g=="E":
            first=rules["inherited"]["choice"]
            same(lineage.mutate(g,first,scores,select),rules["second"],"second transformation")
            same(lineage.mutate(g,0,scores,select),rules["reset"],"reset")
        if g!="D":
            ref=read("lineage_"+g+"_scores.json")
            same(ref["lock"],digest(lineage.HERE/("lineage_"+g+"_lock.json")),"phase lock")
            for label,values in ref["averages"].items():
                code=rules[label]
                if isinstance(code,dict):
                    code=code["choice"]
                same(list(map(float,lineage.average(scores,code))),values,"future utility")
            same(lineage_audit.check(g,root,files[-1]),read("lineage_audit.json")[g],"independent predictions")
        frames[g]=dict(steps_so_far=step.calls,choices_so_far=select.calls)
    n=0
    def edge(*args):
        nonlocal n
        n+=1
        return api.ops["lineage_edge"](*args)
    reach=lineage_reach.audit(edge,*files)
    same(json.loads(json.dumps(reach)),read("lineage_reach.json"),"necessary conditions")
    same(json.loads(json.dumps(lineage_paths.analyze(root,*files))),read("lineage_paths.json"),"larger sets")
    return dict(coupled_q24=step.calls,lineage_pick=select.calls,lineage_edge=n),dict(
        converted_comparisons=select.rounding,phase=frames,
        final_reach=reach["possible_masks_after_E_F"][4],
        lineage=[0,rules["inherited"]["choice"],rules["second"]["choice"]],reset=rules["reset"]["choice"])


def probe(folder,replay,root):
    return exercise(folder,replay,root,Joined(folder),read(LOCK))


def exercise(folder,replay,root,api,manifest):
    measured=original.check_roles(folder,replay,manifest,api)
    prev=read("expanded_runs.json")["per_worker"]
    for k in ("calls","cdf_valid","cdf_invalid","same_b_and_delete_one","separate_deletion_checks",
              "selections_orders_reads"):
        same(measured[k],prev[k],k)
    measured["calls"]=dict(api.calls)
    api.calls.clear()
    same(api.call("paired_gate",2**32-1,2**32-1),2**64-1,"accept full mask")
    same(expanded.replay_new(api,root),prev["new"],"veto and A-only controls")
    same(dict(api.calls),prev["new_calls"],"former workload")
    for name,value in api.calls.items():
        measured["calls"][name]=measured["calls"].get(name,0)+value
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        counts,result=programs(root/"timeSeriesDataSets",api,Path(tmp))
    measured["calls"].update(counts)
    same(sorted(measured["calls"]),sorted(ARITIES),"every export called")
    measured["lineage"]=result
    return measured


def qualify(compiler,replay,root,folder):
    same(build(compiler,folder),read(LOCK),"rebuild")
    def restart():
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,"probe",folder,replay,root]))
    first=restart()
    same(first,restart(),"new process")
    return dict(workers=2,per_worker=first)


if __name__=="__main__":
    require(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86-64")
    job={"probe":probe,"qualify":qualify,"build":build}[sys.argv[1]]
    print(json.dumps(job(*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
