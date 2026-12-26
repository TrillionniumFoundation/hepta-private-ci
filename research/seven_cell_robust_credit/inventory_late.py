"""Identify the current main changes and stream-check every ordinary file at this exact ref."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from main_inventory import NOW,tree

END="eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e"
LAB=Path(__file__).resolve().parent
HEAD="refs/heads/research/seven-cell-robust-credit-f6484b50"


def run(repo,late,early):
    def refs(p):
        return {k:v for v,k in (r.split() for r in p.read_text().splitlines())}
    a,b=refs(early),refs(late)
    recorded=json.loads((LAB/"main_inventory.json").read_bytes())
    census=json.loads((LAB/"coexist_late.json").read_bytes())
    if (b["refs/heads/main"]!=END or a["refs/heads/main"]!=NOW or
            sha256(early.read_bytes()).hexdigest()!=recorded["snapshot"] or
            sha256(late.read_bytes()).hexdigest()!=census["snapshot"] or len(b)!=census["branches"]["n"]):
        raise ValueError("snapshot")
    before,old=tree(repo,NOW)
    current,new=tree(repo,END)
    if recorded["manifest"]!=old or not before.keys()<=current.keys():
        raise ValueError("comparison")
    delta={k for k,v in current.items() if before.get(k)!=v}
    groups=Counter(x.split(b"/")[1].decode() for x in delta)
    if not all(x.startswith(b"research/wsp_continuation_20261225_") for x in delta):
        raise ValueError("unexpected changes")
    by_blob=defaultdict(list)
    for p,(_,oid) in current.items():
        by_blob[oid].append(p)
    volumes=Counter()
    types=Counter()
    parse=Counter()
    with tempfile.TemporaryFile() as ids:
        ordered=sorted(by_blob)
        ids.write(b"\n".join(ordered)+b"\n")
        ids.seek(0)
        with subprocess.Popen(["git","-C",repo,"--no-lazy-fetch","cat-file","--batch"],
                              stdin=ids,stdout=subprocess.PIPE) as child:
            for h in ordered:
                oid,kind,n=child.stdout.readline().split()
                data=child.stdout.read(int(n))
                if oid!=h or kind!=b"blob" or sha1(b"blob "+n+b"\0"+data).hexdigest().encode()!=oid:
                    raise ValueError("object")
                if child.stdout.read(1)!=b"\n":
                    raise ValueError("boundary")
                volumes["unique"]+=len(data)
                for p in by_blob[h]:
                    volumes["path"]+=len(data)
                    if p not in delta:
                        continue
                    volumes["delta"]+=len(data)
                    suffix=Path(p.decode()).suffix
                    types[suffix]+=1
                    if suffix in (".py",".json"):
                        try:
                            if suffix==".py":
                                ast.parse(data)
                            else:
                                json.loads(data)
                        except (SyntaxError,ValueError,UnicodeError):
                            parse[suffix+"_failed"]+=1
                        else:
                            parse[suffix+"_ok"]+=1
            if child.stdout.read() or child.wait():
                raise ValueError("extra data")
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),before=NOW,now=END,branch=b[HEAD],
                refs=len(b),different_commits=len(set(b.values())),root_trees=census["unique_roots"]["n"],
                new_refs=len(b.keys()-a.keys()),removed_refs=len(a.keys()-b.keys()),
                moved=sum(a[k]!=b[k] for k in a.keys()&b.keys()),snapshot=census["snapshot"],
                prior_manifest=old,manifest=new,files=len(current),blobs=len(by_blob),
                added=len(current.keys()-before.keys()),modified=sorted(k.decode() for k in delta&before.keys()),
                groups=groups,bytes=volumes,suffixes=types,parse=parse)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
