"""Freeze the real experience ablation before computing fifth-panel scores."""

from pathlib import Path
import os

import numpy as np

import exposures
import fit_policy as fp
import fit_words
import holdout as h
import marginal
import panel
import receiver
import study as s


PLAN=panel.HERE/"EXPERIENCE_PLAN_ZH.md"
OUT=panel.OUT/"ablation"
LOCK=OUT/"match.json"
KEYS=("B","S0","S1","W0","W1")
OLD=s.OUT/"outcomes.json"
REFERENCE="4b1b52f20c13b1875e717e64d10656d96371d22ad94991f15285cd3e7df72fb4"


def path(seed,label):
    if label not in KEYS or seed not in fp.PARENTS:
        raise ValueError("arm")
    if label=="B":
        return s.parent_path(seed)
    if label[1]=="0":
        return fit_words.model_path(s.HOME,s.ASSETS,s.BANK,seed,label[0]+"3")
    return s.model_path(seed+"_"+label[0],True)


def matched():
    access=fp.approved()
    previous=h.read(OLD)
    if s.sha(OLD)!=REFERENCE or s.sha(s.ADMISSION)!=panel.OLD:
        raise ValueError("prior")
    result={}
    for seed in fp.PARENTS:
        historical,_=exposures.load(s.HOME,s.OLD,s.BANK,seed,"train")
        folder=s.OUT/"origin"/seed
        meta=h.read(folder/"source.json")
        full=h.bundle(folder/"rows.npz",meta["snapshot"])
        fit=fit_words.locked(s.HOME,s.OLD,s.BANK,seed)
        parent=receiver.load(path(seed,"B"),meta["model"])
        if (
            set(historical)!=set(full)
            or any(not np.array_equal(v,full[k][:len(v)]) for k,v in historical.items())
            or full["request"].size!=6936 or historical["request"].size!=6528
            or not np.all(full["request"][6528:]>=len(historical["root"]))
            or meta["experience"]!=s.sha(folder/"commit.json") or h.stamp(full)!=meta["fields"]
        ):
            raise ValueError("training prefix")
        models={"B":meta["model"]}
        comparisons={}
        for kind in ("S","W"):
            former=fit["variants"][kind+"3"]
            cur=s.folder(seed+"_"+kind)
            new=h.read(cur/"fit.json")
            record=h.read(cur/"training.json")
            if (
                not former["eligible"] or former["penalty"]!=.01 or new["data"]!=meta["snapshot"]
                or new["parent"]!=meta["model"] or record["fit"]!=s.sha(cur/"fit.json")
                or record["model"]!=new["model"]
                or previous["receipts"][seed]["results"][kind]["model"]!=new["model"]
                or kind=="S" and new["model"]!=access["models"][seed]
            ):
                raise ValueError("training identities")
            left=receiver.load(path(seed,kind+"0"),former["model"])
            right=receiver.load(path(seed,kind+"1"),new["model"])
            verify={}
            for source,table,expected,problems in (
                ("historical",historical,left,former["problems"]),
                ("realized",full,right,new["solves"]),
            ):
                values,solves=marginal.fit(table,parent,kind,.01)
                if (solves!=problems or set(expected)!=set(values)
                    or any(values[k].tobytes()!=z.tobytes() for k,z in expected.items())):
                    raise ValueError("model reproduction")
                verify[source]=dict(upper=max(t["upper"] for t in solves),
                                    steps=sum(t["steps"] for t in solves))
            comparisons[kind]=dict(changed=fit_words.differences(left,right),replications=verify)
            models[kind+"0"]=former["model"]
            models[kind+"1"]=new["model"]
        result[seed]=dict(models=models,differences=comparisons,
                          former=s.digest(h.stamp(historical)),full=meta["snapshot"],
                          task=meta["experience"])
    return dict(plan=s.sha(PLAN),iteration=fp.SIGNED,former=REFERENCE,cohort=s.sha(panel.SCHEDULE),
                code=s.sha(__file__),rule=s.sha(marginal.__file__),seed=814751,models=result)


def read(pin):
    d=h.read(LOCK)
    if (
        s.sha(LOCK)!=pin or d["plan"]!=s.sha(PLAN) or d["code"]!=s.sha(__file__)
        or d["cohort"]!=s.sha(panel.SCHEDULE) or d["former"]!=s.sha(OLD)
        or d["iteration"]!=s.sha(fp.FINAL) or d["rule"]!=s.sha(marginal.__file__)
    ):
        raise ValueError("paired study lock")
    for seed,record in d["models"].items():
        if set(record["models"])!=set(KEYS) or any(s.sha(path(seed,k))!=v for k,v in record["models"].items()):
            raise ValueError("model drift")
    return d


if __name__=="__main__":
    os.umask(0o077)
    if (panel.OUT/"estimated").exists() or (OUT/"observed").exists():
        raise FileExistsError("examination underway")
    tag=h.save(LOCK,matched())
    read(tag)
    print(tag,flush=True)
