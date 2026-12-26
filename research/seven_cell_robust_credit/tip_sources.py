"""Build a deduplicated index of source and documentation at branch tips. Do not extract file contents."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from pathlib import Path
import json
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
EXCLUDE=re.compile(rb"(?i)(?:^|[._-])(secrets?|tokens?|credentials?|private|raw|originals?|archives?|logs?|seeds?|auth[-_]profiles?|passwords?|keychain|keyring|sessions?|dumps?|uploads?)(?:[._-]|$)")
TYPES={k.encode() for k in "rs hia hepta py sh bash ps1 toml md mdx rst c h cc cpp hpp js mjs ts tsx jsx swift cu metal s go java kt cs proto bzl bazel yml yaml sql".split()}
FAMILIES=["hepta-agentd","hepta-neuron","hepta-learning-artifacts","hepta-learning-ledger","hepta-infer-worker-host",
          "hepta-ndu","hepta-memory","hepta-types","hia","research","tools","experiments"]


def index(repo,refs,dest):
    state=json.loads((HERE/"tree_nlu.json").read_bytes())
    if sha256(refs.read_bytes()).hexdigest()!=state["snapshot"]:
        raise ValueError("tip inventory")
    selected={line.split()[0] for line in refs.read_bytes().splitlines()}
    process=subprocess.Popen(["git","-C",repo,"--no-lazy-fetch","cat-file","--batch","--batch-all-objects","--unordered"],
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    trees={}
    roots=set()
    for line in process.stdout:
        oid,kind,n=line.split()
        payload=process.stdout.read(int(n))
        if process.stdout.read(1)!=b"\n":
            raise ValueError("extent")
        if kind not in (b"tree",b"commit"):
            continue
        if sha1(kind+b" "+n+b"\0"+payload).hexdigest().encode()!=oid:
            raise ValueError("object")
        if kind==b"tree":
            trees[oid]=payload
        elif oid in selected:
            roots.add(payload.splitlines()[0].split()[1])
    if process.wait() or len(roots)!=state["roots"]:
        raise ValueError("root count")
    reserved=set()
    all_ids=set()
    files=defaultdict(set)
    visited=set()
    scope={name.encode():name for name in FAMILIES}
    stack=[(r,"other",False) for r in roots]
    while stack:
        item=stack.pop()
        if item in visited:
            continue
        visited.add(item)
        t,group,excluded=item
        data=trees[t]
        i=0
        while i<len(data):
            j=data.index(b"\0",i)
            mode,name=data[i:j].split(b" ",1)
            child=data[j+1:j+21].hex().encode()
            i=j+21
            if mode==b"160000":
                continue
            skip=excluded or bool(EXCLUDE.search(name))
            if mode==b"40000":
                stack.append((child,scope.get(name,group),skip))
                continue
            all_ids.add(child)
            suffix=name.lower().rsplit(b".",1)[-1]
            if skip or mode not in (b"100644",b"100755"):
                reserved.add(child)
            elif suffix in TYPES:
                files[child].add(group+"."+suffix.decode())
    if len(all_ids)!=state["distinct_leaf_object_ids"] or len({t for t,_,_ in visited})!=state["subtrees"]:
        raise ValueError("traversal")
    inventory=sorted(files.keys()-reserved)
    groups=Counter()
    extensions=Counter()
    with dest.open("xb") as file:
        for oid in inventory:
            labels=files[oid]
            groups.update({k.split(".")[0] for k in labels})
            extensions.update({k.split(".")[1] for k in labels})
            file.write(oid+b" "+",".join(sorted(labels)).encode()+b"\n")
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),snapshot=state["snapshot"],
                index=sha256(dest.read_bytes()).hexdigest(),groups=groups,extensions=extensions,
                unique=len(inventory),excluded_source_alias=len(files.keys()&reserved),leaves=len(all_ids))


if __name__=="__main__":
    print(json.dumps(index(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
