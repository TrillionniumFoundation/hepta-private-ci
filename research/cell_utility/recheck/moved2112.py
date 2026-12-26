"""Inventory changes between verified branch snapshots without executing incoming files."""
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess as sp
import sys

from .verify import require


def compare(repo, objects, before, after, omit):
    def run(*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",repo,*args])

    raw=run("diff-tree","--no-renames","-r","--no-commit-id","--raw","--no-abbrev","-z",before,after)
    entries=raw.split(b"\0")
    require(entries[-1]==b"" and len(entries)%2==1,"partial path list")
    result=dict(before=before,after=after,paths=len(entries)//2,diff=sha256(raw).hexdigest())
    if omit:
        return dict(result,self_excluded=True)
    counts=Counter()
    failures=[]
    content=sha256()
    with sp.Popen(["git","--no-lazy-fetch","-C",objects,"cat-file","--batch"],
                  stdin=sp.PIPE,stdout=sp.PIPE) as proc:
        for meta,path in zip(entries[::2],entries[1::2]):
            mode,target,old,key,status=meta.split()
            counts[status.decode()]+=1
            if target not in (b"100644",b"100755"):
                continue
            proc.stdin.write(key+b"\n")
            proc.stdin.flush()
            token,kind,size=proc.stdout.readline().split()
            require(key==token and kind==b"blob","missing regular content")
            data=proc.stdout.read(int(size))
            require(len(data)==int(size) and proc.stdout.read(1)==b"\n","partial read")
            require(sha1(b"blob "+size+b"\0"+data).hexdigest().encode()==key,"malformed object")
            counts["read"]+=1
            counts["bytes"]+=len(data)
            content.update(sha256(path+b"\0"+data).digest())
            if path.endswith(b".json"):
                try:
                    json.loads(data)
                except (UnicodeError,ValueError):
                    failures.append(key.decode())
                else:
                    counts["json"]+=1
        proc.stdin.close()
        require(proc.wait()==0,"read failed")
    return dict(result,counts=dict(counts),bad_json=failures,content=content.hexdigest())


def check(pins,h,h_obj,c,c_obj):
    result={}
    for key,repo,store in (("hepta",h,h_obj),("chain",c,c_obj)):
        result[key]=[compare(repo,store,*row) for row in pins[key]]
    return result


if __name__=="__main__":
    fixed=json.loads(Path(__file__).with_name("moved2112.json").read_bytes())
    print(json.dumps(check(fixed,*sys.argv[1:]),indent=2,sort_keys=True))
