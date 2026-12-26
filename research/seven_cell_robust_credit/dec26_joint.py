"""Count the later main additions and bind the tested Agentd witnesses to one published tree."""
import json
from pathlib import Path
import subprocess
import sys

from dec26_audit import AREA,HERE,digest,inspect,require,tree
from tip_read import DEFINITIONS, LINKS
from hashlib import sha1,sha256

JOIN = "a1eb97fcdcf44970b2ee58e4e4cc82a20dc687ba"
END = "9401953172233b11358783d826fc36e927664786"

ADDITIONS = [("55a5ac90006959b4e75610a5cd8814305b2b4076",5,101),
             ("26eb2d635916be55600fdd1c47cc4d07d24e2805",7,83)]



def verify(sha,root,*sources):
    files,seal = tree(root,sha)
    prior = json.loads((HERE/"forecast_join_source.json").read_bytes())
    base,_ = tree(root,prior["branch_before"])
    changed = {p for p in files if files[p] != base.get(p)}
    require(not (base.keys()-files.keys()) and len(changed)==62)
    stem = prior["source_dir"].encode()
    selected = {stem+k.encode() for k in prior["final"]}
    require({p for p in changed if p.endswith(b".rs")}==selected)
    rebuilt = {k.decode():files[k][1].decode() for k in selected}
    require(all(rebuilt[prior["source_dir"]+k]==h for k,h in prior["final"].items()))
    require(sha256(json.dumps(rebuilt,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            == prior["stage_digests"]["formatted"])
    targets = dict(DEFINITIONS,forecast=LINKS["forecast"])
    found = {k:[] for k in targets}
    count=0
    total=0
    for key,(mode,h) in sorted(files.items()):
        if not key.startswith(b"codex-rs/") or not key.endswith(b".rs"):
            continue
        name=key.decode()
        for s in sources:
            path=s/name
            if path.is_file() and not path.is_symlink():
                data=path.read_bytes()
                if sha1(b"blob %d\0"%len(data)+data).hexdigest().encode()==h:
                    break
        else:
            data=subprocess.check_output(["git","-C",root,"--no-lazy-fetch","cat-file","blob",h])
            require(sha1(b"blob %d\0"%len(data)+data).hexdigest().encode()==h)
        count+=1
        total+=len(data)
        for k,t in targets.items():
            if t in data:
                found[k].append(name)
    require(all(found.values()))
    return dict(commit=sha,manifest=seal,changed=len(changed),rust_changes=len(selected),
                codex_rust_paths=count,path_bytes=total,matched=found)


def run(repo,checkout,*sources):
    last = json.loads((HERE/"dec26_after.json").read_bytes())["revisions"][-1]
    old,seal = tree(repo,END)
    require(last["main"]==END and last["manifest"]==seal)
    entries = []
    for rev,n,count in ADDITIONS:
        parent = subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","rev-parse",f"{rev}~{n}"])
        require(parent.decode().strip()==last["main"])
        new,h = tree(repo,rev)
        require(old.items()<=new.items() and len(new)==len(old)+count)
        members = {k.decode():[v[1].decode()] for k,v in new.items()}
        delta = {k:v for k,v in members.items() if k.encode() not in old}
        require(all(k.startswith(AREA) for k in delta))
        summary = inspect(repo,members,True)
        changed = inspect(repo,delta)
        require(summary["path_bytes"]==last["all_main"]["path_bytes"]+changed["path_bytes"])
        last = dict(main=rev,earlier=last["main"],manifest=h,all_main=summary,added=changed,
                    rust=sum(k.endswith(".rs") for k in members),hia=sum(k.endswith((".hepta",".hia")) for k in members))
        entries.append(last)
        old = new
    return dict(source=digest(Path(__file__)),revisions=entries,join=verify(JOIN,checkout,*sources))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
