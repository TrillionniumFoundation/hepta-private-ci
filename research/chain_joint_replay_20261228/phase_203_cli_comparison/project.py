"""Read only the two existing local archives and the controller logs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

HERE=Path(__file__).resolve().parent
FIRST="nativeproof196/"
SECOND="native196/"
SCRIPTS={
    "s196list":FIRST+"list.py", "s196native":FIRST+"run.py",
    "s196resume":FIRST+"run2.py", "s196cap":FIRST+"collect.py",
    "s203paths":None,"s203cross":SECOND+"cross203.py","s203capture":SECOND+"collect203.py"}
PREFIX="c9d36c4d19c29a2d07c9c531dcceeeccf4c96b330985568b22b589a2dd0b9a45"


def need(cond,label):
    if not cond:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw if isinstance(raw,bytes)else raw.encode()).hexdigest()


def packed(v):
    b=json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()
    return base64.b64encode(zlib.compress(b,9))


def gather(base):
    pins={}
    def take(key):
        b=(base/key).read_bytes()
        pins[key]=[len(b),sha(b)]
        return b
    seal=take(FIRST+"SHA256SUMS").decode()
    need(sha(seal)=="8a24f7655ea545a63665455d3629326a6a63f3f08662c8ee0dc5ddd639a0f7c4","196 prior seal")
    old=dict()
    for line in seal.splitlines():
        pin,key=line.split()
        need(Path(key).name==key and key not in old,"prior file")
        old[key]=take(FIRST+key)
        need(sha(old[key])==pin,"prior checksum "+key)
    files={k:old[k].decode()for k in ("verified.json","cases.json","roster.json")}
    jobs={}
    for k,fragment in SCRIPTS.items():
        status="failed" if k=="s196native"else "succeeded"
        key="desktop-"+k
        name=key+"-"+status+".json"
        job=json.loads(old[name]if k.startswith("s196")else take("logs/"+name))
        runner=take("runs/"+key+".py")
        need(sha(runner[:663])==PREFIX,"common runner preamble")
        body=runner[663:]
        if fragment:
            need(body==take(fragment),"runner fragment "+k)
        jid=take("runs/"+key+".job").decode().strip()
        need(job["job_id"]==jid and job["host"]=="desktop"and job["tag"]==k,"job origin "+k)
        jobs[k]=dict(state=job["state"],exit=job["exit"],job_digest=sha(jid),output=job["output"],
                     body=body.decode(),body_sha256=sha(body))
    # Preserve original JSONL and every captured stdout byte in two separate objects.
    need(old["selected.zb64"]==(HERE/"first196.zb64").read_bytes() and
         take(SECOND+"cross203.zb64")== (HERE/"cross203.zb64").read_bytes(),"original log packs")
    result={"inputs":pins,"jobs":jobs,"files":files,"prior_checksums":seal}
    text=json.dumps(result)
    need(not re.search(r"/(?:Users|home|root|workspace)/[a-zA-Z0-9]|1a2[0-9a-f]+-49c7-|account_alias",text),
         "private paths or job identifiers")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=HERE.parent)
    a=p.parse_args()
    data=packed(gather(a.source))
    with (HERE/"inputs.zb64").open("xb")as f:
        f.write(data)
    print(len(data),sha(data))
