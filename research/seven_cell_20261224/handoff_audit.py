"""Independent cross-process panel replay. Reads immutable originals, never drives Rust."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

from handoff_run import PHASES
from read_data import CSV,decode,panel
from read_audit import ROOT_PIN,block,h,sealed
from read_score import visit
from room_data import check,digest,encode
from site_data import read,HERE

PLAN="402db75c2c20c5bf4488decf50fd6120975f8ed4"


def inventory(root):
    files=sorted(p for p in root.rglob("*") if p.is_file())
    check(all(not p.is_symlink() for p in files),"originals")
    return {p.relative_to(root).as_posix():[p.stat().st_size,digest(p.read_bytes())] for p in files}


def reconstruct(folder,witness,questions):
    records=[]
    mem=elapsed=0
    prev=bytes(40)
    sparse=read(folder/"0.issue")["sparse_request"]
    attempts=set()
    returns=set()
    for i,(_,_,_,y) in enumerate(questions):
        row=read(folder/f"{i}.issue")
        settled=read(folder/f"{i}.settle")
        verified=read(folder/f"{i}.verified")
        if not i:
            scope=row["scope"]
            objective=row["objective"]
            sub=h(b"hepta.agentd.read-intent-log.v1\0"+bytes.fromhex(scope))
            pins=sealed(b"HPTNWA01"+sub+bytes.fromhex(objective)+struct.pack(">Q",1))
        check(row["scope"]==scope and row["objective"]==objective and row["sparse_request"]==sparse,
              "stable input scope")
        check(row["calls"]==3*i+2 and settled["calls"]==3*i+2+int(y is not None),"no duplicate arithmetic")
        check(row["memory"]==4+int(i==0),"writer")
        trace=(folder/f"{i}.mem"/"NATIVE.jsonl").read_bytes().splitlines()
        check(sum(json.loads(v)["native_ns"] for v in trace)==row["mem_ns"],"MEM clock")
        mem+=row["memory"]
        elapsed+=row["mem_ns"]
        intent=(folder/f"{i}.intent").read_bytes()
        entry=struct.pack(">Q",i+1)+h(intent)
        pins+=sealed(prev+entry)
        prev=entry
        first=row["prepared"][1]
        qty=settled["reads"]
        check(qty in (1,2),"bounded")
        for j in range(qty):
            name=f"{i}.attempt{j}"
            attempts.add(name)
            returns.add(f"{i}.return{j}")
            check((folder/name).read_bytes()==h(intent)+bytes([first^j]),"charged request")
        row["reads"]=qty
        if y is not None:
            check(settled["positive"] is (y>=75),"authenticated label")
            row.update(evidence=settled["evidence"],after=settled["after"],ack=settled["tip"])
            check(set(settled)=={"reads","positive","calls","evidence","after","tip"},"settled")
        else:
            check(set(settled)=={"reads","calls","tip"} and settled["tip"]==row["waiting"],"pending")
        check(verified==dict(sequence=2*i+2+int(y is not None),tip=settled["tip"]),"redelivery")
        records.append(row)
        if y is None:
            check((folder/"STOP").read_bytes()==bytes([i]),"explicit stop")
            break
    check((folder/"STOP").exists()==(y is None),"no silent stop")
    for suffix in ["issue","settle","verified","intent","pending","mem"]:
        check({p.name for p in folder.glob("*."+suffix)}=={f"{j}.{suffix}" for j in range(len(records))},
              "contiguous originals")
    check({f.name for f in folder.glob("*.attempt*")}==attempts and
          {f.name for f in folder.glob("*.return*")}==returns,"physical attempts")
    check(witness.read_bytes()==pins,"complete intent pin history")
    return dict(rows=records,memory=mem,mem_ns=elapsed,scope=scope,objective=objective,
                tip=settled["tip"],calls=settled["calls"],intent_format="HRA2")


def commands(root,sizes):
    rows=[]
    for i in range(10):
        active=[n for n,x in enumerate(sizes) if i<x]
        for phase in PHASES:
            stem=f"{i}.{phase}"
            path=root/"commands"
            row=read(path/(stem+".json"))
            log=(path/(stem+".log")).read_bytes()
            check(digest(log)==row["log"] and row["index"]==i and row["status"]==0 and
                  row["phase"]==phase and row["elapsed_ns"]>0 and b"1 test run: 1 passed" in log,
                  "one successful test")
            body=read(root/"state"/(stem+".json"))
            check(body==dict(index=i,phase=phase,blocks=active,pid=body["pid"]),"process ownership")
            rows.append(dict(**row,pid=body["pid"],active=len(active)))
    check(len(set(x["pid"] for x in rows))==50 and
          len(list((root/"commands").iterdir()))==100 and len(list((root/"state").glob("*.json")))==50,
          "one command and process record per stage")
    return rows


def summary(doc):
    original=read(HERE/"read_v2_log.json")
    check(doc["plan"]==PLAN and doc["csv"]==CSV and doc["inputs"]==ROOT_PIN and
          original["training"]==doc["training"] and len(doc["records"])==24,"frozen identities")
    aggregate=Counter()
    for a,b in zip(original["records"],doc["records"],strict=True):
        check(all(a[k]==b[k] for k in ("rows","scalar","memory","calls")),"same ordered work")
        aggregate.update(visit(b))
    check(aggregate["attempted"]==236 and aggregate["verified"]==234 and
          aggregate["pending"]==2 and aggregate["memory"]==968 and
          aggregate["calls"]==706 and aggregate["scalar"]==74794,"counts")
    phases=doc["phases"]
    check(len(phases)==len({q["pid"] for q in phases})==50,"distinct pids")
    times=Counter()
    for j,r in enumerate(phases):
        i=j//5
        active=sum(len(x["rows"])>i for x in doc["records"])
        check((r["index"],r["phase"],r["status"],r["active"])==(i,PHASES[j%5],0,active),
              "process order")
        times[r["phase"]]+=r["elapsed_ns"]
    allrows=[r for x in doc["records"] for r in x["rows"]]
    reads=sum(r[-1] for r in allrows)
    hits=sum(r[-1]==1 for r in allrows)
    check(reads==269 and hits==203 and len(allrows)==236,"read count")
    check(doc["pins"]["bytes"]==112*(24+236) and doc["pins"]["files"]==24,"pin length")
    names=("attempted","verified","pending","memory","calls","scalar","mem_ns","files","bytes")
    return dict(counts={k:aggregate[k] for k in names},elapsed_ns=dict(times),total_ns=sum(times.values()),
                reads=reads,first_hit=hits,fallback_hit=234-hits,missed_both=2,processes=len(phases),
                attempts_bytes=33*reads,returns_bytes=16*reads,pins=doc["pins"],all_files=doc["all_files"],
                observed_sha256=digest(encode(doc)),prior_sha256=digest(encode(original)))


def audit(source,inputs,root):
    inv=inventory(root)
    training,months=panel(decode(source))
    table=read(inputs/"MANIFEST.json")
    check(len(table)==720 and digest(encode(table))==ROOT_PIN,"fixed bytes")
    records=[]
    for n,q in enumerate(months):
        name=f"b{n:02}"
        folder=root/"state"/name
        state=reconstruct(folder,root/"pins"/name,q)
        records.append(block(folder,q,n,table,version="HRA2",phases=state))
    events=commands(root,[len(r["rows"]) for r in records])
    def stats(rows):
        return dict(files=len(rows),bytes=sum(v[0] for v in rows.values()),sha256=digest(encode(rows)))
    pins=stats({k:v for k,v in inv.items() if k.startswith("pins/")})
    data=dict(plan=PLAN,csv=CSV,inputs=ROOT_PIN,training=training,records=records,phases=events,
              pins=pins,all_files=stats(inv))
    summary(data)
    check(inv==inventory(root),"unchanged original")
    return data


if __name__=="__main__":
    if len(sys.argv)==1:
        doc=summary(read(HERE/"handoff_log.json"))
    else:
        doc=audit(*map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(encode(doc))
