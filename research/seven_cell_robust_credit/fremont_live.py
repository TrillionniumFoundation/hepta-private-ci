"""Run one precommitted year. The actor has no B questions other than public identities."""
import json
import os
from pathlib import Path
import sys

from cache_tasks import HERE,encoded,require
from settle_observed import Observed,settle
from settle_split import experiment
from settle_store import token


def read(name):
    return json.loads((HERE/name).read_bytes())


def check(root,role):
    require(role in ("AC","B") and not root.is_symlink(),"directory")
    mode = root.name
    info = json.loads((root/"assignment").read_bytes())
    manifest = read("fremont_"+role.lower()+".json")
    own = manifest["entries"][mode]
    require(info["mode"]==mode and manifest["role"]==role and not own["missing"] and
            set(info["pins"])==set(role),"role")
    require(token(encoded(info["ids"]))==own["assignment"],"assignment")
    require(token((root/"public").read_bytes())==read("fremont_b.json")["entries"][mode]["public"],
            "question list")
    require(all((root/k).exists()==(k in role) for k in "ABC"),"partition")
    for k in role:
        require(token((root/k/"questions").read_bytes())==info["pins"][k],"task pin")
    return info


def join(root,public):
    here = check(root,"AC")
    mode,questions = json.loads(public)
    require(mode==root.name and public==(root/"public").read_bytes(),"year")
    rows = [r[:3]+s+r[8:] for r,s in zip(here["ids"],questions,strict=True)]
    require(token(encoded(rows))==read("fremont_join.json")[mode],"ordered tasks")
    return rows


def run(role,root,args):
    check(root,role)
    require(not any((root/p).exists() for p in ("started","observed","failure")),"existing result")
    if role=="AC":
        require(len(args)==1,"binary")
        binary = Path(args[0]).resolve()
        require(token(binary.read_bytes())==read("settle_observed_build.json")["sha"],"test program")
        join(root,(root/"public").read_bytes())
    else:
        require(not args,"evaluator")
    with (root/"started").open("xb") as fd:
        fd.write(encoded([role,root.name,token(Path(__file__).read_bytes())]))
    if role=="B":
        settle(root)
    else:
        experiment(root,binary,Observed,observed=True,assemble=join)


if __name__=="__main__":
    os.umask(0o077)
    if os.isatty(0):
        import tty
        tty.setraw(0)
    role,location,*args = sys.argv[1:]
    run(role,Path(location),args)
