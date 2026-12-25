"""Record new public archive versions only after checking complete task overlap."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from prefix import read,root,task_root
from .extension import HERE,digest

REV = "9daa383b5fe51615248e320759c86a9e100ba5fa"
FOLDER = "data/tau2/results/final"
OIDS = dict(airline="cfd3fc81927dab2ed942251ee5b4066e6a78cb1c",
            retail="8a55836aa5e9ed735c9900c0e357b1dd80f71c28",
            telecom="dbf2417f7878315b80fc9c9605a9dbf93fe04fd6")


def catalog(repo):
    v1 = json.loads((HERE/"exposure.json").read_bytes())
    v2 = (HERE/"extension.json").read_bytes()
    assets,panels = {},{}
    for domain,oid in OIDS.items():
        name = f"gpt-4.1-mini-2025-04-14_{domain}_base_gpt-4.1-2025-04-14_4trials.json"
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),"cat-file",
                                       "blob",f"{REV}:{FOLDER}/{name}"])
        if hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=oid:
            raise ValueError("unexpected assistant version")
        episodes = json.loads(raw)["simulations"]
        frequencies = Counter(task_root(domain,r["task_id"]) for r in episodes)
        tasks = sorted(frequencies)
        history = (v1["telecom_tasks"] if domain=="telecom" else
                   read(repo/FOLDER,domain,"o4-mini")[0])
        if tasks!=history or set(frequencies.values())!={4} or len(
                {(e["task_id"],e["trial"]) for e in episodes})!=len(episodes):
            raise ValueError("panel mismatch")
        assets[domain] = digest(raw)
        panels[domain] = dict(tasks=len(tasks),roster=root(tasks),repeated=len(history))
    prior = set(sum(v1["assets"].values(),[]))|set(json.loads(v2)["assets"].values())
    if not prior.isdisjoint(assets.values()) or len(set(assets.values()))!=3:
        raise ValueError("repeated version")
    return dict(profile="hepta-mini-public-exposure-v1",previous=digest(v2),revision=REV,
                panels=panels,assets=assets)


if __name__=="__main__":
    print(json.dumps(catalog(Path(sys.argv[1])),sort_keys=True,indent=2))
