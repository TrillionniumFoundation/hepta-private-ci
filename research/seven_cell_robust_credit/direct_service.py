"""Replay the new panel, projecting the original controls back onto the old receipt."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import HERE,encoded,require
from delayed_actor import NAMES,LOCK,RET
from delayed_service import FIT,play
from direct_actor import ALL,restore

BASE = "d228c09ef24885d99a8ff7eb08906da4af62dc269cecc66952267890f19bbc1b"


def project(names,path):
    with path.open("rb") as f:
        h = sha256()
        for line in f:
            stamp,x,out = json.loads(line)
            require(len(out)==len(names),"panel width")
            h.update(encoded([stamp,x,out[:len(NAMES)]]))
    return h.hexdigest()


def trial(dc,seoul,native,retention,folder):
    folder.mkdir()
    data = (HERE/"delayed_receipts.json").read_bytes()
    require(sha256(data).hexdigest()==BASE,"previous experiment")
    result = dict(delayed=LOCK,retention=RET,fit=FIT,base=BASE)
    for city,archive in [("washington",dc),("seoul",seoul)]:
        root = folder/city
        log = play(archive,city,root,native,retention,program="direct_actor.py",names=ALL,reader=restore)
        prior = json.loads(data)[city]
        require(all(prior[k]==log[k] for k in ["visible","initial","hours","requests"]),"same queries")
        for name,tag in [("continuous","trace"),("resumed","trace"),("altered","altered")]:
            require(project(ALL,root/name)==prior[tag],"original decisions")
        require(all(prior["reads"][name]==log["reads"][name] for name in NAMES),"original reads")
        result[city] = log
    return result


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(trial(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
