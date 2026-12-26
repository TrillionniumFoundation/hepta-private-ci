"""Validate all cross-arm bindings, compare realised paths and sum CPU accounting."""

import argparse
from collections import Counter
import os
from pathlib import Path

import serve_credit as dispatch
import holdout as h
import inspect_credit as check


def collect(out,source,expected):
    if h.rg.sha(out/"intake.json")!=source or h.rg.sha(out/"scores.json")!=expected:
        raise ValueError("version")
    meta=h.read(out/"intake.json")
    scores=h.read(out/"scores.json")
    if (
        meta["policy"]!=scores["policy"] or meta["source"]!=h.rg.sha(Path(dispatch.__file__))
        or meta["policy"]!=h.rg.sha(out/"policies.json")
    ):
        raise ValueError("intake")
    plan=h.read(out/"policies.json")
    n=sum(plan["counts"])
    grouped={}
    trials=dispatch.trials()
    for name,task in trials:
        key=name+"_"+task
        folder=out/"served"/key
        hot,cold=check.receive(folder,name,task,source)
        record=h.read(folder/"review.json")
        counts=record["accounting"]
        _,quote=dispatch.plan_for(plan,name,task)
        if (
            any(record[k]!=v for k,v in hot["result"].items())
            or record["check"]!=h.rg.sha(Path(check.__file__))
            or record["replay"]!=h.rg.sha(Path(check.replay.__code__.co_filename))
            or record["receipts"]!=[h.rg.sha(folder/y) for y in ("delivery.json","cold.json")]
            or record["choices"]!=hot["choices"] or sum(hot["choices"].values())!=record["selected"][0]
            or record["choice_CPU_ns"]!=hot["choice_CPU_ns"]
            or counts["account"]!=n or counts["outputs"]!=n or record["cold_reused"]!=n
            or record["files"]!=4*n or record["largest_error"]>1e-12
            or record["failed"]+record["successful"]!=counts["readings"]
            or not 0<=counts["paid"]<=counts["held"]<=quote["budget"]
            or sum(row[-1] for row in record["paths"])!=n
            or hot["run"]!="fresh" or hot["rendered"]!=n
            or hot["provider_bytes"]!=record["ingress"] or hot["initial"]["orders"]
            or cold["initial"]!=counts or cold["reused"]!=n
            or any(record[x]!=v[y] for v,prefix in ((hot,"initial"),(cold,"cold"))
                   for x,y in ((prefix+"_cpu","cpu"),(prefix+"_wall","wall"),
                               (prefix+"_reference","reference_cpu")))
        ):
            raise ArithmeticError(key)
        slot,mode=name.split("_")
        idx=h.SEEDS.index(int(slot[:-2]))
        group,label=("market",mode) if task=="fixed" else tuple(task)
        target=scores["comparisons"][group]["methods"][label]["J_seeds"][idx]
        grouped[key]=dict(**record,expected_J=target,difference=record["measured_J"]-target,
                          review=h.rg.sha(folder/"review.json"))
    if len(grouped)!=39 or len({v["binding"] for v in grouped.values()})!=39:
        raise ArithmeticError("coverage")
    matches=0
    for model in plan["heads"]:
        for level in ("2","3","4"):
            prefix=model+"_W_"+level
            base=grouped[prefix+"S"]
            for mode in ("D",):
                other=grouped[prefix+mode]
                if mode=="D" and level=="4":
                    if other["digest"]==base["digest"] or other["words"]<=base["words"]:
                        raise ArithmeticError("failed to switch")
                    continue
                if any(base[k]!=other[k] for k in (
                    "digest","selected","paths","words","changed","accounting","measured_J"
                )):
                    raise ArithmeticError("same actions changed the files")
                matches+=1
    total=Counter()
    for result in grouped.values():
        total.update(result["accounting"])
        total.update({"output_"+k:v for k,v in result["choices"].items()})
        total.update({"reference_"+k:v for k,v in result["reference_head"].items()})
        total["choice_CPU_ns"]+=result["choice_CPU_ns"]
        total.update({k:result[k] for k in (
            "words","failed","ingress","files","cold_reused",
            "initial_cpu","cold_cpu","initial_reference","cold_reference",
            "initial_wall","cold_wall",
        )})
        total["bytes"]+=sum(result["bytes"])
    summary=dict(
        paths=len(grouped),same_file_pairs=matches,**dict(total),
        cold_purchases=0,cold_debits=0,cold_renders=0,cold_word_checks=total["words"],
        max_error=max(r["largest_error"] for r in grouped.values()),
        peak_sample_deviation=max(abs(r["difference"]) for r in grouped.values()),
    )
    payload=dict(intake=source,scores=expected,source=h.rg.sha(Path(__file__)),
                 summary=summary,paths=grouped)
    print(h.save(out/"delivery.json",payload),summary,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("source")
    p.add_argument("expected")
    os.umask(0o077)
    collect(**vars(p.parse_args()))
