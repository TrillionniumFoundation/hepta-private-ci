"""Common receipts. A distinct lock and namespace for each evaluation."""
from pathlib import Path
import json,os,sys,hashlib,re
D=Path(__file__).resolve().parent
E=D.parent
PRIMARY="protect_prior"
ARMS=(PRIMARY,"prior","direct","baseline_formula","baseline_zero","symbolic","formula","zero","converted_symbolic")
MODEL="566d4111d188386d0804da7d1600f2e3123e7a01781e1d8b268d2d137fa0130c"
FUSION="62643070171dce9c57af58167d757909fd443d5c08d986939750c38a4b328beb"
BITS="81438ef00a36a91f1c56d6566580e25e741b8b3e1302afc4b02a896f2f096cdf"
PHASES=("primary","challenge")


def need(x,s="protocol"):
    if not x:raise ValueError(s)

def sha(b):return hashlib.sha256(b).hexdigest()

def pack(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf8")

def display(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf8")

def verified(path,digest):
    need(path.is_file() and not path.is_symlink(),"file")
    b=path.read_bytes()
    need(sha(b)==digest,"digest")
    return b

def check(path,digest):
    for line in verified(path,digest).decode().splitlines():
        h,filename=line.split()
        verified(path.parent/filename,h)

def put(path,b):
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o400)
        need(f.write(b)==len(b))
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes()==b)

def lock(work,task):
    need(task in PHASES and __debug__)
    raw=(D/(task.upper()+".sha256")).read_bytes()
    check(D/(task.upper()+".sha256"),sha(raw))
    check(E/"quantity_symbolic/MODEL.sha256",MODEL)
    check(E/"quantity_fusion/MODEL.sha256",FUSION)
    verified(work/"binding/symbolic.bin",BITS)
    return sha(raw)

def paths(work,task):
    need(task in PHASES)
    area=work/"quantity_external"
    return area/"private"/task,area/task

def sources(task):
    need(task in PHASES)
    return [r for r in json.loads((D/"SOURCES.json").read_bytes())["files"] if r["task"]==task]


def read_blob(folder,source):
    data=(folder/Path(source["path"]).name).read_bytes()
    need(len(data)==source["bytes"],"wrong length")
    if source.get("sha256"):need(sha(data)==source["sha256"],"payload")
    else:need(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==source["git"],"source oid")
    return data
