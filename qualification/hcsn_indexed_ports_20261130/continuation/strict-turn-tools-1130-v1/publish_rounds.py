"""Preserve checked HCSN round evidence in Git and on the research volume."""
from contextlib import closing
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
from urllib.parse import quote
from study_records import (BASE_ROWS, BASE_MS, FINAL_MS, ORIGINAL_MS, SUPERVISOR_SHA,
                           milliseconds,read_journal,sha,snapshot_for_round,utc,verified_gate,wire_json,repository_payload)

GH="/opt/homebrew/bin/gh"
REPO="TrillionniumFoundation/hepta-private-ci"
BRANCH="research/hcsn-bridge-ranking-nov30"
ROOT_PATH="qualification/hcsn_joint_flow_20261130/continuation"
class AlreadyDifferent(Exception):
    pass

def request(method,path,body=None,missing=False):
    proc=subprocess.run([GH,"api","--method",method,"repos/"+REPO+"/"+path,
                         *(["--input","-"] if body is not None else [])],
                        input=wire_json(body) if body is not None else None,
                        capture_output=True,timeout=75)
    if proc.returncode:
        if missing and b"HTTP 404" in proc.stderr:return None
        codes=[str(x) for x in (401,403,404,409,422,429,500,502,503,504) if ("HTTP "+str(x)).encode() in proc.stderr]
        raise RuntimeError("GitHub "+method+" failed: "+",".join(codes))
    return json.loads(proc.stdout)

