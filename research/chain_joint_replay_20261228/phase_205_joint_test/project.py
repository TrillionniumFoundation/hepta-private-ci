"""Re-project the existing local receipts, omitting job IDs and absolute home paths."""
from pathlib import Path
import base64
import hashlib
import json
import re
import zlib

HERE=Path(__file__).resolve().parent
TASKS={"s197current":"build","s198full":"test","s205collect":"collect","s205roster":"roster"}
GATE="new192more/research/ndu_portfolio_audit_20261228/C1_GATE_RECEIPT.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(ok,why):
    if not ok:
        raise ValueError(why)


def packed(v):
    b=json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    return base64.b64encode(zlib.compress(b,9))


def project(base,roster):
    pins={}
    def read(name):
        b=(base/name).read_bytes()
        pins[name]=[len(b),sha(b)]
        return b
    tests={}
    for label,code in TASKS.items():
        if code=="roster" and not roster:
            continue
        stem="rog-"+label
        receipt=json.loads(read("logs/"+stem+"-succeeded.json"))
        pre="runs/"+stem
        job=read(pre+".job").decode().strip()
        script=read(pre+".py")
        body=read("source197/"+code+".py")
        need(receipt["host"]=="rog" and receipt["tag"]==label and job==receipt["job_id"] and
             len(job)>12 and script.endswith(body),"job and runner binding "+label)
        # Two path-absence assertions contain literal directory prefixes.
        # These are code strings, never values recovered from the log.
        safe=body.decode().replace("'/home/'","'<FAMILY1>'").replace("'/Users/'","'<FAMILY2>'")
        tests[label]={"state":receipt["state"],"exit":receipt["exit"],"output":receipt["output"],
                      "job_digest":sha(job.encode()),"body":safe}
    publication=json.loads(read("current197-published.json"))
    gate=json.loads(read(GATE))
    prior={n:{"stderr":v["logs"]["stderr"],"rc":v["result"]["exit_code"],"summary":v["summary_lines"]}
           for n,v in gate["gates"].items()}
    value={"publication":publication,"prior_summaries":prior,"jobs":tests,"pins":pins}
    text=json.dumps(value)
    need(all(s not in text for s in ("/home/","/Users/","/root/","/workspace/","account_alias","job_id")),
         "unexpected person or private path")
    return value


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--roster",action="store_true")
    p.add_argument("--source",type=Path,default=HERE.parent)
    a=p.parse_args()
    b=packed(project(a.source,a.roster))
    name=HERE/"events.zb64"
    with name.open("xb")as f:
        f.write(b)
    print(name.name,len(b),sha(b))
