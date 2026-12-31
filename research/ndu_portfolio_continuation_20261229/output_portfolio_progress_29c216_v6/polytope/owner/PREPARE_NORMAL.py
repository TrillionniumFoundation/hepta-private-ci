"""Metadata-only formal local normal preparation; never executes the owner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat

SOURCE_SHA = "a7bc93e783196b2602adb39a38948c7c1cea81935db0c1fb062eb07593c5179d"
OWNER_SHA = "d0961dd631f433ad24b8aeb2cb482416621873acb82266b4c9cb0f8f60149ca5"


def require(v, message):
    if v is not True:
        raise ValueError(message)


def read(path, cap):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= cap, "bounded regular original")
        raw = bytearray()
        while True:
            x = os.read(fd, 65536)
            if not x: break
            raw.extend(x); require(len(raw) <= cap, "read cap")
        t = os.fstat(fd)
        require((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
                (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns) and len(raw)==s.st_size,
                "stable whole original")
        return bytes(raw)
    finally:
        os.close(fd)


def parse(raw):
    def pairs(xs):
        out = {}
        for k,v in xs:
            require(k not in out, "duplicate key"); out[k] = v
        return out
    def reject(_): raise ValueError("noninteger metadata number")
    return json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("producer","reader"),required=True)
    p.add_argument("--review",required=True)
    a=p.parse_args()
    root=Path(__file__).resolve().parent
    owner=root/"owner.py"; source=root/"source_verified"
    require(hashlib.sha256(read(owner,65536)).hexdigest()==OWNER_SHA,"complete owner pin")
    require(hashlib.sha256(read(source/"SOURCE_MANIFEST.json",65536)).hexdigest()==SOURCE_SHA,"complete source MF pin")
    logs=root/"logs"
    if not logs.exists():
        logs.mkdir(exist_ok=False)
        fd=os.open(str(root),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    require(logs.is_dir() and not logs.is_symlink(),"registered logs directory")
    review=Path(a.review)
    require(review.is_absolute() and str(review)==str(review.resolve()),"canonical root review path")
    raw=read(review,65536); r=parse(raw)
    require(type(r) is dict and set(r)=={"schema","approved","mode","source_manifest_sha256",
            "owner_sha256","parent_observation"} and r["schema"]=="ndu.polytope4.root-review.v1"
            and r["approved"] is True and r["mode"]==a.mode and r["source_manifest_sha256"]==SOURCE_SHA
            and r["owner_sha256"]==OWNER_SHA,"root's exact reviewed source/owner generation")
    if a.mode=="producer":
        require(r["parent_observation"] is None,"fresh producer, no parent execution")
    else:
        o=r["parent_observation"]
        require(type(o) is dict and set(o)=={"exit_code","receipt","output_manifest","stdout_path","stderr_path"}
                and type(o["exit_code"]) is int and o["exit_code"]==0,"root actual producer observation required")
        for label in ("receipt","output_manifest"):
            x=o[label]
            require(type(x) is dict and set(x)=={"bytes","sha256"} and type(x["bytes"]) is int
                    and 0<x["bytes"]<=8<<20 and type(x["sha256"]) is str and len(x["sha256"])==64
                    and all(c in "0123456789abcdef" for c in x["sha256"]),"complete actual original pin")
        require(o["stdout_path"]==str(root/"logs/producer_v1.stdout")
                and o["stderr_path"]==str(root/"logs/producer_v1.stderr"),"fixed original parent log paths")
    out=root/(a.mode+"_v1"); stdout=root/"logs"/(a.mode+"_v1.stdout"); stderr=root/"logs"/(a.mode+"_v1.stderr")
    require(not out.exists() and not out.is_symlink() and not stdout.exists() and not stdout.is_symlink()
            and not stderr.exists() and not stderr.is_symlink(),
            "create-only execution and complete new logs; no replay")
    argv=["timeout","--signal=TERM","--kill-after=5s","180s","python3","-E","-s","-S","-B","-u",str(owner),
          "--mode",a.mode,"--source",str(source),"--out",str(out),"--review",str(review),
          "--review-sha",hashlib.sha256(raw).hexdigest(),"--owner-sha",OWNER_SHA]
    if a.mode=="reader":argv += ["--producer",str(root/"producer_v1")]
    command="set -o pipefail\nset -o noclobber\n"+shlex.join(argv)+" >"+shlex.quote(str(stdout))+" 2>"+shlex.quote(str(stderr))
    normal={"cmd":command,"workdir":"/","shell":"/bin/bash","login":False,"yield_time_ms":1000,"max_output_tokens":3000}
    body=(json.dumps(normal,sort_keys=True,separators=(",",":"))+"\n").encode()
    path=root/(a.mode.upper()+"_NORMAL.actual.json")
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(body):
            n=os.write(fd,body[at:]); require(n>0,"write progress"); at+=n
        os.fsync(fd)
    finally:os.close(fd)
    require(read(path,65536)==body,"complete normal readback")
    fd=os.open(str(root),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({"normal_path":str(path),"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
                     "owner_executed":False,"mathematics_executed":False},sort_keys=True))


if __name__=="__main__":
    main()
