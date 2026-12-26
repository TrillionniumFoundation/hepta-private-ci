"""Reconcile all current main blobs and the 10 branch tip movements at the same snapshot."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from main_inventory import tree
from nlu_refresh import inspect,table
from morning_tips import SNAPSHOT


def scan(repo,inventory,previous,latest):
    here = Path(__file__).resolve().parent
    note = json.loads((here/"followup_main.json").read_bytes())
    current = json.loads((here/"tree_morning.json").read_bytes())
    if sha256(previous.read_bytes()).hexdigest()!=note["snapshot"]:
        raise ValueError("prior snapshot")
    if sha256(latest.read_bytes()).hexdigest()!=SNAPSHOT or current["snapshot"]!=SNAPSHOT:
        raise ValueError("new snapshot")
    a,b = table(previous),table(latest)
    head = b["refs/heads/main"]
    old,hist = tree(repo,a["refs/heads/main"])
    new,manifest = tree(repo,head)
    if hist!=note["manifest"] or len(new)!=current["selected"]["refs/heads/main"]["paths"]:
        raise ValueError("tree")
    members = {k.decode():[v[1].decode()] for k,v in new.items()}
    delta = {k:v for k,v in members.items() if new[k.encode()]!=old.get(k.encode())}
    if not old.keys()<=new.keys() or not all(k.startswith("research/wsp_continuation_20261225_3b67/") for k in delta):
        raise ValueError("scope")
    moves = {}
    for name,commit in sorted(b.items()):
        if a.get(name)==commit:
            continue
        base = a.get(name,a["refs/heads/main"])
        argv = ["git","-C",inventory,"--no-lazy-fetch","diff-tree","-r","--raw","-z","--no-renames",base,commit]
        diff = subprocess.check_output(argv)
        parts = diff.split(b"\0")[:-1]
        actions = Counter()
        kinds = Counter()
        for info,key in zip(parts[::2],parts[1::2],strict=True):
            flag = info.split()[-1].decode()
            actions[flag] += 1
            ext = Path(key.decode()).suffix
            if ext in (".rs",".hepta",".hia",".py",".md",".json",".yml"):
                kinds[ext] += 1
        moves[commit] = dict(created=name not in a,comparison=base,delta=sha256(diff).hexdigest(),
                             actions=actions,extensions=kinds)
    return dict(code=sha256(Path(__file__).read_bytes()).hexdigest(),snapshot=SNAPSHOT,main=head,manifest=manifest,
                previous=note["main"],all_main=inspect(repo,members,True),changed=inspect(repo,delta),
                updated=moves,created=len(b.keys()-a.keys()),deleted=len(a.keys()-b.keys()))


if __name__=="__main__":
    print(json.dumps(scan(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
