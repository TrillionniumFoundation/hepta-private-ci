"""Fork fresh processes, stop at paid and partially rendered states, then replay."""

import argparse
import collections
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import check_menu
import contracts
import gauge
import grading
import menu
import numpy as np
import packet
import receiver
import score_rows

import decision
import delivery_log
import log_fixture as fixture

HERE = Path(__file__).resolve().parent
PHASES = {
    "success": (
        "buy_paid","reading","received","buy_paid","received",
        "terminal_paid","rendering","delivered","reused",
    ),
    "failure": ("buy_paid","failed","terminal_paid","delivered"),
    "terminal": ("terminal_paid","rendering","delivered","reused"),
}


def cmd(folder, assets, native, family, phase, i=-1):
    return [
        sys.executable, "-B", str(HERE/"force_stop.py"), str(folder),str(assets),
        str(native),family,phase,str(i),
    ]


def stops(folder, assets, native, family):
    path,svc,log,port = fixture.reopen(folder,assets,native,family,True)
    targets = {k:fixture.target(log,k) for k in PHASES}
    schedule = log.schedule
    log.close()
    port.close()
    counts = collections.Counter()
    for kind, phases in PHASES.items():
        i = targets[kind]
        for phase in phases:
            item = subprocess.run(cmd(folder,assets,native,family,phase,i),timeout=60)
            if item.returncode != 77:
                raise ArithmeticError(("crash",phase,item.returncode))
            counts[phase] += 1
            replay = delivery_log.Log(path,schedule,svc.release)
            audit = replay.audit()
            if (
                audit["orders"] != counts["buy_paid"] + counts["terminal_paid"]
                or audit["readings"] != counts["received"] + counts["failed"]
                or audit["outputs"] != counts["delivered"]
            ):
                raise ArithmeticError("unexpected replay")
            replay.close()
        print("checked",kind,len(phases),flush=True)
    return dict(counts),audit


def competitors(folder,assets,native,family):
    args = (folder,assets,native,family)
    tasks = [
        subprocess.Popen(cmd(*args,mode),stdout=subprocess.PIPE,text=True)
        for mode in ("forward","reverse")
    ]
    traces = []
    for job in tasks:
        result, _ = job.communicate(timeout=300)
        if job.returncode:
            raise ArithmeticError("worker")
        traces.append(json.loads(result))
    cold = json.loads(subprocess.check_output(cmd(*args,"cold"),timeout=120))
    return traces,cold


def verdict(folder,assets,native,family,metadata,media):
    raw = fixture.source(metadata,media)
    path,svc,book,port = fixture.reopen(folder,assets,native,family)
    coins = np.random.default_rng(fixture.COINS).integers(8,size=(svc.n,2))
    audit = book.audit()
    bundle = hashlib.sha256()
    n_paid = n_seen = n_bytes = n_fail = 0
    heads = collections.Counter()
    for i,(j,cap) in enumerate(book.schedule.assign):
        cue = np.array([i%2])
        idx = np.array([i//2])
        complete = score_rows.evidence(raw,idx,cue,3)
        z = sum(k * int(gauge.paid(svc.cut,k,complete.observe(k))[0]) for k in (1,2))
        if family == "market":
            seen, tries = contracts.availability(j,z,*coins[i])
            selected, total = 15, tries
        else:
            seen, selected, tries = check_menu.interpret(menu.RULES[j],z,*coins[i])
            total = tries+selected.bit_count()
        n_fail += int(seen.bit_count()<tries)
        heads[selected] += 1
        n_seen += tries
        n_paid += total
        n_bytes += 9600 * (seen & 1) + 46080 * (seen >> 1)
        ledger = book.db.execute(
            "SELECT code,amount FROM orders WHERE request=? ORDER BY seq",(i,)
        ).fetchall()
        if (
            len(ledger)!=tries+1 or sum(item[1] for item in ledger)!=total
            or ledger[-1][0] != decision.Action(total,seen,0,selected).wire()
            or total>cap
        ):
            raise ArithmeticError("wrong budget")
        view = score_rows.evidence(raw,idx,cue,seen)
        all_heads = packet.render(view,receiver.forward(svc.model,"H",svc.norm,view))
        draft = packet.reference(view,svc.draft[i:i+1])
        expected = tuple(
            new if selected & (1<<k) else original
            for k,(original,new) in enumerate(zip(draft.files(0,i%2), all_heads.files(0,i%2),strict=True))
        )
        label, files = book.final(i,svc,port)
        if label!="reused" or files!=expected:
            raise ArithmeticError(("outcome",i))
        a,b,c = packet.decode(i%2,files)
        media_result = packet.Media(np.array([a]),b[None],c[None])
        grading.scores(media_result,grading.Future.from_bank(raw,idx,cue))
        bundle.update(bytes.fromhex(decision.digest(*files)))
    if (
        audit["outputs"]!=svc.n or audit["readings"]!=n_seen or audit["paid"]!=n_paid
        or book.db.execute("SELECT total(length(data)) FROM readings").fetchone()[0]!=n_bytes
        or port.attempts or svc.renders
    ):
        raise ArithmeticError("unsettled")
    try:
        other = delivery_log.Log(path,book.schedule,"different-release")
    except ValueError:
        pass
    else:
        other.close()
        raise ArithmeticError("release mismatch")
    book.close()
    port.close()
    return {
        "requests": svc.n, "accounting":audit, "failure":n_fail, "read_bytes":n_bytes,
        "selected":dict(heads), "file_digest":bundle.hexdigest(),
        "reference_files_equal":4*svc.n, "different_release_rejected":True,
    }


def test(folder,assets,native,family,metadata,media):
    phases,before = stops(folder,assets,native,family)
    peers,cold = competitors(folder,assets,native,family)
    result = verdict(folder,assets,native,family,metadata,media)
    n = result["requests"]
    audit = result["accounting"]
    if (
        cold["render"] or cold["attempts"] or cold["reused"]!=n
        or sum(t["render"] for t in peers)!=n-before["outputs"]
        or sum(t["attempts"] for t in peers)!=audit["readings"]-before["readings"]
        or sum(t["delivered"] for t in peers)!=n-before["outputs"]
    ):
        raise ArithmeticError("duplicate production")
    return {"stops":phases, "workers":peers, "cold":cold, **result}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("folder","assets","native","metadata","media"):
        p.add_argument(k,type=Path)
    p.add_argument("family",choices=("heads","market"))
    args = p.parse_args()
    os.umask(0o077)
    fixture.create(args.folder,args.metadata,args.media)
    print(json.dumps(test(**vars(args)),indent=2))
