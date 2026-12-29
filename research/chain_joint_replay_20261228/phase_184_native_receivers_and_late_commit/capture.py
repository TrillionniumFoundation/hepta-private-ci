"""Read project-local archived data only. No build, publication or script execution."""
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

HERE = Path(__file__).resolve().parent
ROG = {"s182grid":"grid182/run.py","s182pack":"grid182/capture.py",
       "s184late":"late184/run.py","s184pack":"late184/collect.py"}
LEAVES = {
    "grid182":"trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs",
    "late184":"trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs",
}
FILES = {"grid182":"combined.rs","late184":"formatted.rs"}
LOCK = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
NAMES = [
    "grid182/combined.rs","grid182/old.zb64","grid182/raw182.zb64","grid182/result.json",
    "grid182/compare.py","late184/formatted.rs","late184/raw184.zb64","late184/verify.py",
    "late184/result.json","gridproof562/formatted.rs","gridproof562/verified.json",
    "gridproof562/SHA256SUMS","gridstudy562-published.json",
    *(n+s+".json" for n in LEAVES for s in ("-published","-config","")),
    *("cistatus163/"+n+".json" for n in LEAVES)
]


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def info(b):
    return dict(bytes=len(b),sha256=sha(b))


def dump(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def decode(b):
    return zlib.decompress(base64.b64decode(b,validate=True))


def encode(b):
    return base64.b64encode(zlib.compress(b,9))


def old_grid(parent):
    p = parent/"gridproof562"
    jobs = (p/"jobs.json").read_bytes()
    need(sha(jobs)=="f554941ec1072c1c291f169dc1bf13bb306e800b750ce552d11c8f5d9e335049","prior jobs")
    line, = [s for s in json.loads(jobs)["tests1"]["lines"] if s.startswith("EXPORT ")]
    _,h,data = line.split()
    raw=decode(data)
    need(sha(raw)==h,"old EXPORT")
    frame=json.loads(raw)["exports"]["grid.log"]
    log=decode(frame["body"])
    need(info(log)=={k:frame[k] for k in ("bytes","sha256")},"old grid")
    return log


def project(parent=HERE.parent):
    raw = {k:(parent/k).read_text() for k in NAMES}
    raw["gridproof562/grid.log"]=old_grid(parent).decode()
    records={}
    review_ids=[]
    for tag in (*ROG,"s182status","s182review","s182check","s184review"):
        host = "rog" if tag in ROG else "desktop"
        key = host+"-"+tag
        job = (parent/"runs"/(key+".job")).read_text().strip()
        wr = (parent/"runs"/(key+".py")).read_bytes()
        row = {"host":host,"script":info(wr)}
        records[tag]=row
        if tag in ("s182check","s182review"):
            review_ids.append(job)
        if tag=="s182review":
            need(job and wr == (parent/"runs/desktop-s182check.py").read_bytes(),"repeat script")
            row.update(state="UNKNOWN",exit=None)
            continue
        log = (parent/"logs"/(key+"-succeeded.json")).read_bytes()
        data = json.loads(log)
        need((data["job_id"],data["tag"],data["host"])==(job,tag,host),"job identity")
        if tag in ("s182check","s184review"):
            group = "grid182" if tag=="s182check" else "late184"
            need((parent/(group+"-review.json")).read_bytes()==log,"published review source")
        if tag=="s184late":
            need((parent/"late184/job.json").read_bytes()==log,"late184 original")
        out=data["output"]
        # Exclude location details and transient worker IDs from outer receipt text.
        out=re.sub(r"^(lint [0-9]+ [0-9]+ [a-f0-9]{64} ).*$",r"\1[trace omitted]",out,flags=re.M)
        out="\n".join(line for line in out.splitlines() if "<HOME>" not in line
                      and "step182-grid/source/" not in line and "consumer pid=" not in line)
        need(not any(x in out for x in ["/home/","/Users/","/workspace/","<HOME>","@"]),
             "unprojected local field")
        row.update(state=data["state"],exit=data["exit"],log=info(log),output=out)
        if tag in ROG:
            src=(parent/ROG[tag]).read_bytes()
            need(wr.strip().endswith(src.strip()),"observed script body")
            row["body"]=info(src)
            if tag in ("s182grid","s184late"):
                text=src.decode()
                need(LOCK in text and "assert identity()==" in text and "git('write-tree','--missing-ok')" in text,
                     "source and lock controls")
                row["lock_sha256"]=LOCK
                labels=("args=","pfx=","case=","cases=","execute('one'","execute('all'","execute('lint'",
                        "execute(label+'-lint'","names=","names.extend(","target=pfx+")
                row["command_lines"]=[s for s in text.splitlines() if s.startswith(labels) and "base/" not in s]
    need(len(set(review_ids))==2,"separate observations")
    raw["outer.json"]=dump(records).decode()
    return dump(raw)


if __name__=="__main__":
    data=project()
    wire=encode(data)
    with (HERE/"evidence.zb64").open("xb") as out:
        out.write(wire)
    print(info(wire),info(data))
