"""Compare two real lock blobs. Only package identity and dependency deltas leave this process."""
import json
from pathlib import Path
import re
import subprocess
import sys

OLD="a3ceebc722895edaebeb58d73987ee1bfeae185c"
NEW="ad7517944c396491cd08f1dc5f0dd12e221a795c"


def compare(repo):
    def get(oid):
        return subprocess.check_output(["git","-C",str(repo),"--no-replace-objects","cat-file","blob",oid])
    a,b=get(OLD),get(NEW)
    before,after=[v.split(b"[[package]]") for v in (a,b)]
    if len(before)!=len(after):
        raise ValueError("package count")
    diff=[]
    for x,y in zip(before,after):
        if x==y:
            continue
        name=re.match(rb'\nname = "([A-Za-z0-9_-]+)"\n',x).group(1).decode()
        fields=[]
        left=x.splitlines(keepends=True)
        right=y.splitlines(keepends=True)
        if not b"dependencies = [\n" in left:
            raise ValueError("not a dependency array")
        i=0
        for row in right:
            if i<len(left) and left[i]==row:
                i+=1
            else:
                if not (left.index(b"dependencies = [\n")<i<=left.index(b"]\n")):
                    raise ValueError("outside dependency array")
                fields.append(re.fullmatch(rb' "([a-zA-Z0-9_. -]+)",\n',row).group(1).decode())
        if i!=len(left):
            raise ValueError("removed or reordered dependency")
        diff.append(dict(package=name,added=fields))
    if len(diff)!=1 or len(diff[0]["added"])!=8:
        raise ValueError("unexpected delta")
    return dict(original=OLD,published=NEW,original_bytes=len(a),published_bytes=len(b),
                packages=len(before)-1,delta=diff)


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True))
