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
PRIOR="10b3272102ed2dbf4ae02afa58ef4e672eedf933a5d6dd9f29151d804c99fd79"
PHASES=("normal","fixed","before","retain","retain2","normalrun","capture")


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


def jobs(base):
    out={}
    for phase in PHASES:
        tag="s185"+phase
        key="rog-"+tag
        state="failed" if phase=="normal"else"succeeded"
        raw=(base/"logs"/(key+"-"+state+".json")).read_bytes()
        log=json.loads(raw)
        task=(base/"runs"/(key+".job")).read_text().strip()
        script=(base/"runs"/(key+".py")).read_text()
        need(log["tag"]==tag and log["job_id"]==task and log["host"]=="rog","job mapping")
        name={"normal":"run.py","fixed":"fixed.py","normalrun":"start185.py","retain":"retain.py"}.get(phase)
        if name:
            need(script.strip().endswith((base/"normalbuild185"/name).read_text().strip()),"recorded launcher")
        output="\n".join(x for x in log["output"].splitlines()if "<HOME>"not in x)
        row=dict(state=log["state"],exit=log["exit"],output=output,script_sha256=sha(script),
                 original_sha256=sha(raw))
        out[phase]=row
        if phase in ("normal","fixed"):
            patch,=re.findall(r"^patch=(.*)\.encode\(\)$",script,re.M)
            row["patch"]=ast.literal_eval(patch)
            row["digest_check_line"],=[i for i,s in enumerate(script.splitlines(),1) if s.startswith("assert pin(patch)==")]
            row["wanted_patch"],=re.findall(r"assert pin\(patch\)=='(\w+)'",script)
            row["selector"],=re.findall(r"^extra='(\w+): test",script,re.M)
            row["locks"]=re.findall(r"assert pin\(\(root/[^)]+\).read_bytes\(\)\)=='(\w+)'",script)
            row["programs"]=[ast.literal_eval(q)for q in re.findall(r"^execute\('(?:bins|fixture)',(\[.*\])\)$",script,re.M)]
            need("cargo=['cargo','+1.96.0']"in script and "identity(new,22708)"in script and
                 "endswith('#878b8f9bbdd03b642ff9745283126232fa83210e')"in script and
                 "assert pin(roster.replace(extra,'').encode())=='53b7ea6ce079fcf5a58d63587c655254bef8393286ff9b3b63f0d9572408cd51'"in script and
                 "if n in ('bins','fixture'): assert z.returncode==0"in script,"build controls")
        if phase=="normalrun":
            row["expected_programs"]=dict(re.findall(r'exe/"([^"]+)":"([0-9a-f]{64})"',script))
            row["weight_pins"]=dict(json.loads(re.search(r"^for n,h in (\[.*\]):pins",script,re.M)[1]))
            row["other_pins"]=dict(re.findall(r"(?:X/)?'?(cli|scr|open106|built.json|cli_only_166-raw.json)'?:'([0-9a-f]{64})'",script))
            row["selector"]=re.search(r"^sel='(\w+)'$",script,re.M)[1]
            row["verify106"]=re.search(r"pin\(\(X/'verify106.py'\).read_bytes\(\)\)=='(\w+)'",script)[1]
            need(script.count("\nseal()")==1 and script.count("\n seal()")==1 and
                 "assert not (exe/'hepta-infer-worker-b04-retained').exists()"in script and
                 "env.pop('HEPTA_B04_RETAINED_SHA256',None)"in script and
                 "for f,h in pins.items():"in script and "pin(f.read_bytes())==h" in script and
                 "assert pin(roster.encode())=='8d369833237843309a5350cf8313b7614890a5a7e9f3c0450a3d93867aac79c2'"in script and
                 "cmd=[str(binary),'--ignored','--exact',sel,'--test-threads=1','--nocapture']" in script and
                 "assert rc==0 and post and [u['active_depth']for u in post]==[1,0]"in script,
                 "execution checks")
        if phase=="capture":
            need("assert hit==cal[n],n"in script and
                 "assert len(entries)==14 and set(cal)==set(entries)" in script and
                 "verify106.py','--linked'"in script,"controller comparison")
    return out


def project(base=HERE.parent):
    original=(base/"cross169/material.zb64").read_bytes()
    need(sha(original)==PRIOR,"calibration provenance")
    control=json.loads(decode(original))
    original162=json.loads(control["text162.json"])["native162stock"]
    retained=("replica-cli_only_166-raw.json","replica-built.json","replica-cli_only_166-verified.json",
              "replica-exchange106.py","replica-verify106.py","batch157-published.json","linked169.json")
    data={name:control[name] for name in retained}
    data["control162.json"]=dump(original162).decode()
    for name in ("normal185-config.json","normal185.json","normal185-published.json",
                 "ordinary185/check.py","ordinary185/plan.json","ordinary185/prior.json","ordinary185/normal185.patch",
                 "normalbuild185/pins185.json","normalbuild185/formatted.rs","normalbuild185/checked.json",
                 "normalbuild185/caller.log","normalbuild185/linked185.json"):
        data[name]=(base/name).read_bytes().decode()
    for path in (MAIN,PROBE,TASK):
        f=base/("native108/source/b04_local_task_tests.rs"if path==TASK else"stock115/source/"+path)
        data[path]=f.read_bytes().decode()
    whole=decode((base/"check158/frontier.zb64").read_bytes().strip())
    need(sha(whole)=="7f1db19522193246c7a2e2cdadfc59417d20cb82d1c57e1b9a25622d8d205e1e","prior tree proof")
    pre=json.loads(whole)
    sub=(".", "codex-rs","codex-rs/hepta-agentd",HOST,HOST+"/support")
    data["proof.json"]=dump({k:pre[k]for k in sub}).decode()
    data["jobs.json"]=dump(jobs(base)).decode()
    for key,value in data.items():
        need(not any(x in value for x in ("/home/","/Users/","/workspace/","<HOME>","/mnt/data/","account_alias")),
             "local field "+key)
    return dump(data)


if __name__=="__main__":
    body=project()
    raw=base64.b64encode(zlib.compress(body,9))
    need(len(raw)<=450000,"single-file bound")
    with (HERE/"evidence.zb64").open("xb")as f:
        f.write(raw)
    print(len(body),sha(body),len(raw),sha(raw))
