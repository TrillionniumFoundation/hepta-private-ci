"""Intersect exact Rust spelling witnesses by reachable root without assuming canonical filenames."""
from collections import Counter
from functools import lru_cache
from hashlib import sha1,sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tip_read import HERE,LINKS,SCOPE


def run(repo,refpath,index):
    baseline=json.loads((HERE/"tip_supplement.json").read_bytes())
    inv=json.loads((HERE/"tip_sources.json").read_bytes())
    if (sha256(index.read_bytes()).hexdigest()!=baseline["cache"] or
            sha256(refpath.read_bytes()).hexdigest()!=inv["snapshot"] or baseline["index"]!=inv["index"]):
        raise ValueError("content map")
    table={h:(int(a),int(b)) for h,a,b in [row.split() for row in index.read_bytes().splitlines()]}
    refs={k:h for h,k in (s.split() for s in refpath.read_bytes().splitlines())}
    heads=set(refs.values())
    tree={}
    roots={}
    cmd=["git","-C",repo,"--no-lazy-fetch","cat-file","--batch","--batch-all-objects","--unordered"]
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    for line in proc.stdout:
        h,t,n=line.split()
        data=proc.stdout.read(int(n))
        if proc.stdout.read(1)!=b"\n":
            raise ValueError("extent")
        if t==b"blob":
            continue
        if sha1(t+b" "+n+b"\0"+data).hexdigest().encode()!=h:
            raise ValueError("git object id")
        if t==b"tree":
            tree[h]=data
        elif h in heads and t==b"commit":
            roots[h]=data.splitlines()[0].split()[1]
    if proc.wait() or set(roots)!=heads:
        raise ValueError("heads")

    @lru_cache(None)
    def walk(h):
        d=m=i=0
        data=tree[h]
        while i<len(data):
            j=data.index(b"\0",i)
            mode,name=data[i:j].split(b" ",1)
            child=data[j+1:j+21].hex().encode()
            i=j+21
            if mode==b"40000":
                a,b=walk(child)
            elif name.lower().endswith(b".rs"):
                a,b=table.get(child,(0,0))
            else:
                continue
            d|=a
            m|=b
        return d,m
    def subset(mask,names):
        return [k for i,k in enumerate(names) if mask&(1<<i)]
    def summary(queries):
        union=Counter()
        links=Counter()
        pairs=Counter()
        common=Counter()
        for d,m in queries:
            types=subset(d,SCOPE)
            terms=subset(m,LINKS)
            union.update(types)
            links.update(terms)
            pairs.update("+".join(g) for g in combinations(types,2))
            if len(types)==len(SCOPE):
                common.update({"declarations_plus_"+term:1 for term in terms if term.startswith("factual_")})
                common["declarations_plus_abc"]+=int({"factual_a","factual_b","factual_c"}<=set(terms))
            common.update(all_seven_terms=int(set(SCOPE)<=set(terms)),all_seven_declarations=int(len(types)==len(SCOPE)),
                          declarations_plus_forecast=int(len(types)==len(SCOPE) and "forecast" in terms),
                          declarations_plus_service_literal=int(len(types)==len(SCOPE) and "service" in terms))
        return dict(n=len(queries),terms=links,declarations=union,pairs=pairs,totals=common)
    selected={}
    matches=sorted(h.decode() for h in heads if walk(roots[h])[0]==(1<<len(SCOPE))-1)
    for ref in (b"refs/heads/main",b"refs/heads/research/seven-cell-robust-credit-f6484b50"):
        c=refs[ref]
        d,m=walk(roots[c])
        selected[c.decode()]=dict(declarations=subset(d,SCOPE),terms=subset(m,LINKS))
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),index=baseline["cache"],selected=selected,all_seven=matches,
                branches=summary([walk(roots[h]) for h in refs.values()]),
                distinct_roots=summary([walk(t) for t in set(roots.values())]))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
