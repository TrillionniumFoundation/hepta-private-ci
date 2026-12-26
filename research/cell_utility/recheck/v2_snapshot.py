"""Reinspect the main tree and every changed blob between fixed main revisions."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from audit_trees import inspect
from .refresh import git_hash
from .latest import NEW as HEAD
from .verify import require

NEW = "a7c1c3e01c1ed54afd3af60600190e291b610d8c"


def report(repo):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*args])
    prior = json.loads((Path(__file__).parent/"latest.json").read_bytes())
    previous = prior["main"]
    require(git("rev-parse",HEAD+"^{tree}").decode().strip()==previous["tree"],"parent tree")
    require(git("rev-list","--first-parent",HEAD+".."+NEW).decode().splitlines()==[NEW],
            "expected one commit")
    subtree = [git("rev-parse",k+":codex-rs").decode().strip() for k in (HEAD,NEW)]
    require(len(set(subtree)) == 1,"implementation changed")
    entries = git("diff","--raw","--no-abbrev","--no-renames",HEAD,NEW).splitlines()
    grouped, identities = Counter(), {}
    for row in entries:
        flags,name = row.split(b"\t",1)
        _,mode,_,oid,kind = flags.split()
        require(mode in (b"100644",b"100755") and kind in (b"A",b"M"),"unexpected delta")
        raw = git("cat-file","blob",oid.decode())
        require(git_hash(raw)==oid,"source identity")
        path = name.decode()
        info = path.split("/")
        require(info[0]=="research" and info[1].startswith("wsp_continuation_20261225_"),"scope")
        grouped[info[1]+"/"+kind.decode()] += 1
        identities[path] = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    result = inspect(repo, NEW)
    require(len(identities) == 40 and result["paths"] == previous["paths"]+38,"delta size")
    return dict(previous=HEAD,main=result,codex_rs=subtree[0],groups=dict(grouped),
                checked_delta_bytes=sum(x["bytes"] for x in identities.values()),changed=identities)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
