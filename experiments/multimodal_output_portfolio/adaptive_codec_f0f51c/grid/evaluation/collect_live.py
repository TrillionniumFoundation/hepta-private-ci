"""Check every independent receipt against the locked service and paired estimand."""

import argparse
import os
from pathlib import Path

import numpy as np

import deliver
import inspect_delivery as check
import holdout as h


def estimand(results,name,action):
    label="rule" if action in ("observe","full") else "market"
    k=name[-2:] if action=="market" else action
    index=h.SEEDS.index(int(name[:-2]))
    return results["methods"][label]["methods"][k]["J_seeds"][index]


def collect(workspace,source,expected):
    meta=deliver.binding(workspace,source)
    policy=h.validate_plan(workspace)
    if h.rg.sha(workspace/"results.json")!=expected:
        raise ValueError("expected-value digest")
    old=h.read(workspace/"results.json")
    if old["policy_digest"]!=meta["policy"]:
        raise ValueError("release")
    n=meta["rows"]
    rows={}
    for name,action in deliver.orders():
        key=name+"_"+action
        folder=workspace/"served"/key
        hot,cold=check.receive(folder,name,action)
        x=h.read(folder/"review.json")
        a=x["accounting"]
        _,plan=deliver.select(policy,name,action)
        if (
            any(x[k]!=v for k,v in hot["result"].items()) or x["source"]!=source
            or x["check"]!=h.rg.sha(Path(check.__file__))
            or x["replay"]!=h.rg.sha(Path(check.replay.__code__.co_filename))
            or not (0<=a["paid"]<=a["held"]<=plan["budget"])
            or not (hot["counts"]["delivered"]==n==hot["generated"]==a["account"]
                    ==a["outputs"]==cold["counts"]["reused"]==x["cold_reused"])
            or x["previous_outputs"] or x["largest_error"]>1e-12 or x["files"]!=4*n
            or hot["reads"]!=a["readings"] or hot["provider_bytes"]!=x["ingress"]
            or not (0<=x["failed"]<=a["readings"] and a["orders"]==a["readings"]+n)
            or x["initial_wall"]!=hot["wall_seconds"] or x["cold_wall"]!=cold["wall_seconds"]
            or x["initial_cpu"]!=hot["cpu_seconds"] or x["cold_cpu"]!=cold["cpu_seconds"]
            or hot["run"]!="fresh" or cold["run"]!="cold" or key in rows
        ):
            raise ArithmeticError(key)
        ref=estimand(old,name,action)
        rows[key]=dict(
            **x,expected_J=ref,difference=x["measured_J"]-ref,
            files_receipt=[h.rg.sha(folder/(t+".json")) for t in ("delivery","cold","review")],
        )
    results=list(rows.values())
    if len(rows)!=25 or len(set(r["binding"] for r in results))!=25:
        raise ArithmeticError("coverage")
    sums={k:sum(r[k] for r in results) for k in (
        "files","ingress","failed","cold_reused",
        "initial_cpu","cold_cpu","initial_wall","cold_wall",
    )}
    totals={k:sum(r["accounting"][k] for r in results) for k in (
        "account","orders","paid","held","outputs","readings",
    )}
    summary=dict(
        **sums,accounting=totals,service_paths=len(rows),cold_reads=0,cold_renders=0,
        cold_debits=0,max_error=max(r["largest_error"] for r in results),
        bytes=np.sum([r["bytes"] for r in results],0).tolist(),
        min_delta=min(r["difference"] for r in results),
        max_delta=max(r["difference"] for r in results),
    )
    record=dict(analytical=expected,staging=source,rows=rows,summary=summary,
                collector=h.rg.sha(Path(__file__)))
    print(h.save(workspace/"live.json",record),summary)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("workspace",type=Path)
    p.add_argument("source")
    p.add_argument("expected")
    os.umask(0o077)
    collect(**vars(p.parse_args()))
