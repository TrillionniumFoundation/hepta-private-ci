"""Validate the working copies against recorded materials. Never overwrite the inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote,urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = "research/cell_utility"
REMOTE = "qualification/trajectory-useful-learning"
LOCK = HERE/"materials.json"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def tracked(repo):
    return {p.decode() for p in subprocess.check_output(
        ["git","-C",str(repo),"ls-files","-z"]).split(b"\0") if p}


def resolve_links(filename,md,available):
    found = 0
    without_code = re.sub(r'(?ms)^```.*?^```[^\n]*','',md)
    without_code = re.sub(r'(?ms)^\$\$\s*$.*?^\$\$\s*$','',without_code)
    # Standalone Markdown code paragraphs can contain array indexing followed by
    # a function call. Retain indented continuations of ordinary prose and lists.
    without_code = re.sub(r'(?m)(?:\A|(?<=\n\n))(?:(?: {4}|\t)[^\n]*(?:\n|\Z))+(?=\n|\Z)',
                          '',without_code)
    for ref in re.findall(r'\]\(([^)\s]+)\)',without_code):
        u = urlsplit(ref)
        if u.scheme or u.netloc or not u.path:
            continue
        dest = posixpath.normpath(posixpath.join(posixpath.dirname(filename),unquote(u.path)))
        require(dest in available, f"missing link in {filename} to {dest}")
        found += 1
    return found


def document(repo,scope,chain):
    files = tracked(repo)
    known = set(files)
    for name in files:
        pieces = name.split("/")
        for i in range(1,len(pieces)):
            known.add("/".join(pieces[:i]))
    hashes,links = {},0
    workflow = ".github/workflows/cell-utility-"+(
        "socket-qualification.yml" if chain else "agent-adapter.yml")
    require(workflow in files,"missing study workflow")
    for name in sorted(files):
        if (not name.startswith(scope+"/") and name!=workflow) or name==LOCAL+"/recheck/materials.json":
            continue
        if chain and name!=workflow and not name.split("/")[-1].lower().startswith(
                ("capacity_v3","test_capacity_v3","public_","test_public_","research_round3")):
            continue
        p = repo/name
        require(p.is_file() and not p.is_symlink(),f"missing regular file {p}")
        payload = p.read_bytes()
        hashes[name] = hashlib.sha256(payload).hexdigest()
        if name.endswith(".md"):
            links += resolve_links(name,payload.decode(),known)
    require(hashes and links,"empty scope")
    return dict(files=hashes,relative_links=links)


def audit(chain):
    loc = ROOT/LOCAL
    recorded = (loc/"materials.json").read_bytes()
    require(recorded==subprocess.check_output([sys.executable,"-B",str(loc/"reproduce.py"),
        "--chain",str(chain),"--inventory-only"]),"first inventory mismatch")
    catalog = (HERE/"exposure.json").read_bytes()
    require(catalog==(chain/REMOTE/"public_inputs_v1.json").read_bytes(),"catalogue split")
    data = json.loads(catalog)
    tasks = data["telecom_tasks"]
    compact = json.dumps(tasks,separators=(",",":"),sort_keys=True).encode()
    require(len(set(tasks))==len(tasks)==114 and tasks==sorted(tasks) and
            hashlib.sha256(compact).hexdigest()==data["task_set"],"task inventory")
    assets = sum(data["assets"].values(),[])
    require(len(set(assets))==len(assets)==25,"archive inventory")
    raw = (HERE/"extension.json").read_bytes()
    require(raw==(chain/REMOTE/"public_inputs_v2.json").read_bytes(),"second catalogue split")
    extension = json.loads(raw)
    require(extension["previous"]==hashlib.sha256(catalog).hexdigest(),"catalogue ancestry")
    intent = extension["units"]
    assets += list(extension["assets"].values())
    require(len(assets)==27 and len(intent)==60 and len(set(assets+tasks+intent))==201,
            "overlap between used versions and task families")
    latest = (HERE/"transfer.json").read_bytes()
    require(latest==(chain/REMOTE/"public_inputs_v3.json").read_bytes(),"third catalogue split")
    mini = json.loads(latest)
    require(mini["previous"]==hashlib.sha256(raw).hexdigest(),"third catalogue ancestry")
    cover = dict(airline=50,retail=114,telecom=114)
    require(set(mini["assets"])==set(mini["panels"])==set(cover) and all(
            mini["panels"][d]["tasks"]==mini["panels"][d]["repeated"]==n
            for d,n in cover.items()),"shared task panels")
    assets += list(mini["assets"].values())
    require(len(assets)==30 and len(set(assets+tasks+intent))==204,"new version reuse")
    dialogue = (HERE/"dialogue.json").read_bytes()
    require(dialogue==(chain/REMOTE/"public_inputs_v4.json").read_bytes(),"fourth catalogue split")
    origins = json.loads(dialogue)
    require(origins["previous"]==hashlib.sha256(latest).hexdigest(),"dialogue ancestry")
    for split,path,expected in (("train","frozen.json",16142),("test","results.json",4201)):
        samples = origins["splits"][split]
        require(samples["count"]==expected and
                samples["assets"]==json.loads((loc/"transfer_domain/dialogue"/path).read_bytes())["files"],
                "service dialogue profile")
        assets.extend(samples["assets"].values())
    require(len(set(assets))==len(assets)==191,"dialogue asset collision")
    methods = (HERE/"methods.json").read_bytes()
    require(methods==(chain/REMOTE/"public_inputs_v5.json").read_bytes(),"fifth catalogue split")
    service = json.loads(methods)
    frozen = json.loads((loc/"transfer_domain/methods/frozen.json").read_bytes())
    score = json.loads((loc/"transfer_domain/methods/results.json").read_bytes())
    require(service["previous"]==hashlib.sha256(dialogue).hexdigest() and
            service["profile"]==origins["profile"] and service["revision"]==origins["revision"] and
            service["split"]=="dev" and service["schemas"]==frozen["schemas"] and
            service["assets"]==score["files"] and service["count"]==score["dialogues"]==2482,
            "development catalogue drift")
    assets += list(service["schemas"].values()) + list(service["assets"].values())
    require(len(set(assets))==len(assets)==213,"catalogue asset collision")
    return dict(first=sum(map(len,json.loads(recorded).values())),archives=len(assets),
                dialogue=hashlib.sha256(dialogue).hexdigest(),dialogue_count=22825,
                methods=hashlib.sha256(methods).hexdigest(),
                transfer=hashlib.sha256(latest).hexdigest(),repeated_tasks=sum(cover.values()),
                extension=hashlib.sha256(raw).hexdigest(),intent_count=len(intent),
                task_count=len(tasks),catalogue=hashlib.sha256(catalog).hexdigest(),
                hepta=document(ROOT,LOCAL,False),chain=document(chain,REMOTE,True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("chain",type=Path)
    parser.add_argument("--inventory-only",action="store_true")
    args = parser.parse_args()
    result = audit(args.chain.resolve())
    if args.inventory_only:
        print(json.dumps(result,indent=2,sort_keys=True))
        return
    expected = json.loads(LOCK.read_bytes())
    require(result==expected,"inventory changed. Inspect --inventory-only diff without replacing the lock")
    print(json.dumps({**{k:v for k,v in result.items() if k not in ("hepta","chain")},
        **{k:[len(result[k]["files"]),result[k]["relative_links"]] for k in ("hepta","chain")}},
        sort_keys=True))


if __name__=="__main__":
    main()
