"""Read only the recorded audit directory. No launch, compilation or network."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

HERE=Path(__file__).resolve().parent
HOST="codex-rs/hepta-agentd/tests"
MAIN=HOST+"/b04_ordinary.rs"
PROBE=HOST+"/support/b04_probe.rs"
TASK=HOST+"/support/b04_local_task_tests.rs"


def need(x,label):
    if not x:
        raise ValueError(label)


def sha(x):
    return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()


def dump(x):
    return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def decode(x):
    return zlib.decompress(base64.b64decode(x,validate=True))


def object_id(kind,b):
    return hashlib.sha1(f"{kind} {len(b)}\0".encode()+b).hexdigest()


def leaf(text):
    raw=text.encode()
    return dict(bytes=len(raw),sha256=sha(raw),blob=object_id("blob",raw))


def tree(proof,changes=None):
    edits=changes or {}
    used=set()
    visited=set()
    def walk(d):
        visited.add(d)
        cells=[]
        for name,(mode,h) in proof[d].items():
            path=(name if d=="."else d+"/"+name)
            if path in proof:
                sub=walk(path)
                need(mode=="40000" and (edits or h==sub),"linked Git directory")
                h=sub
            if path in edits:
                need(mode=="100644","ordinary file")
                h=edits[path]
                used.add(path)
            cells.append(((name+("/"if mode=="40000"else"")).encode(),
                          f"{mode} {name}\0".encode()+bytes.fromhex(h)))
        return object_id("tree",b"".join(raw for _,raw in sorted(cells)))
    answer=walk(".")
    need(visited==set(proof) and used==set(edits),"tree path coverage")
    return answer



def capture_jobs(base):
    out={}
    for phase in ("build","dual","capture"):
        tag="s193"+phase
        name="rog-"+tag
        log=(base/"logs"/(name+"-succeeded.json")).read_bytes()
        notice=json.loads(log)
        job=(base/"runs"/(name+".job")).read_text().strip()
        script=(base/"runs"/(name+".py")).read_bytes()
        need(notice["tag"]==tag and notice["job_id"]==job and notice["host"]=="rog",
             "controller task mapping")
        if phase=="capture":
            body=script.decode().split("r=base/'r4'\n",1)[1]
            # Omit the path-disallow list itself. No data or program output changed.
            body="\n".join(r for r in body.splitlines() if not r.startswith("assert not any(k in raw for k in "))
        else:
            rel="build.py" if phase=="build" else "start193.py"
            body=(base/"rev193"/rel).read_text()
            need(script.decode().rstrip().endswith(body.rstrip()),"launcher body "+phase)
        output=notice["output"]
        dropped=[s for s in output.splitlines() if "<HOME>" in s]
        out[phase]={"rc":notice["exit"],"state":notice["state"],"source_sha256":sha(script),
                    "receipt_sha256":sha(log),"output_sha256":sha(output),"step":tag,
                    "dropped_count":len(dropped),"body":body,
                    "output":"\n".join(s for s in output.splitlines() if "<HOME>" not in s)}
    return out


def prior(base,key,digest):
    wire=(base/key/"evidence.zb64").read_bytes()
    need(sha(wire)==digest,"prior evidence packet "+key)
    return json.loads(decode(wire))


def project(base=HERE.parent):
    a=prior(base,"normalproof185","c4e6fb728689cc9c1a6cc0ead877d9d72924d1d315b25e1e0fdfcc362caa76f1")
    b=prior(base,"linkedproof194","1f7b1277c07373789988083e294d0b878260d1c4b41d991c54c86bc2798d630b")
    data={key:a[key] for key in ("proof.json",PROBE,"normalbuild185/formatted.rs",
             "normalbuild185/linked185.json","normal185-published.json","ordinary185/plan.json",
             "normalbuild185/pins185.json")}
    data["weight_pins.json"]=dump(json.loads(a["jobs.json"])["normalrun"]["weight_pins"]).decode()
    for key in ("replica188-published.json", "bridge194/first/linked194.json",
                "bridge194/first/built.json","bridge194/first/cli_only_194-raw.json",
                "bridge194/second/built.json","bridge194/second/exchange106.py",
                "bridge194/second/verify106.py","bridge194/second/relay106.py",
                "bridge194/second/cli_only_194-raw.json","bridge194/second/cli_only_194-verified.json"):
        data[key]=b[key]
        need((base/key).read_bytes()==data[key].encode(),"same bridge file "+key)
    for name in ("ordinary193/plan.json","ordinary193/revoke193.patch","ordinary193/check.py",
                 "rev193/caller.log","rev193/checked.json","rev193/linked193.json",
                 "rev193/pins193.json","rev193/b04_ordinary.rs","rev193/support/b04_probe.rs",
                 "revoke193-config.json","revoke193.json","revoke193-published.json"):
        data[name]=(base/name).read_bytes().decode()
    data["events.json"]=dump(capture_jobs(base)).decode()
    for key,value in data.items():
        need(not any(x in value for x in ("/home/","/Users/","/workspace/","<HOME>","/mnt/data/","account_alias")),
             "local field "+key)
    return dump(data)


if __name__=="__main__":
    body=project()
    raw=base64.b64encode(zlib.compress(body,9))
    need(len(raw)<=350000,"single-file bound")
    out=HERE/"evidence.zb64"
    if out.exists():
        need(out.read_bytes()==raw,"existing archive differs")
    else:
        out.write_bytes(raw)
    print(len(body),sha(body),len(raw),sha(raw))
