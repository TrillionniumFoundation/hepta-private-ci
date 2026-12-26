"""Rescan main and the updated public source, documentation and CI files from the second tip census."""
import ast
from hashlib import sha1,sha256
import tempfile
from main_inventory import tree
import collections
import json
from pathlib import Path
import subprocess
import sys

def table(p):return {k:v for v,k in [x.split() for x in Path(p).read_text().splitlines()]}
def changed(repo,old,now):
    a,b=map(table,[old,now])
    updates={}
    for name,v in b.items():
        if name in a and v!=a[name]:
            rows=subprocess.check_output(['git','-C',repo,'--no-lazy-fetch','diff-tree','-r','--no-renames','--raw','-z',a[name],v]).split(b'\0')[:-1]
            members={}
            changes=collections.Counter()
            for meta,path in zip(rows[::2],rows[1::2],strict=True):
                p=path.decode()
                _,_,before,after,flag=meta.decode().split()
                changes[flag]+=1
                if name.startswith("refs/heads/integration/") and p.endswith(".rs"):
                    members[p]=[before,after]
                elif flag!="D" and p.endswith((".md",".rs",".hia",".hepta",".py",".yml")) and not any(
                        x in p.lower() for x in ("originals/","raw/","private/","logs/")):
                    members[p]=[after]
            updates[v]=dict(prior=a[name],changes=changes,files=members)
    return updates


def inspect(objects,paths,all_paths=False):
    files=collections.defaultdict(list)
    for k,ids in paths.items():
        for v in ids:
            if v!="0"*40:
                files[v].append(k)
    stats=collections.Counter()
    h=sha256()
    with tempfile.TemporaryFile() as f:
        f.write(b"".join(k.encode()+b"\n" for k in sorted(files)))
        f.seek(0)
        with subprocess.Popen(["git","-C",objects,"--no-lazy-fetch","cat-file","--batch"],
                              stdin=f,stdout=subprocess.PIPE) as reader:
            for k in sorted(files):
                oid,typ,n=reader.stdout.readline().split()
                body=reader.stdout.read(int(n))
                if (oid.decode()!=k or typ!=b"blob" or reader.stdout.read(1)!=b"\n" or
                        sha1(b"blob "+n+b"\0"+body).hexdigest()!=k):
                    raise ValueError("object")
                stats["blobs"]+=1
                stats["bytes"]+=int(n)
                stats["path_bytes"]+=len(files[k])*int(n)
                h.update(oid+sha256(body).digest())
                if not all_paths and any(p.endswith(".py") for p in files[k]):
                    ast.parse(body)
                    stats["parsed_python"]+=1
                if not all_paths and any(p.endswith(".json") for p in files[k]):
                    json.loads(body)
                    stats["parsed_json"]+=1
            if reader.stdout.read() or reader.wait():
                raise ValueError("batch check")
    return dict(stats,content=h.hexdigest(),paths=len(paths))


def run(trees,repo,old,new):
    here=Path(__file__).resolve().parent
    prior=json.loads((here/"inventory_late.json").read_bytes())
    census=json.loads((here/"tree_nlu.json").read_bytes())
    if sha256(old.read_bytes()).hexdigest()!=prior["snapshot"] or sha256(new.read_bytes()).hexdigest()!=census["snapshot"]:
        raise ValueError("heads")
    oldtree,first=tree(repo,prior["now"])
    main=table(new)["refs/heads/main"]
    current,second=tree(repo,main)
    if first!=prior["manifest"] or len(current)!=census["selected"]["refs/heads/main"]["paths"]:
        raise ValueError("tree")
    paths={k.decode():[v[1].decode()] for k,v in current.items()}
    delta={k:v for k,v in paths.items() if current[k.encode()]!=oldtree.get(k.encode())}
    if not oldtree.keys()<=current.keys() or not all(p.startswith("research/wsp_continuation_20261225_e044/") for p in delta):
        raise ValueError("main scope")
    changes=changed(trees,old,new)
    for entry in changes.values():
        entry["inspection"]=inspect(repo,entry.pop("files"))
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),main=main,prior=prior["now"],
                snapshot=census["snapshot"],manifest=second,complete_main=inspect(repo,paths,True),
                updated_main=inspect(repo,delta),moved=changes,created=len(table(new).keys()-table(old).keys()),
                deleted=len(table(old).keys()-table(new).keys()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
