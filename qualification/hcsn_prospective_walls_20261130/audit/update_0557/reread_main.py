"""Independently re-read the current captured main tree, validating object ID and payload hash."""
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import sys
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
from refresh import git,read_refs,read_objects,MARKER

def main():
    here=Path(__file__).resolve().parent;repo=root/'delta.git'
    refs=read_refs(here/'result/ls-remote.tsv');head=refs['HEAD'].decode()
    files=defaultdict(list)
    for rec in git(repo,'ls-tree','-rz',head).rstrip(b'\0').split(b'\0'):
        entry,p=rec.split(b'\t',1);mode,typ,oid=entry.split();assert typ==b'blob';files[oid].append(p.decode())
    old={}
    with gzip.open(root/'recovered/history.tsv.gz','rb') as f:
        for row in f:
            if row[:40] in files:old[row[:40]]=row
    h=hashlib.sha256();changed=[];matched=[];size=0
    def read(oid,typ,payload):
        nonlocal size
        assert typ==b'blob'
        plain=b'\0' not in payload;match=bool(plain and MARKER.search(payload))
        rec=b'\t'.join([oid,str(len(payload)).encode(),hashlib.sha256(payload).hexdigest().encode(),str(int(plain)).encode(),str(int(match)).encode()])+b'\n'
        if oid in old:assert rec==old[oid]
        else:changed.append(dict(oid=oid.decode(),paths=files[oid],bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()))
        if match:matched.extend(files[oid])
        size+=len(payload);h.update(rec)
    read_objects(repo,files,read)
    out=dict(main=head,paths=sum(map(len,files.values())),objects=len(files),bytes=size,body_ledger_sha256=h.hexdigest(),already_verified=len(old),new=changed,hcsn_paths=sorted(matched))
    (here/'main.json').write_text(json.dumps(out,indent=2)+'\n');print(head,len(files),size,len(old),len(changed),h.hexdigest(),flush=True)
if __name__=='__main__':main()
