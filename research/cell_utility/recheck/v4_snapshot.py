"""Reinspect the main tree and every changed blob between fixed main revisions."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from audit_trees import inspect
from .refresh import git_hash
from .v3_snapshot import NEW as HEAD
from .verify import require

NEW = "918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9"


def report(repo):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*args])
    prior = json.loads((Path(__file__).parent/"v3_snapshot.json").read_bytes())
    previous = prior["main"]
    require(git("rev-parse",HEAD+"^{tree}").decode().strip()==previous["tree"],"parent tree")
    steps = [NEW, "eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e",
             "ff88c354ec42be65cb2ab6a09a0840f114e79f6a","7b275ffe99a2a4d65c915674070ab14dbc95dcd9"]
    require(git("rev-list","--first-parent",HEAD+".."+NEW).decode().splitlines()==steps,
            "expected four commits")
    subtree = [git("rev-parse",k+":codex-rs").decode().strip() for k in [HEAD,*steps]]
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
    require(len(identities) == 282 and result["paths"] == previous["paths"]+275,"delta size")
    return dict(previous=HEAD,main=result,codex_rs=subtree[0],groups=dict(grouped),
                checked_delta_bytes=sum(x["bytes"] for x in identities.values()),changed=identities)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
