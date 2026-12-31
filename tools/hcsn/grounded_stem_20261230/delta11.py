"""Reconstruct the changed tree frontier offline and optionally verify every added blob."""
from pathlib import Path
from hashlib import sha1,sha256
import json,sys,subprocess
from collections import Counter

HERE=Path(__file__).resolve().parent
BASE="150d86734f323326bdee2cc64099614ad49a31c8"
HEAD="734d86aa6e5b26f519125186af5f1753fa8e489f"
ROOTS=["ca106ee1065e3d9268845bed9a8bf0e83bc6f345","c9085d5bae9ef4e3a560f768f483c2060d9b009c"]

def check(v,msg='proof'):
    if not v:
        raise ValueError(msg)

def oid(kind,b):
    return sha1(f'{kind} {len(b)}\0'.encode()+b).hexdigest()

def manifest():
    trees=json.loads((HERE/'delta11_trees.json').read_bytes())
    for k,entries in trees.items():
        check(len(set(name for m,name,h in entries))==len(entries))
        check(all(m in ('040000','100644','100755','120000','160000') and '/' not in n and n not in ('.','..','') for m,n,h in entries))
        b=b''.join(m.lstrip('0').encode()+b' '+n.encode()+b'\0'+bytes.fromhex(h) for m,n,h in entries)
        check(k==oid('tree',b),k)
    visits=set()
    used=set()
    added={}
    def walk(prefix,left,right):
        visits.add(prefix)
        def items(k):
            if k is None:
                return {}
            used.add(k)
            return {n:(m,h) for m,n,h in trees[k]}
        a,b=items(left),items(right)
        check(a.keys()<=b.keys(),'removal')
        for n,(m,h) in b.items():
            if a.get(n)==(m,h):
                continue
            p=prefix+n
            if m=='040000':
                check(n not in a or a[n][0]==m,'type')
                walk(p+'/',a.get(n,('',None))[1],h)
            else:
                check(n not in a and m in ('100644','100755') and p not in added,p)
                added[p]=h
    walk('',*ROOTS)
    check(set(trees)==used)
    check(len(added)==308 and len(set(added.values()))==293)
    return added,len(visits),len(trees)

def read():
    expected,dirs,count=manifest()
    actual={}
    sizes={}
    for line in (HERE/'delta11.tsv').read_text().splitlines()[1:]:
        h,z,d,n=line.split('\t')
        check(n not in actual and len(d)==64 and int(z)>=0)
        actual[n]=h
        sizes[n]=(int(z),d)
    check(expected==actual,'tree differs')
    return expected,sizes,dirs,count

def run(root=None,repo=None):
    added,bounds,dirs,n=read()
    if repo is not None:
        for commit,tree in zip([BASE,HEAD],ROOTS,strict=True):
            check(subprocess.check_output(['git','-C',str(repo),'rev-parse',commit+'^{tree}']).decode().strip()==tree,'root')
    groups=Counter()
    for p,h in sorted(added.items()):
        groups['/'.join(p.split('/')[:3 if p.startswith('tools/') else 2])]+=1
        if root is not None:
            f=root/p
            check(f.resolve().is_relative_to(root.resolve()) and f.is_file() and not f.is_symlink(),'file')
            b=f.read_bytes()
            check(oid('blob',b)==h and bounds[p]==(len(b),sha256(b).hexdigest()),p)
    return dict(base=BASE,head=HEAD,roots=ROOTS,directories=dirs,distinct_trees=n,paths=len(added),
            unique_blobs=len(set(added.values())),bytes=sum(x for x,_ in bounds.values()),groups=dict(groups))
if __name__=='__main__':
    paths=list(map(Path,sys.argv[1:]))
    result=run(*paths)
    print(json.dumps(dict(result,bytes_checked=bool(paths),commits_checked=len(paths)==2),sort_keys=True))
