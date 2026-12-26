"""Replay complete Git tree differences beyond the first compare-page limit."""
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

from scan82 import check


def validate(h, rows):
    body = []
    names = set()
    for name,mode,digest in rows:
        check(name and "/" not in name and name not in (".","..") and name not in names)
        names.add(name)
        check(mode in ("040000","100644","100755","120000","160000"))
        check(len(digest)==40)
        body.append((mode.lstrip("0")+" "+name).encode()+b"\0"+bytes.fromhex(digest))
    buf = b"".join(body)
    check(sha1(b"tree %d\0"%len(buf)+buf).hexdigest()==h)


def walk(pair,read):
    stack = [("",*pair)]
    seen = set()
    changes = {}
    while stack:
        prefix,left,right = stack.pop()
        def contents(h):
            if h is None:
                return {}
            rows = read(h)
            validate(h,rows)
            seen.add(h)
            return {name:(mode,v) for name,mode,v in rows}
        a,b = contents(left),contents(right)
        for name in a.keys() | b.keys():
            if a.get(name)==b.get(name):
                continue
            path = prefix+name
            pm,old = a.get(name,(None,None))
            nm,new = b.get(name,(None,None))
            if "040000" in (pm,nm):
                check(pm in (None,"040000") and nm in (None,"040000"))
                stack.append((path+"/",old,new))
            else:
                changes[path] = new
    return seen,changes


def verify(c,root):
    p = root/("pool"+c["to"]+".json")
    objects = json.loads(p.read_bytes())
    seen,entries = walk(c["tree_pair"],objects.__getitem__)
    check(set(objects)==seen and len(seen)==c["tree_count"])
    check(len(entries)==c["paths"])
    check({k:v for k,v in entries.items() if k.endswith(".md") and v}==dict(c["docs"]))


def prepare(repo,record,dest):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",repo,*args])
    objects = {}
    def tree(digest):
        if digest not in objects:
            rows = []
            for entry in git("ls-tree","-z",digest).split(b"\0")[:-1]:
                meta,name = entry.split(b"\t",1)
                mode,_,h = meta.decode().split()
                rows.append([name.decode(),mode,h])
            objects[digest] = rows
        return objects[digest]
    pair = [git("rev-parse",record[k]+"^{tree}").decode().strip() for k in ("from","to")]
    check(pair==record["tree_pair"])
    walk(pair,tree)
    dest.mkdir(exist_ok=True,parents=True)
    target = dest/("pool"+record["to"]+".json")
    with target.open("x") as f:
        json.dump(objects,f)
    verify(record,dest)


if __name__=="__main__":
    for repo in json.loads(Path(sys.argv[1]).read_bytes()):
        for row in repo["changes"]+repo["new"]:
            if "tree_pair" in row:
                prepare(sys.argv[2],row,Path(sys.argv[3]))
