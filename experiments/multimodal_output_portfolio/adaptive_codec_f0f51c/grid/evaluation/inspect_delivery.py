"""Post-delivery check using the labels and outcomes withheld from the native service."""

import argparse
import os
from pathlib import Path
import sqlite3

import numpy as np

import decision
import deliver
import grading
import holdout as h
import outcome_table
import packet
import score
from test_settle import replay


def receive(folder,who,action):
    hot=h.read(folder/"delivery.json")
    cold=h.read(folder/"cold.json")
    x=hot["result"]
    if (
        x!=cold["result"] or x["slot"]!=who or x["action"]!=action
        or x["service"]!=h.rg.sha(Path(deliver.__file__))
        or cold["counts"]!={"delivered":0,"reused":x["accounting"]["account"]}
        or any(cold[key] for key in ("generated","reads","provider_bytes"))
        or cold["start"]!=x["accounting"]
    ):
        raise ArithmeticError("cold")
    return hot,cold


def expected(base,model,ids,states,heads):
    groups=np.array([1,2,4,8])
    use=(np.array(heads)[:,None]&groups)!=0
    selector=use[:,[0,1,2,3,2,3,1,2,3,2]]
    q=np.where(selector,model["quality"][ids,states],base["quality"][ids,states])
    sizes=np.where(use,model["sizes"][ids,states],base["sizes"][ids,states])
    words=np.where(use[:,0],model["words"][ids,states],base["draft"][ids])
    return q,sizes,words


