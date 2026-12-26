"""Survey every branch tip as a DAG of Git tree objects. Never dereference symlinks or extract blobs."""
from collections import Counter
from functools import lru_cache
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import subprocess
import sys

MATCH=re.compile(b"hostile|cgroup|4s[_-]?16|deadline.*(load|acceptance)|(?:load|acceptance).*deadline|service[_-](?:gate|admission|load)|(?:cell|gate)[_-]pressure",re.I)
NAMES=("paths","rust","hia","joint","credit","load_names","gitlinks")


def survey(repo,refpath,log):
    refs={k:v.encode() for v,k in (row.split() for row in refpath.read_text().splitlines())}
    cmd=["git","-C",repo,"--no-lazy-fetch","cat-file"]
    process=subprocess.Popen(cmd+["--batch","--batch-all-objects","--unordered"],stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL)
    trees={}
    commits={}
    for row in process.stdout:
        oid,kind,n=row.split()
        body=process.stdout.read(int(n))
        if process.stdout.read(1)!=b"\n":
            raise RuntimeError("length")
        if kind==b"blob":
            continue
        if sha1(kind+b" "+n+b"\0"+body).hexdigest().encode()!=oid:
            raise RuntimeError("object")
        if kind==b"commit":
            key,tree=body.splitlines()[0].split()
            if key!=b"tree":
                raise RuntimeError("tip")
            commits[oid]=tree
        elif kind==b"tree":
            trees[oid]=body
    if process.wait():
        raise RuntimeError("reader")
    unique=set()
    found=set()
    @lru_cache(None)
    def walk(tree):
        data=trees[tree]
        acc=[0]*len(NAMES)
        paths=[]
        i=0
        while i<len(data):
            j=data.index(b"\0",i)
            mode,name=data[i:j].split(b" ",1)
            oid=data[j+1:j+21].hex().encode()
            i=j+21
            if mode==b"40000":
                sub,items=walk(oid)
                acc=[x+y for x,y in zip(acc,sub,strict=True)]
                paths.extend((name+b"/"+p,h) for p,h in items)
                continue
            if mode==b"160000":
                acc[6]+=1
                continue
            unique.add(oid)
            acc[0]+=1
            acc[1]+=name.endswith(b".rs")
            acc[2]+=name.endswith((b".hepta",b".hia"))
            acc[3]+=name==b"joint_module_roles.json"
            acc[4]+=name==b"cell_mem_credit_owner.rs"
            if MATCH.search(name):
                paths.append((name,oid))
                acc[5]+=1
        if i!=len(data):
            raise RuntimeError("tree extent")
        return tuple(acc),tuple(paths)
    sources={}
    stats=Counter()
    for ref,commit in refs.items():
        root=commits[commit]
        totals,paths=walk(root)
        found.update(paths)
        stats.update(k for k,v in zip(NAMES,totals,strict=True) if v>0)
        if ref in ("refs/heads/main","refs/heads/research/seven-cell-robust-credit-f6484b50"):
            sources[ref]=dict(commit=commit.decode(),root=root.decode(),**dict(zip(NAMES,totals,strict=True)))
    members=sorted(set(k for k,_ in found))
    private=b"".join(h+b"\t"+name+b"\n" for name,h in sorted(found))
    with log.open("xb") as f:
        f.write(private)
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),snapshot=sha256(refpath.read_bytes()).hexdigest(),
                branches=len(refs),commits=len(set(refs.values())),roots=len({commits[x] for x in refs.values()}),
                subtrees=walk.cache_info().currsize,distinct_leaf_object_ids=len(unique),counts=stats,
                service_name_paths=len(members),service_path_variants=len(found),name_list=sha256(private).hexdigest(),
                selected=sources)


if __name__=="__main__":
    print(json.dumps(survey(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
