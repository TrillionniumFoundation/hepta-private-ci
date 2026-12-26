"""Verify ledgers read-only against raw calendar data, known actions and each physical read."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from struct import iter_unpack,pack
import sys

from deferred_check import HERE,replay,tag,wire
from scale_audit import check,source

RUST = "54d8c6d0adaced0f87f5ff540dd997bd391e5fb9a487289b7b30e2edde0e7e15"


def digest(data):
    return sha256(data).hexdigest()


def verify_run(root,log,ref,tables,separate):
    mode,case = log["mode"],log["case"]
    fault = case=="fault"
    intent = (1,8)
    written = (0,7)
    committed = (6,16)
    interrupted = {j:name for name,ls in [("intent",intent),("written",written),
                                          ("committed",committed)] for j in ls} if fault else {}
    raw = (root/"receipt").read_bytes()
    state = json.loads(raw)
    public = json.loads((root/"assignment").read_bytes())
    check(raw==wire(state) and log["receipt"]==digest(raw) and log["target"]==digest(wire(ref)))
    check(state["mode"]==public["mode"]==mode and state["case"]==case)
    ids = public["ids"]
    check(digest(wire(ids))==state["assignment"]==ref["assignment"] and state["transcript"]==ref["transcript"])
    check(len(state["logs"])==8 and len(log["times_ns"])==8 and min(log["times_ns"])>0)
    check(state["launches"]==({"A":17,"B":25,"C":9} if fault else dict.fromkeys("ABC",1)))
    labels = ["train"]*6+["candidate","parent"]*5+["use"]
    paid = []
    hits = []
    losses = []
    counts = []
    physical = []
    cached = 0
    avoided_reads = 0
    for i,(phase,steps) in enumerate(zip("ABC",[range(6),range(6,16),[16]],strict=True)):
        db_path = root/phase
        pin = public["pins"][phase]
        rows = []
        reads = []
        info = []
        responses = bytearray()
        for slot,(seen,expected) in enumerate(zip(state["logs"],ref["slots"],strict=True)):
            check(seen["receipts"]==expected["receipts"] and len(seen["steps"])==17)
            for j in steps:
                key = ids[slot][j//2]
                _,x,y = tables[i][key]
                word,correct,crash,status = seen["steps"][j]
                flag,hit = expected["events"][j]
                check(word==["abstain","read"][flag] and correct==hit==int(flag==(abs(x-y)>20)))
                check(crash==interrupted.get(j,"") and status==("cached" if crash=="committed" else "new"))
                cached += status=="cached"
                avoided_reads += flag*(status=="cached")
                pos = len(rows)
                prefix = f"S {slot} {j//2} {key} {labels[j]} "
                info.append([prefix,abs(x-y),x,digest(pack(">I",y))])
                responses += pack(">I",y)
                rows.append((pos,prefix+word,correct,flag,20 if flag else abs(x-y)))
                if flag:
                    reads.append((pos,y))
                    if crash=="written" and not separate:
                        reads.append((pos,y))
        check((db_path/"current").read_bytes()==responses)
        check((db_path/"questions").read_bytes()==wire([mode,phase,info]))
        check(digest(wire([mode,phase,info]))==pin)
        db = sqlite3.connect((db_path/"ledger").resolve().as_uri()+"?mode=ro",uri=True)
        try:
            check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
            check(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)])
            check(db.execute("SELECT * FROM settlement ORDER BY position").fetchall()==rows)
        finally:
            db.close()
        check(list(iter_unpack(">II",(db_path/"physical").read_bytes()))==reads)
        physical.append(len(reads))
        counts.append(len(rows))
        paid.append(sum(row[3] for row in rows))
        hits.append(sum(row[2] for row in rows))
        losses.append(sum(row[4] for row in rows))
    check([counts,paid,hits,losses]==[ref[k] for k in ["calls","reads","hits","loss"]])
    check(physical==[paid[0]+8*int(fault and not separate),*paid[1:]] and cached==16*int(fault))
    check(avoided_reads==int(fault)*(paid[1]//5+paid[2]))
    return dict(mode=mode,case=case,receipt=log["receipt"],transcript=ref["transcript"],
                calls=counts,loss=losses,hits=hits,charged=paid,physical=physical,
                launches=state["launches"],crashes=8*len(interrupted),cached=cached,
                committed_reads_replied_from_cache=avoided_reads,
                receipts=[v["receipts"] for v in state["logs"]])


def audit(archive,root,separate=False,*,expected_rust=RUST):
    raw,_ = source(archive,"washington")
    tables = [{tag(t):t for group in period for t in group} for period in raw]
    runs = json.loads((root/"runs").read_bytes())
    check(runs["binary"]=={"rust":expected_rust,"fixture":None}[runs["source"]])
    items = []
    for i,mode in enumerate(["clock","value"]):
        ref = replay(archive,mode)
        check(wire(ref)==(HERE/f"deferred_{mode}.json").read_bytes())
        for j,case in enumerate(["control","fault"]):
            log = runs["runs"][i*2+j]
            check((log["mode"],log["case"])==(mode,case))
            items.append(verify_run(root/(mode+"-"+case),log,ref,tables,separate))
    check(len(runs["runs"])==4)
    return items


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
