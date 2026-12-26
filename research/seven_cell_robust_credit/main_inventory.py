"""Reconcile current main with the original audit and a second full tree read."""
from collections import Counter
from hashlib import sha1,sha256
from pathlib import Path
import ast
import json
import subprocess
import sys

BEFORE="c85ff8b89a7111f5deb37e0c42434ab78dac2026"
NOW="5bb826a44b29a15edfb3edafcae25be5f0c24461"
NEW="research/wsp_continuation_20261225_3b67/"


def tree(root,ref):
    raw=subprocess.check_output(["git","-C",root,"ls-tree","-r","-z",ref])
    records={}
    for row in raw.split(b"\0")[:-1]:
        meta,key=row.split(b"\t",1)
        mode,kind,blob=meta.split()
        if kind!=b"blob" or key in records:
            raise ValueError("tree member")
        records[key]=(mode,blob)
    return records,sha256(raw).hexdigest()


def examine(root,refpath):
    prior,old_id=tree(root,BEFORE)
    present,new_id=tree(root,NOW)
    if not prior.items()<=present.items():
        raise ValueError("changed baseline")
    new=set(present)-set(prior)
    if not all(path.startswith(NEW.encode()) for path in new):
        raise ValueError("changed surface")
    by_blob={}
    for name,item in present.items():
        by_blob.setdefault(item[1],[]).append(name)
    types=Counter()
    checks=Counter()
    sizes=Counter()
    with subprocess.Popen(["git","-C",root,"--no-lazy-fetch","cat-file","--batch"],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as child:
        for blob,paths in sorted(by_blob.items()):
            child.stdin.write(blob+b"\n")
            child.stdin.flush()
            oid,typ,size=child.stdout.readline().split()
            content=child.stdout.read(int(size))
            if (oid!=blob or typ!=b"blob" or child.stdout.read(1)!=b"\n"
                    or sha1(b"blob "+size+b"\0"+content).hexdigest().encode()!=blob):
                raise ValueError("object mismatch")
            sizes["unique"]+=len(content)
            for name in paths:
                sizes["files"]+=len(content)
                if name not in new:
                    continue
                sizes["added"]+=len(content)
                suffix=Path(name.decode()).suffix
                types[suffix]+=1
                if suffix in (".py",".json"):
                    try:
                        if suffix==".py":
                            ast.parse(content)
                        else:
                            json.loads(content)
                    except (SyntaxError,UnicodeError,ValueError):
                        checks[suffix+"_failed"]+=1
                    else:
                        checks[suffix+"_ok"]+=1
        child.stdin.close()
        if child.wait():
            raise ValueError("git")
    refs={k:v for v,k in (row.split() for row in refpath.read_text().splitlines())}
    if refs["refs/heads/main"]!=NOW:
        raise ValueError("reference moved")
    return dict(before=BEFORE,main=NOW,old_members=len(prior),members=len(present),added=len(new),
                paths=NEW,unique_blobs=len(by_blob),sizes=dict(sizes),types=dict(types),parsed=dict(checks),
                old_manifest=old_id,manifest=new_id,refs=len(refs),heads=len(set(refs.values())),
                seven_tip=refs["refs/heads/research/seven-cell-robust-credit-f6484b50"],
                snapshot=sha256(refpath.read_bytes()).hexdigest(),source=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(examine(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
