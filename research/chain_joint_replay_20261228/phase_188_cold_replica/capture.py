"""Extract the read-only source and record set from the original project audit, no execution."""
from pathlib import Path
import ast
import base64
import hashlib
import json
import re
import zlib

HERE = Path(__file__).resolve().parent
COMMIT = "f129697bc287204002a7b107f98891dc6479ff17"
TREE = "c1c59858d443a289c1bc87f70d0e5f2bc6ddd6c4"
LOCK = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
LIB = "trillionnium/crates/trnm-data-availability/src/cell/"
TEST = LIB+"version_content/tests.rs"
DOC = "CELL_PROVIDER_DISCOVERY_DEV_V1.md"
VEC = "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json"
PATHS = {"rs187/vector.json":VEC, "rs187/accounting.py":"scripts/pon_wan_evidence.py",
         "rs187/erasure.rs":LIB+"erasure.rs", "rs187/vtests.rs":LIB+"version/tests.rs",
         "rs187/tests.rs":TEST,"rs187/version.rs":LIB+"version_content.rs",
         "rs187/store.rs":LIB+"store.rs","disc137/"+DOC:"docs/development/specs/pon/"+DOC}
NATIVE = {187:"s187native",188:"s188sorted"}
JOBS = ("s187repair","s187receipt",*NATIVE.values())
CASES = ("local_replicas_reopen_from_distinct_initial_rows",
         "full_content_matches_independent_python_actual_byte_vector",
         "full_content_roundtrip_reads_actual_model_and_environment_bytes")


def need(x,why):
    if not x:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def oid(kind,data):
    return hashlib.sha1(f"{kind} {len(data)}\0".encode()+data).hexdigest()


def blob(text):
    return oid("blob",text.encode())


