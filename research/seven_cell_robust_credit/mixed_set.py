"""One native HIA set for the entire replay plus the delayed mixture."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys

import artifact_set
import family_set as prior
from evaluate import require
from lineage import fit_parent
import mix_credit
from mix_study import BASE, select, source, table, versions
from replay import digest,read,same
from swap import encode

LOCK="mixed_lock.json"
MODULES={**prior.MODULES,"mix_credit":"mix_credit"}
ARITIES={**prior.ARITIES,"mix_credit":4}


def pins():
    return {**prior.pins(),"mix_credit":mix_credit.PIN}


class Package(prior.Joined):
    def __init__(self,path):
        self.load_set(path,read(LOCK),LOCK,MODULES,ARITIES,pins())


class Refresh(mix_credit.Update):
    def __init__(self,package):
        self.fn=package.ops["mix_credit"]
        self.calls=0


def build(compiler,path):
    m=artifact_set.build_pinned(compiler,path,MODULES,ARITIES,pins())
    for key,v in read(prior.LOCK)["artifacts"].items():
        same(m["artifacts"][key],v,"inherited module")
    return m


def run_mixture(api,root):
    lock=read("mix_lock.json")
    results=read("mix_scores.json")
    same(versions(),lock["inputs"],"input")
    same(digest(prior.lineage.HERE/"mix_lock.json"),results["lock"],"lock")
    step,selector,weight=prior.MappedStep(api),prior.MappedChoice(api),Refresh(api)
    same(weight.check(),lock["abi"],"domain checks")
    fits={}
    for name in read("mix_inputs.json"):
        seq,meta=source(root,name)
        a,b=meta["a"],meta["b"]
        fits[name]=[]
        for parent in BASE:
            model=fit_parent(seq[:b],a,parent,step,selector)
            validation,unrestricted=table(seq[:b],a,model,step,weight)
            decision=select(validation,unrestricted[-1])
            fits[name].append((model,decision))
    same(sha256(encode(fits)).hexdigest(),lock["jobs"],"previous B choices")
    same(dict(credit=weight.calls,coupled=step.calls,choice=selector.calls),lock["calls"],"fit cost")
    for name,starts in fits.items():
        seq,meta=source(root,name)
        for j,(item,options) in enumerate(starts):
            tests,control=table(seq,meta["b"],item,step,weight)
            chosen=dict(hold=control[-1],initial_program=control[0],grid=control[3])
            for key,(r,slot,keep) in options.items():
                chosen[key]=tests[r][0][slot] if keep else control[-1]
            row=results["details"][name][j]
            same({k:float(v) for k,v in chosen.items()},row["loss"],"all future actions")
            same(tests[options["weighted"][0]][1],row["paths"],"delayed outcomes")
    same(step.calls,lock["calls"]["coupled"]+results["calls"]["coupled"],"steps")
    same(weight.calls,lock["calls"]["credit"]+results["calls"]["credit"],"reweights")
    return dict(mix_credit=weight.calls,lineage_pick=selector.calls,coupled_q24=step.calls)


def probe(folder,replay,root):
    api=Package(folder)
    record=prior.exercise(folder,replay,root,api,read(LOCK))
    older=read("family_runs.json")["per_worker"]
    for k in older:
        if k not in ("lock","sealed","text_bytes","elf_bytes"):
            same(record[k],older[k],k)
    for k,v in run_mixture(api,root/"fpp2").items():
        record["calls"][k]=record["calls"].get(k,0)+v
    same(sorted(record["calls"]),sorted(ARITIES),"coverage")
    return record


def qualify(compiler,replay,root,folder):
    same(build(compiler,folder),read(LOCK),"fresh build")
    def execute():
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,"probe",folder,replay,root]))
    status=execute()
    same(status,execute(),"fresh loads")
    return dict(workers=2,per_worker=status)


if __name__=="__main__":
    require(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86-64")
    job={"build":build,"probe":probe,"qualify":qualify}[sys.argv[1]]
    print(json.dumps(job(*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
