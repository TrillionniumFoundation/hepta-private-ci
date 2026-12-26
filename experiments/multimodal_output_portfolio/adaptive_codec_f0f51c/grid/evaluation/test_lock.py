"""Pricing rehearsal uses only training speaker 3 and pre-existing test weights."""

import argparse
import copy
from pathlib import Path
import json
import os
import numpy as np

import holdout as h
import lock
import score


def run(home,assets,metadata,media,out):
    raw,info,_=h.rg.roster(metadata,media,[3])
    if info["usable"]!=128 or 3 not in h.rg.c.GROUPS["train"]:
        raise ValueError("training fixture")
    base=score.copies(raw,assets)
    n=np.bincount(base["root"],minlength=4).tolist()
    h.pack(out/"base.npz",base)
    results={}
    for arm in ("HP","HS","FP","RP"):
        folder=home/"uninterrupted"/("17"+arm)
        state=h.read(folder/"record.json")
        a=score.grade(raw,assets,folder/"model.npz",state["weights"],arm[0])
        h.pack(out/(arm+".npz"),a)
        estimated=lock.calibrate(base,a,arm=="HP")
        plans=lock.decide(n,estimated)
        h.save(out/(arm+".json"),dict(tables=estimated,plans=plans))
        result=dict(
            bounds=plans["market"]["limits"],readback_files=a["sizes"].size,
            readback_bytes=int(a["sizes"].sum()),
        )
        if arm=="HP":
            result["additional"]={k:{label:q["limits"] for label,q in plans[k].items()}
                                  for k in ("rule","event")}
            result["rejected"]=0
            for j in range(5):
                bad=copy.deepcopy(plans)
                if j==0:
                    bad["market"]["allocation"]["budget"]+=1
                elif j==1:
                    bad["market"]["limits"][1]-=1
                elif j==2:
                    bad["rule"]["full"]["tickets"][0]+=1
                elif j==3:
                    bad["event"].pop("static")
                else:
                    bad["rule"]["observe"]["scope"]="full"
                try:
                    lock.verify(n,estimated,bad)
                except (ValueError,ArithmeticError):
                    result["rejected"]+=1
                else:
                    raise AssertionError("wrong policy")
        results[arm]=result
    try:
        h.prefix(raw["audio"][:,:5],raw["video"][:,:4],assets)
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-contract observation")
    print(json.dumps(dict(
        cohort="training speaker 3 only",roots=n,basic_files=base["sizes"].size,
        basic_bytes=int(base["sizes"].sum()),models=results,rejected_prefix=True,
    )))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("home","assets","metadata","media","out"):
        p.add_argument(name,type=Path)
    os.umask(0o077)
    run(**vars(p.parse_args()))