def dump(obj):
    return (json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()


def unpack(data):
    return zlib.decompress(base64.b64decode(data,validate=True))


def pack(data):
    return base64.b64encode(zlib.compress(data,9))


def tree(entries):
    acc=[]
    for name,(mode,h) in entries.items():
        need("/" not in name and re.fullmatch(r"[a-f0-9]{40}",h),"tree child")
        wire=(mode+" "+name+"\0").encode()+bytes.fromhex(h)
        acc.append(((name+("/"if mode=="40000"else"")).encode(),wire))
    return oid("tree",b"".join(w for k,w in sorted(acc)))


def root(proof,replacement=None):
    visited=set()
    def walk(at):
        visited.add(at)
        entries=dict(proof[at])
        for name,(mode,h) in entries.items():
            path=(at+"/"+name).lstrip("/")
            if path in proof:
                need(mode=="40000","directory mode")
                sub=walk(path)
                if replacement is None:
                    need(h==sub,"tree parent")
                entries[name]=[mode,sub]
            if replacement is not None and path==TEST:
                need(mode=="100644","test mode")
                entries[name]=[mode,replacement]
        return tree(entries)
    h=walk("")
    need(visited==set(proof),"tree coverage")
    return h


def compact(base):
    index={}
    raw=(base.parent/"audit/chain_tree.tsv").read_text()
    for line in raw.splitlines():
        mode,k,h,size,p=line.split("\t")
        if k!="tree":
            index[p]=[mode,h]
    history=json.loads((base/"bind146/history.json").read_bytes())
    for record in history:
        for path,mode,prior,new in record["delta"]:
            need(index.get(path,[None,None])[1]==prior,"history prior")
            index[path]=[mode,new]
    commit=history[-1]["commit"]
    tree_id=history[-1]["tree"]
    for key in ("select154","batch157","order165","resume174","busy176","grid182","late184"):
        item=json.loads((base/(key+"-published.json")).read_bytes())
        need(item["parent"]==commit and item["ancestor"]==tree_id and item["after"]==item["dest"],"lineage")
        for p,h in item["files"]:
            need(index[p][0]=="100644","source mode")
            index[p]=["100644",h]
        commit,tree_id=item["dest"],item["tree"]
    need((commit,tree_id)==(COMMIT,TREE),"source root")
    dirs={}
    for path,meta in index.items():
        parent,_,name=path.rpartition("/")
        dirs.setdefault(parent,{})[name]=meta
        while parent:
            parent=parent.rpartition("/")[0]
            dirs.setdefault(parent,{})
    for path in sorted(dirs,key=len,reverse=True):
        if path:
            parent,_,name=path.rpartition("/")
            dirs[parent][name]=["40000",tree(dirs[path])]
    proof={"":dirs[""]}
    for path in (*PATHS.values(),"trillionnium/Cargo.lock"):
        while "/" in path:
            path=path.rpartition("/")[0]
            proof[path]=dirs[path]
    need(root(proof)==TREE,"GitHub test base")
    return proof


def read_jobs(base):
    results={}
    for tag in JOBS:
        key="rog-"+tag
        log=(base/"logs"/(key+"-succeeded.json")).read_bytes()
        run=(base/"runs"/(key+".py")).read_bytes()
        task=(base/"runs"/(key+".job")).read_text().strip()
        parsed=json.loads(log)
        need((parsed["host"],parsed["job_id"],parsed["tag"])==("rog",task,tag),"job binding")
        text=run.decode()
        output=parsed["output"]
        record=dict(script_sha256=sha(run),original_sha256=sha(log),
                    state=parsed["state"],exit=parsed["exit"])
        if tag=="s187repair":
            (embedded,)=re.findall(r"raw=zlib.decompress\(base64.b64decode\('([^']+)'\)\)",text)
            raw=unpack(embedded)
            need(raw==(base/"cloud/repair187.py").read_bytes() and
                 "assert pin(raw)=='"+sha(raw)+"'"in text and
                 "['--provider',provider,'--accelerator','cpu','--timeout','360','--source',str(src),'--artifact','repair187.json','--json']"in text
                 and "not r['intent']['kaggle_internet']" in text,
                 "source and request arguments")
            record.update(embedded_source=sha(raw),accelerator="cpu",timeout_s=360)
        elif tag=="s187receipt":
            need(run.strip().endswith((base/"rs187/collect.py").read_bytes().strip()),"collector binding")
        else:
            stage=next(k for k,v in NATIVE.items()if v==tag)
            folder=base/f"rs{stage}"
            src=(folder/"run.py").read_bytes()
            need(run.strip().endswith(src.strip())and TREE in text and LOCK in text,"execution script")
            need("if not p.exists()"in text and "assert name.startswith('evidence/')"in text and
                 "assert pin(path.read_bytes())==before" in text,"working index and executable")
            added=ast.literal_eval(re.search(r"^with file.open\('a'\)as f:f.write\((.+)\)$",text,re.M)[1])
            need(added==(folder/"append.rs").read_text(),"test append")
            for f in ("rs187/tests.rs","rs187/vector.json","rs187/erasure.rs"):
                need(blob((base/f).read_text()) in text,"Git version of "+f)
            record.update(body_sha256=sha(src),lock=LOCK,append_sha256=sha(added.encode()))
            output="\n".join(line for line in output.splitlines() if "<HOME>"not in line)
        need(not any(x in output for x in ("/home/","/Users/","<HOME>","/workspace/","account_alias",task)),
             "unprojected job metadata")
        record["output"]=output
        results[tag]=record
    return results


def project(base=HERE.parent):
    names=[*PATHS,"rs187/colab.json","cloud/repair187.py","late184-published.json",
           "rs188/compare.py","rs188/records.json","rs188/result.json",
           "replica188-config.json","replica188.json","replica188-published.json",
           *(f"rs{i}/"+name for i in NATIVE for name in (
                "append.rs","formatted.rs","calls.jsonl","attempts.jsonl",
                "first-test-0.log","first-test-1.log","first-test-2.log"))]
    sources={p:(base/p).read_bytes().decode() for p in names}
    reviewed=(base/"replica188-review.json").read_bytes()
    r=json.loads(reviewed)
    need(reviewed==(base/"logs/desktop-s188review-succeeded.json").read_bytes() and
         (r["host"],r["tag"],r["job_id"])==("desktop","s188review",(base/"runs/desktop-s188review.job").read_text().strip()),
         "published review binding")
    sources["review.json"]=dump(dict(original_sha256=sha(reviewed),
                            **{k:r[k] for k in ("exit","state","output")})).decode()
    sources["jobs.json"]=dump(read_jobs(base)).decode()
    sources["anchors.json"]=dump(compact(base)).decode()
    return dump(sources)


if __name__=="__main__":
    data=project()
    wire=pack(data)
    with (HERE/"evidence.zb64").open("xb")as f:
        f.write(wire)
    print("wire",len(wire),sha(wire))
    print("data",len(data),sha(data))
