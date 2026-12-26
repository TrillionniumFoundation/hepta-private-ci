"""Cross-check public Rust paths on two verified trees that were conservatively excluded due to aliases."""
from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

from tip_read import HERE,SCOPE,DEFINITIONS,LINKS
from tip_sources import EXCLUDE


def supplement(repo,path,ids,cache):
    ref=json.loads((HERE/"tree_nlu.json").read_bytes())["selected"]
    extra={}
    by_tree={}
    for name in ("refs/heads/main","refs/heads/research/seven-cell-robust-credit-f6484b50"):
        rev=ref[name]["commit"]
        count=0
        for row in subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","ls-tree","-rz",rev]).split(b"\0")[:-1]:
            meta,key=row.split(b"\t",1)
            mode,typ,oid=meta.split()
            if (oid in ids or typ!=b"blob" or mode not in (b"100644",b"100755") or not key.endswith(b".rs")
                    or any(EXCLUDE.search(s) for s in key.split(b"/"))):
                continue
            count+=1
            extra[oid]=rev.encode()+b":"+key
        by_tree[rev]=count
    verified=sha256()
    declarations=Counter()
    n=0
    for oid,locator in sorted(extra.items()):
        body=subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","cat-file","blob",locator])
        if sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest().encode()!=oid or b"\0" in body:
            raise ValueError("public path")
        n+=len(body)
        verified.update(oid+sha256(body).digest())
        found=[k for k,token in DEFINITIONS.items() if token in body]
        declarations.update(found)
        d=sum(1<<i for i,k in enumerate(SCOPE) if k in found)
        m=sum(1<<i for i,k in enumerate(LINKS) if LINKS[k] in body)
        if d or m:
            cache.write(oid+b" "+str(d).encode()+b" "+str(m).encode()+b"\n")
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),unique=len(extra),bytes=n,
                verified=verified.hexdigest(),by_tree=by_tree,definitions=declarations)


def run(repo,path,previous,out):
    old=json.loads((HERE/"tip_read.json").read_bytes())
    if sha256(previous.read_bytes()).hexdigest()!=old["cache"] or sha256(path.read_bytes()).hexdigest()!=old["index"]:
        raise ValueError("basis")
    with out.open("xb") as file:
        file.write(previous.read_bytes())
        result=supplement(repo,path,{k.split()[0] for k in path.read_bytes().splitlines()},file)
    result.update(original=old["cache"],cache=sha256(out.read_bytes()).hexdigest(),index=old["index"])
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
