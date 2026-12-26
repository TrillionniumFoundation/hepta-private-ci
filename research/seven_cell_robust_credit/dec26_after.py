"""Check both pinned tree additions after the three arithmetic checks."""
import json
from pathlib import Path
import subprocess
import sys

from dec26_audit import AREA,HERE,digest,inspect,require,tree
from dec26_proofs import END

ADDITIONS = [("3e58ae23c938c2e1cee4e65f210edb512cc5cb00",2,24),
             ("9401953172233b11358783d826fc36e927664786",1,10)]


def run(repo):
    last = json.loads((HERE/"dec26_proofs.json").read_bytes())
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
    return dict(source=digest(Path(__file__)),revisions=entries)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
