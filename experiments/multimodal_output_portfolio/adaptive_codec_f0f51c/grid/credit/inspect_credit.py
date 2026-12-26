"""Independent order, coin, file, charge and receipt verification after delivery."""

import argparse
from collections import Counter
import os
from pathlib import Path
import sqlite3

import numpy as np

import third_grade as assess
import decision
import serve_credit as dispatch
import grading
import holdout as h
import outcome_table
import packet
import credit_lock as policy
import third
from test_settle import replay


def assignment(plan,roots):
    g=np.random.default_rng(policy.ASSIGN)
    ticket=int(g.integers(2**32,dtype=np.int64))
    for draw,weight in enumerate(plan["tickets"]):
        if ticket<weight:
            break
        ticket-=weight
    else:
        raise ArithmeticError("empty bucket")
    out=np.full(len(roots),-1)
    for b,row in enumerate(plan["histograms"][draw]):
        members=np.flatnonzero(roots==b).tolist()
        g.shuffle(members)
        out[members]=np.repeat(np.arange(len(row)),row)
    if out.min()<0:
        raise ArithmeticError("missing allocation")
    return draw,out


def receive(folder,who,action,token):
    hot=h.read(folder/"delivery.json")
    cold=h.read(folder/"cold.json")
    x=hot["result"]
    a=x["accounting"]
    if (
        x!=cold["result"] or x["slot"]!=who or x["task"]!=action or x["source"]!=token
        or cold["reused"]!=a["account"] or cold["initial"]!=a
        or hot["rendered"]+hot["reused"]!=a["outputs"]
        or hot["reads"]+hot["initial"]["readings"]!=a["readings"]
        or any(cold[k] for k in ("reads","rendered","provider_bytes"))
        or hot["run"] not in ("fresh","resume") or cold["run"]!="cold"
        or hot["reused"]!=hot["initial"]["outputs"]
        or any(cold["choices"].values()) or cold["choice_CPU_ns"]!=0
        or sum(x["reference_head"].values())!=x["words"]
    ):
        raise ArithmeticError("delivery history")
    return hot,cold


def expected(base,model,ids,states,heads):
    groups=np.array([1,2,4,8])
    use=(np.array(heads)[:,None]&groups)!=0
    selector=use[:,[0,1,2,3,2,3,1,2,3,2]]
    q=np.where(selector,model["quality"][ids,states],base["quality"][ids,states])
    sizes=np.where(use,model["sizes"][ids,states],base["sizes"][ids,states])
    words=np.where(use[:,0],model["words"][ids,states],base["draft"][ids])
    return q,sizes,words


def inspect(workspace,metadata,media,prior,who,action,token):
    folder=workspace/"served"/(who+"_"+action)
    checked=folder/"review.json"
    hot,cold=receive(folder,who,action,token)
    expected_totals=hot["result"]
    meta=h.read(workspace/"intake.json")
    if (
        h.rg.sha(workspace/"intake.json")!=token or meta["failure"]!=policy.FAIL
        or meta["source"]!=h.rg.sha(Path(dispatch.__file__))
        or h.rg.sha(workspace/"policies.json")!=meta["policy"]
    ):
        raise ValueError("release")
    version=meta["policy"]
    family,plan=dispatch.plan_for(h.read(workspace/"policies.json"),who,action)
    scores=h.read(workspace/"scores.json")
    base,base_info=assess.load(workspace,"base",version)
    model,model_info=assess.load(workspace,who,version)
    if (
        scores["policy"]!=version or scores["receipts"][who]["archive"]!=model_info["archive"]
        or scores["receipts"]["base"]["archive"]!=base_info["archive"]
    ):
        raise ValueError("evaluation lock")
    raw,info=third.roster(metadata,media,prior)
    if info!=h.read(assess.ADMISSION):
        raise ValueError("panel")
    db=sqlite3.connect((folder/"delivery.db").resolve().as_uri()+"?mode=ro",uri=True)
    if db.execute("SELECT binding FROM run").fetchall()!=[(expected_totals["binding"],)]:
        raise ArithmeticError("binding")
    n=len(base["root"])
    coins=np.random.default_rng(policy.FAIL).integers(8,size=(n,2))
    size=np.zeros(4,dtype=np.int64)
    total=np.zeros_like(plan["histograms"][0])
    chosen,scheduled=assignment(plan,base["root"])
    if expected_totals["draw"]!=chosen:
        raise ArithmeticError("wrong ticket")
    successful=changed=0
    responses=Counter()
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
            z=int(base["disagree" if action.endswith("D") else "signal"][req])
            if rule!=scheduled[req]:
                raise ArithmeticError("wrong within-group permutation")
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
                if not seq and data:
                    successful+=1
                    changed+=int(bool(int(base["disagree"][req])&which))
                if rating!=status:
                    raise ArithmeticError("disclosure")
                input_bytes+=len(data)
            if consumed!=d:
                raise ArithmeticError("evidence not available")
            files=db.execute(
                "SELECT answer,png,wave,avi FROM outputs WHERE request=?",(req,)
            ).fetchone()
            responses[(rule,d,mask)]+=1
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
        total.tolist()!=plan["histograms"][chosen]
        or (hot["run"]=="fresh" and sum(hot["choices"].values())!=selected[0])
        or expected_totals["words"]!=(successful if family=="heads" else 0) or packets!=n or paid>held or held>plan["budget"]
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
        **expected_totals,selected=selected.tolist(),choices=hot["choices"],choice_CPU_ns=hot["choice_CPU_ns"],cold_reused=n,files=4*n,
        measured_J=realized,quality=values.mean(0).tolist(),largest_error=worst,
        initial_cpu=hot["cpu"],initial_wall=hot["wall"],cold_cpu=cold["cpu"],cold_wall=cold["wall"],
        initial_reference=hot["reference_cpu"],cold_reference=cold["reference_cpu"],
        initial_mode=hot["run"],previous_outputs=hot["initial"]["outputs"],
        successful=successful,changed=changed,
        paths=[[*k,v] for k,v in sorted(responses.items())],
        receipts=[h.rg.sha(folder/name) for name in ("delivery.json","cold.json")],
        check=h.rg.sha(Path(__file__)),replay=h.rg.sha(Path(replay.__code__.co_filename)),
    )
    print(h.save(checked,record),who,action,realized,worst,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("workspace","metadata","media","prior"):
        p.add_argument(key,type=Path)
    for key in ("who","action","token"):
        p.add_argument(key)
    os.umask(0o077)
    inspect(**vars(p.parse_args()))