def blob_id(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def publish(directory,items,marker):
    """Atomic, ordinary fast-forward; no force and no overwriting prior evidence."""
    prefix=ROOT_PATH+"/"+directory
    target=prefix+"/"+marker
    probe="contents/"+target+"?ref="+quote(BRANCH,safe="")
    known=request("GET",probe,missing=True)
    expected=blob_id(items[marker])
    if known is not None:
        if known["sha"]!=expected:raise AlreadyDifferent("different immutable marker: "+target)
        exact_ref=request("GET","git/ref/heads/"+BRANCH)["object"]["sha"]
        existing=request("GET","contents/"+prefix+"?ref="+exact_ref)
        if {entry["name"]:entry["sha"] for entry in existing}!={k:blob_id(v) for k,v in items.items()}:
            raise AlreadyDifferent("different checked-in evidence: "+prefix)
        return {"marker_blob":expected,"commit":exact_ref,"status":"identical_existing"}
    entries=[]
    for name,raw in sorted(items.items()):
        stored=request("POST","git/blobs",{"encoding":"base64","content":base64.b64encode(raw).decode()})
        oid=blob_id(raw)
        if stored["sha"]!=oid:raise RuntimeError("GitHub blob digest mismatch")
        entries.append({"path":prefix+"/"+name,"mode":"100644","type":"blob","sha":oid})
    head=request("GET","git/ref/heads/"+BRANCH)["object"]["sha"]
    # Read against the exact parent whose tree would be changed.
    collision=request("GET","contents/"+prefix+"?ref="+head,missing=True)
    if collision is not None:
        same={entry["name"]:entry["sha"] for entry in collision}
        if same=={k:blob_id(v) for k,v in items.items()}:
            return {"marker_blob":expected,"status":"identical_existing"}
        raise AlreadyDifferent("different existing evidence directory: "+prefix)
    base=request("GET","git/commits/"+head)["tree"]["sha"]
    tree=request("POST","git/trees",{"base_tree":base,"tree":entries})["sha"]
    commit=request("POST","git/commits",{"message":"Archive verified HCSN "+directory,
                                        "parents":[head],"tree":tree})["sha"]
    request("PATCH","git/refs/heads/"+BRANCH,{"sha":commit,"force":False})
    if request("GET",probe)["sha"]!=expected:raise RuntimeError("remote marker hash differs after update")
    return {"marker_blob":expected,"commit":commit,"status":"created_and_read_back"}

def atomic(path,data):
    temp=path.with_suffix(".writing")
    with temp.open("wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    temp.replace(path)

def archive(root, *, extra_gate=None, blocking_lock=False):
    area=root/"continuation-state";area.mkdir(mode=0o700,exist_ok=True)
    journal=root/"session-index.jsonl"
    receipts=area/"remote-readback";receipts.mkdir(exist_ok=True)
    with (area/"archive-owner.lock").open("a") as lock,journal.open("rb") as stream, closing(select.kqueue()) as kq:
        fcntl.flock(lock,fcntl.LOCK_EX if blocking_lock else fcntl.LOCK_EX|fcntl.LOCK_NB)
        kq.control([select.kevent(stream.fileno(),filter=select.KQ_FILTER_VNODE,
                                  flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR,
                                  fflags=select.KQ_NOTE_WRITE|select.KQ_NOTE_DELETE|select.KQ_NOTE_RENAME)],0,0)
        prior=b""
        print(json.dumps(dict(event="archive_attached",at=utc(),branch=BRANCH,root=ROOT_PATH,baseline_ms=BASE_MS,
                              target_ms=FINAL_MS)),flush=True)
        while True:
            if not os.path.samestat(os.fstat(stream.fileno()),journal.stat()):
                raise RuntimeError("journal inode changed")
            if sha((root/"supervise.py").read_bytes())!=SUPERVISOR_SHA:raise RuntimeError("supervisor changed")
            lines,rows=read_journal(root);current=b"".join(lines)
            if not current.startswith(prior):raise RuntimeError("journal rewound")
            prior=current
            pending=[];elapsed=0;digest=hashlib.sha256()
            for i,(line,row) in enumerate(zip(lines,rows),start=1):
                elapsed+=milliseconds(row);digest.update(line)
                if i<=BASE_ROWS or not row["accepted"]:continue
                key=str(i).zfill(4)
                bundle=snapshot_for_round(root,row,area/"rounds",elapsed,digest.hexdigest())
                rec=receipts/(key+".json")
                if not rec.exists():
                    pending.append(("rounds/"+key,bundle,"manifest.json",rec))
            milestones=[("original-72900",ORIGINAL_MS),("new-work-72900",FINAL_MS)]
            if extra_gate is not None:
                milestones.append(extra_gate[:2])
            for name,goal in milestones:
                rec=receipts/(name+".json")
                if elapsed>=goal and not rec.exists():
                    milestone=verified_gate(root,lines,rows,goal)
                    if milestone is None:raise RuntimeError("missing elapsed-time crossing")
                    if extra_gate is not None and name==extra_gate[0]:
                        milestone=extra_gate[2](root,lines,rows)
                    gatefile=area/(name+".json")
                    data=wire_json(milestone)
                    if gatefile.exists() and gatefile.read_bytes()!=data:raise RuntimeError("milestone changed")
                    atomic(gatefile,data)
                    pending.append(("milestones/"+name,{"receipt.json":data},"receipt.json",rec))
            delayed=False
            for directory,files,marker,rec in pending:
                try:
                    result=publish(directory,repository_payload(files) if isinstance(files,Path) else files,marker)
                except AlreadyDifferent:
                    raise
                except (OSError,RuntimeError,subprocess.TimeoutExpired) as exc:
                    delayed=True
                    print(json.dumps(dict(event="publication_delayed",directory=directory,at=utc(),error=type(exc).__name__,
                                          reason=str(exc)[:120])),flush=True)
                    break
                result.update(at=utc(),path=ROOT_PATH+"/"+directory+"/"+marker)
                atomic(rec,wire_json(result))
                print(json.dumps({"event":"evidence_read_back",**result}),flush=True)
            stop_name,stop_target=milestones[-1]
            if not delayed and elapsed>=stop_target and (receipts/(stop_name+".json")).exists():return
            # New accepted rounds wake immediately. A transient GitHub outage leaves a durable queue.
            kq.control(None,1,45 if delayed else None)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("root",type=Path);archive(parser.parse_args().root)