def inspect(workspace,metadata,media,who,action):
    folder=workspace/"served"/(who+"_"+action)
    checked=folder/"review.json"
    hot,cold=receive(folder,who,action)
    expected_totals=hot["result"]
    meta=deliver.binding(workspace,expected_totals["source"])
    policy=h.validate_plan(workspace)
    family,plan=deliver.select(policy,who,action)
    audit=h.read(workspace/"results.json")
    base,base_info=score.load(workspace,"final","base",meta["policy"])
    model,model_info=score.load(workspace,"final",who,meta["policy"])
    if (
        base_info["archive"]!=audit["evaluated"]["base"]["archive"]
        or model_info["archive"]!=audit["evaluated"][who]["archive"]
    ):
        raise ValueError("outcome identity")
    raw,info,_=h.rg.roster(metadata,media,h.rg.c.GROUPS["final"])
    if info!=h.read(h.PANEL)["split"]["final"]:
        raise ValueError("media")
    db=sqlite3.connect((folder/"delivery.db").resolve().as_uri()+"?mode=ro",uri=True)
    if db.execute("SELECT binding FROM run").fetchall()!=[(expected_totals["binding"],)]:
        raise ArithmeticError("binding")
    n=len(base["root"])
    coins=np.random.default_rng(h.FAIL_SEED).integers(8,size=(n,2))
    size=np.zeros(4,dtype=np.int64)
    total=np.zeros_like(plan["histograms"][0])
    if len(plan["histograms"])!=1:
        raise ValueError("mixed release")
    counts=expected_totals["accounting"]
    n_failed=reads=paid=held=input_bytes=0
    selected=np.zeros(4,dtype=int)
    hashes=[]
    times=np.zeros(n,dtype=int)
    values=np.empty((n,len(grading.FIELDS)))
    worst=0.
    packets=0
    for start in range(0,n,32):
        ids=np.arange(start,min(start+32,n))
        arrived=[]
        seen=[]
        masks=[]
        sizes=[]
        for req in ids.tolist():
            rule,cap=db.execute("SELECT rule,reserve FROM account WHERE request=?",(req,)).fetchone()
            b=int(base["root"][req])
            z=int(base["signal"][req])
            total[b,rule]+=1
            d,mask,attempts=replay(family,rule,z,*coins[req])
            used=attempts+(mask.bit_count() if family=="heads" else 0)
            if used>cap:
                raise ArithmeticError("credit")
            ledger=db.execute(
                "SELECT code,amount FROM orders WHERE request=? ORDER BY seq",(req,)
            ).fetchall()
            actual=db.execute(
                "SELECT seq,value,data FROM readings WHERE request=? ORDER BY seq",(req,)
            ).fetchall()
            if (
                len(ledger)!=attempts+1 or len(actual)!=attempts or sum(x[1] for x in ledger)!=used
                or ledger[-1][0]!=decision.Action(used,d,0,mask).wire()
            ):
                raise ArithmeticError("transition")
            consumed=0
            for seq,(j,status,data) in enumerate(actual):
                step=ledger[seq][0]
                which=step%4
                if (
                    which not in (1,2) or j!=seq or ledger[seq][1]!=1 or
                    bool(data)!=bool(coins[req,seq]) or consumed&which
                ):
                    raise ArithmeticError("wrong purchase")
                if data:
                    target=raw["audio" if which==1 else "video"][req//2,4:7]
                    if data!=target.tobytes():
                        raise ArithmeticError("segment differs")
                    consumed|=which
                rating=1 if not data else 2+int(seq==0 and bool(z&which))
                if rating!=status:
                    raise ArithmeticError("disclosure")
                input_bytes+=len(data)
            if consumed!=d:
                raise ArithmeticError("evidence not available")
            files=db.execute(
                "SELECT answer,png,wave,avi FROM outputs WHERE request=?",(req,)
            ).fetchone()
            hashes.append(decision.digest(*files).encode())
            arrived.append(packet.decode(req%2,files))
            sizes.append(list(map(len,files)))
            seen.append(d)
            masks.append(mask)
            paid+=used
            held+=cap
            times[req]=used
            reads+=attempts
            n_failed+=int(attempts>d.bit_count())
            selected+=np.array([bool(mask&m) for m in (1,2,4,8)])
        words,audio,images=zip(*arrived,strict=True)
        result=packet.Media(np.array(words),np.stack(audio),np.stack(images))
        q=grading.scores(result,grading.Future.from_bank(raw,ids//2,ids%2))
        expected_q,expected_sizes,expected_words=expected(base,model,ids,seen,masks)
        err=float(np.max(abs(q-expected_q)))
        if (err>1e-12 or not np.array_equal(result.word,expected_words)
            or not np.array_equal(expected_sizes,sizes)):
            raise ArithmeticError(("file mismatch",err))
        values[ids]=q
        size+=np.asarray(sizes).sum(0)
        worst=max(worst,err)
        packets+=len(ids)
    db.close()
    if (
        total.tolist()!=plan["histograms"][0] or packets!=n or paid>held or held>plan["budget"]
        or reads!=counts["readings"] or counts["orders"]!=n+reads
        or paid!=counts["paid"] or held!=counts["held"]
        or counts["outputs"]!=n or n_failed!=expected_totals["failed"]
        or input_bytes!=expected_totals["ingress"] or size.tolist()!=expected_totals["bytes"]
        or expected_totals["digest"]!=decision.digest(*hashes)
    ):
        raise ArithmeticError("cohort")
    utility=-np.expm1(-4*(grading.gross(values)-times/128))/4
    cells,mass=outcome_table.aggregate(
        base["actor"],base["root"],base["signal"],utility,h.rg.c.GROUPS["final"]
    )
    realized=float(outcome_table.risk(cells.sum(0),mass.sum(0)))
    record=dict(
        **expected_totals,selected=selected.tolist(),cold_reused=n,files=4*n,
        measured_J=realized,quality=values.mean(0).tolist(),largest_error=worst,
        initial_cpu=hot["cpu_seconds"],initial_wall=hot["wall_seconds"],
        cold_cpu=cold["cpu_seconds"],cold_wall=cold["wall_seconds"],
        previous_outputs=hot["start"]["outputs"],
        check=h.rg.sha(Path(__file__)),replay=h.rg.sha(Path(replay.__code__.co_filename)),
    )
    print(h.save(checked,record),who,action,realized,worst,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("workspace","metadata","media"):
        p.add_argument(key,type=Path)
    p.add_argument("who",choices=h.SLOTS)
    p.add_argument("action",choices=("market","stop","half","full","observe"))
    os.umask(0o077)
    inspect(**vars(p.parse_args()))
