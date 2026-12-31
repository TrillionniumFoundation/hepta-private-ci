"""Apply or reverse a single pinned edit, from a raw F32 input into an absent destination."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PACKAGE='637d1e1f1ea1fe16abf4d7ff7450b52111f3116925fb82ef398e6e960e2fbc27'
ORIGIN='7d82d81f1cbad5073b28e94203c78d98ca083818bfccf6285bd479278f9f627a'
CHILD='0512a11ba6c146fdf19daef98cc7d36de6841d155c603ca43d64996acdfc594a'
BYTES=403296368

def need(x,name):
    if not x:
        raise ValueError(name)

def decode(raw):
    need(sha256(raw).hexdigest()==PACKAGE,'wrong capsule')
    q=json.loads(raw)
    need(q['origin']==ORIGIN and q['child']==CHILD,'lineage')
    body=base64.b64decode(q['changes'],validate=True)
    need(len(body)==12*q['entries'] and sha256(body).hexdigest()==q['sha256'],'length or digest')
    ops=list(struct.iter_unpack('<III',body))
    j,prev,stop=0,-1,0
    for region in q['blocks']:
        lo=region['offset']
        hi=lo+region['elements']
        need(stop<=lo<hi<=BYTES//4,'tensor bounds')
        for _ in range(region['entries']):
            i,a,b=ops[j]
            need(lo<=i<hi and prev<i and a!=b,'coordinate')
            j+=1
            prev=i
        stop=hi
    need(j==len(ops),'incomplete index')
    return ops

def install(source,target,reverse=False):
    source,target=Path(source),Path(target)
    need(type(reverse) is bool and source.is_file() and source.stat().st_size==BYTES,'input')
    need(not os.path.lexists(target),'destination exists')
    ops=decode((HERE/'sg_capsule.json').read_bytes())
    before,after=(CHILD,ORIGIN) if reverse else (ORIGIN,CHILD)
    hs,ht=sha256(),sha256()
    pos=j=0
    tmp=None
    try:
        with source.open('rb') as src, tempfile.NamedTemporaryFile(
                dir=target.parent,prefix='.hcsn-',delete=False) as dst:
            tmp=Path(dst.name)
            while pos<BYTES:
                size=min(4194304,BYTES-pos)
                buf=bytearray(src.read(size))
                need(len(buf)==size,'short input')
                hs.update(buf)
                while j<len(ops) and 4*ops[j][0]<pos+size:
                    i,a,b=ops[j]
                    if reverse:a,b=b,a
                    at=i*4-pos
                    need(0<=at<=size-4 and struct.unpack_from('<I',buf,at)[0]==a,'stale coordinate')
                    struct.pack_into('<I',buf,at,b)
                    j+=1
                ht.update(buf)
                dst.write(buf)
                pos+=size
            need(not src.read(1) and j==len(ops) and hs.hexdigest()==before and ht.hexdigest()==after,'hash')
            dst.flush()
            os.fsync(dst.fileno())
        with tmp.open('rb') as check:
            need(sha256_file(check)==after,'disk readback')
        os.link(tmp,target)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
    return dict(before=before,after=after,changed=j,bytes=pos,reverse=reverse)

def sha256_file(stream):
    h=sha256()
    for block in iter(lambda:stream.read(4194304),b''):h.update(block)
    return h.hexdigest()

if __name__=='__main__':
    need(len(sys.argv)==4 and sys.argv[1] in ('apply','reverse'),
         'python3 -IB sg_install.py apply|reverse SOURCE NEW_DESTINATION')
    print(json.dumps(install(sys.argv[2],sys.argv[3],sys.argv[1]=='reverse'),
                     sort_keys=True,separators=(',',':')))
