"""Portable validation of the signed research summary, without private data.

Requires cryptography. Supply the protocol hash from the prior git commit.
No service, training code, local signing keys or Rust binary is needed.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


ROLES=("request","experience","dataset","training","evaluation","proposal","selection","next")
SLOTS=tuple(str(i)+"HS_"+j for i in (17,71,131) for j in ("S","W"))
FIELDS=("base","heads","composition","encoder","tokenizer","normalizer","calibration",
        "numeric_profile","output_schema","state_schema","state_semantics")


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(b):
    return hashlib.sha256(b).digest()


def ref(obj):
    return sha(encode(obj)+b"\n").hex()


def hex32(v):
    b=bytes.fromhex(v)
    check(len(b)==32 and b!=bytes(32) and v==b.hex(),"digest")
    return b


def ids(*seq):
    out=bytearray()
    for key in seq:
        s=("grid-isolated:"+key).encode()
        out.extend(struct.pack(">I",len(s))+s)
    return bytes(out)


def hashes(item,*fields):
    return b"".join(hex32(item[k]) for k in fields)


def bundle(slot,v,old=None):
    update=old is not None
    tag=slot+(":trained" if update else ":parent")
    c=v["components"]
    check(set(c)==set(FIELDS) and c["composition"]==v["model"],"model scope")
    line=old+old+hashes(v,"snapshot","rule","profile") if update else b""
    return sha(b"hepta.cell.compatibility-bundle.v1\0"+ids(tag)+struct.pack(">Q",1+update)
               +hashes(c,*FIELDS)+bytes([0,0,update])+line)


def opening(slot,v):
    parent=bundle(slot,v)
    start=sha(
        b"hepta.learning.iteration-checkpoint.v2\0"
        +ids(slot+":update","study","readout",slot,"task-A",slot+":window",*ROLES[1:])
        +hashes(v,"completed","model","profile")+parent
        +hashes(v,"commit","tree","profile","grammar","trust")
        +struct.pack(">HQHBQIQQQQ",1,1<<20,1,1,v["observed"]+86400,8192,
                     128<<20,1000,300000,4<<20)
    )
    scope=sha(b"hepta.learning.frozen-update-scope.v2\0"+start+b"\1"+hex32(v["rule"]))
    return start,scope,parent


def observation(slot,stage,v,d,candidate,ok):
    if stage=="experience":
        return b"\0"+d+hex32(v["completed"])
    if stage=="dataset":
        return b"\1"+hashes(v,"snapshot","experience","frontier")+struct.pack(">IQ",v["rows"],v["bytes"])
    if stage=="training":
        return b"\2"+candidate+struct.pack(">QQQ",v["steps"],v["milliseconds"],v["bytes"])
    if stage=="evaluation":
        return b"\3"+candidate+hex32(v["profile"])+bytes([not ok])
    if stage=="proposal":
        return b"\4"+candidate+ids(slot+":update")+hex32(v["composition"])+b"\0"
    if stage=="selection":
        return b"\5"+hex32(v["bundle"])+d
    check(stage=="next","unknown observation")
    return bytes([6 if ok else 7])+hashes(v,"bundle","partition","checkpoint",
                                        "selection","committed","publication")


def verify_record(keys,stage,sig,payload):
    key=Ed25519PublicKey.from_public_bytes(bytes(keys[stage]))
    msg=b"research:grid:isolated:iteration:v1\0"+stage.encode()+b"\0"+payload
    key.verify(sig,msg)
    try:
        key.verify(sig,msg+b"\0")
    except InvalidSignature:
        return
    raise ValueError("altered record accepted")


def verify_slot(slot,proof,keys,ok):
    data=proof["data"]
    start,scope,parent=opening(slot,data["request"])
    candidate=bundle(slot,data["training"],parent)
    chosen=candidate if ok else parent
    stages=[k for k in ROLES if ok or k!="proposal"]
    check(set(data)==set(stages)==set(proof["seals"]),"missing or unexpected observation")
    branch=sha(b"hepta.cell.state-partition.v1\0"+ids("study","readout",slot,"task-C"))
    plan=None
    if ok:
        plan=sha(b"hepta.cell.bundle-cutover.v1\0"+ids(slot+":update","isolated-state")
                 +branch+parent+candidate+struct.pack(">QB",2,1)
                 +hashes(data["selection"],"initializer","checkpoint")).hex()
    head=start
    trace={}
    prev=data["request"]["observed"]
    for stage in stages:
        v=data[stage]
        check(v["slot"]==slot and v["stage"]==stage,"chain membership")
        check(0<prev<=v["observed"]<=data["request"]["observed"]+86400,"iteration clock")
        prev=v["observed"]
        digest=hex32(ref(v))
        if stage=="request":
            payload=digest+start+scope
        else:
            check(v["previous"]==head.hex(),"ordering")
            payload=(b"hepta.learning.iteration-observation.v1\0"+ids(slot+":update")+head
                     +ids(stage)+digest+struct.pack(">Q",v["observed"])
                     +observation(slot,stage,v,digest,candidate,ok))
            head=sha(payload)
        verify_record(keys,stage,bytes.fromhex(proof["seals"][stage]),payload)
        trace[stage]=head.hex()
    return dict(initial=start.hex(),scope=scope.hex(),parent=parent.hex(),candidate=candidate.hex(),
                chosen=chosen.hex(),partition=branch.hex(),plan=plan,head=head.hex(),
                signatures=len(stages),trace=trace)


def links(slot,proof,all_data,token,keys):
    policy,manifest,admission,exam,report,cross=(all_data[k] for k in
        ("profile","rust","admission","examination","outcomes","comparison_check"))
    seed,kind=slot.split("_")
    book=exam["rows"][seed]
    lock=book[kind]
    d=proof["data"]
    a,e,t,m,v,z,y=(d[k] for k in ROLES if k!="proposal")
    refs={k:ref(obj) for k,obj in d.items()}
    tests={k:w["lower"] for k,w in report["results"][seed]["pairs"].items()}
    copies=cross["tests"][seed]
    check(set(tests)==set(copies)=={"S_B","W_B","W_S"} and all(
        abs(copies[k]-x)<=1.e-13 and (x>0)==(copies[k]>0) for k,x in tests.items()
    ),"comparison endpoints")
    ok=tests["S_B"]>0 if kind=="S" else min(tests["W_B"],tests["W_S"])>0
    check(v["accepted"] is ok and v["tests"]==tests and z["adopt"] is ok,"selection outcome")
    result=verify_slot(slot,proof,keys,ok)
    rule=ref(dict(method=kind,penalty=policy["penalty"],cpu=policy["sources"]["learn.py"],
                  math=policy["upstream"]["marginal"],history=policy["history"]))
    check(a["kind"]==kind and a["trust"]==policy["trust"] and a["grammar"]==policy["plan"]
          and a["commit"]==ref(manifest["commit"]) and a["tree"]==ref(manifest["files"])
          and a["profile"]==m["profile"]==v["profile"]==token and a["rule"]==m["rule"]==rule,
          "request pins")
    check(a["completed"]==e["completed"]==book["B"]["origin"]
          and a["model"]==m["source"]==book["B"]["model"]==policy["parents"][seed]
          and t["experience"]==refs["experience"]
          and t["snapshot"]==m["snapshot"]==book["B"]["dataset"]
          and 0<e["requests"]<=t["effective"]<=t["rows"]<=8192 and 0<t["bytes"]<=128<<20,
          "training cohort")
    check(lock["training"]==refs["training"]==v["training"]
          and lock["commit"]==result["trace"]["training"] and lock["scope"]==result["scope"]
          and lock["candidate"]==v["candidate"]==result["candidate"]
          and lock["model"]==m["model"]!=a["model"] and lock["fit"]==m["fit"]
          and 0<m["steps"]==lock["steps"]<=1000 and 0<m["bytes"]<=4<<20
          and 0<m["milliseconds"]==max(1,(lock["elapsed_ns"]+999999)//1000000)<=300000
          and {k for k in FIELDS if a["components"][k]!=m["components"][k]}=={"heads","composition"},
          "model lineage")
    check(v["results"]==ref(report) and v["verification"]==ref(cross)==z["verification"]
          and v["exam"]==ref(exam) and z["evaluation"]==refs["evaluation"]
          and z["proposal"]==refs.get("proposal"),"examination")
    if ok:
        p=d["proposal"]
        check(p["candidate"]==result["candidate"] and p["evaluation"]==refs["evaluation"]
              and p["exam"]==v["exam"] and p["composition"]==m["model"],"proposal")
    check(z["model"]==y["model"]==(m if ok else a)["model"] and z["bundle"]==y["bundle"]==result["chosen"]
          and z["initializer"]==policy["sources"]["task_stream.py"] and y["selection"]==refs["selection"]
          and y["checkpoint"]==z["checkpoint"] and y["partition"]==result["partition"]
          and y["plan"]==result["plan"] and y["generation"]==1+ok and y["run"]=="task-C"
          and y["committed"]!=a["completed"] and y["delivered"]>0 and y["files"]==y["delivered"]*4,
          "next use")
    return result


def validate(all_data,proofs,token):
    policy,manifest,admission,exam,report,cross=(all_data[k] for k in
        ("profile","rust","admission","examination","outcomes","comparison_check"))
    keys=proofs["verifiers"]
    check(set(proofs["chains"])==set(SLOTS) and set(keys)==set(ROLES)
          and len({bytes(k) for k in keys.values()})==len(ROLES)
          and sha(encode(keys)).hex()==policy["trust"],"public registry")
    check(ref(policy)==token==exam["profile"] and all_data["rust_sha"]==policy["rust"]
          and ref(admission)==exam["admission"] and ref(exam)==report["exam"]==cross["exam"]
          and ref(report)==cross["outcomes"] and cross["maximum"]<=1.e-13
          and report["draw"]==policy["bootstrap"]==803411 and report["level"]==.05/9
          and report["repetitions"]==32768 and report["source"]==policy["sources"]["evaluate.py"]
          and cross["implementation"]==policy["sources"]["adjudicate.py"],"protocol")
    return {k:links(k,proofs["chains"][k],all_data,token,keys) for k in SLOTS}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("profile_sha256")
    p.add_argument("--path",type=Path,default=Path(__file__).resolve().parent)
    args=p.parse_args()
    def load(name):
        original=(args.path/(name+"_v1.json")).read_bytes()
        parsed=json.loads(original)
        if name!="rust":
            check(sha(original).hex()==ref(parsed),"canonical file "+name)
        return parsed
    fields=("profile","rust","admission","examination","outcomes","comparison_check")
    records={k:load(k) for k in fields}
    records["rust_sha"]=sha((args.path/"rust_v1.json").read_bytes()).hex()
    result=validate(records,load("chains"),args.profile_sha256)
    report=load("verified")
    check(report["chains"]==ref(load("chains")) and report["verifier"]==sha(Path(__file__).read_bytes()).hex(),
          "summary pins")
    for slot,rec in result.items():
        check(report["paths"][slot]["witness"]==rec,"chain head")
        print(slot,rec["signatures"],"adopted" if rec["plan"] else "retained",rec["head"])
