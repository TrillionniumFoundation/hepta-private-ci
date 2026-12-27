"""Reconstruct the 22:00 GitHub sweep directly from two pinned older TSVs and deltas."""
import json
from pathlib import Path
import sys

from scan82 import check,fold,read,HERE


def source(root,n):
    old = json.loads((HERE/"snap82.json").read_bytes())
    name = ("h2112.tsv","c2112.tsv")[n]
    p,h = next((p,h) for p,h in old[0]["files"] if p.endswith("/"+name))
    body = read(root/"0"/p,h)
    pairs = [line.split("\trefs/heads/") for line in body.decode().splitlines()]
    heads = {k:h for h,k in pairs}
    for key,a,b in old[n]["sweep"]["moves"]:
        check(heads[key]==a)
        heads[key] = b
    check(fold(heads)==json.loads((HERE/"scan82.json").read_bytes())["scans"][n]["end"])
    return heads


def scan(heads,row,root):
    before = fold(heads)
    past = set(heads.values())
    s = row["sweep"]
    check({"main","del","moves","added","size","distinct"}<=s.keys() and not s["del"])
    check({"changes","new"}<=row.keys())
    check(len({k for k,_,_ in s["moves"]})==len(s["moves"]))
    check([r["branch"] for r in row["changes"]]==[v[0] for v in s["moves"]])
    check([r["branch"] for r in row["new"]]==[v[0] for v in s["added"]])
    for record,(name,a,b) in zip(row["changes"],s["moves"],strict=True):
        check(heads[name]==a and record["from"]==a and record["to"]==b and a!=b)
        heads[name] = b
    for record,(name,b) in zip(row["new"],s["added"],strict=True):
        check(name not in heads and record["from"] in past and record["to"]==b)
        heads[name] = b
    check(s["main"]==heads["main"])
    changes = row["changes"]+row["new"]
    sizes = []
    for c in changes:
        check(c["status"]=="ahead")
        if c["to"]=="daa2c6ab73f9d89bf11d73fccb08154979c9ac23":
            from scan_integration import verify
            verify(c,json.loads((HERE/"inventory155.json").read_bytes()))
        elif c["paths"]>=300:
            from scan_tree import verify
            verify(c,root)
        for p,h in c["docs"]:
            check(not Path(p).is_absolute() and ".." not in Path(p).parts and p.endswith(".md"))
            sizes.append(len(read(root/"delta"/c["to"]/p,h)))
    check(len(heads)==s["size"] and len(set(heads.values()))==s["distinct"])
    return dict(start=before,end=fold(heads),heads=len(heads),unique=s["distinct"],main=heads["main"],
                moved=len(s["moves"]),added=len(s["added"]),commits=sum(c["commits"] for c in changes),
                paths=sum(c["paths"] for c in changes),docs=len(sizes),bytes=sum(sizes))


def run(previous,latest):
    refs = json.loads((HERE/"snap88.json").read_bytes())
    return [scan(source(previous,i),r,latest) for i,r in enumerate(refs)]


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
