"""Content by digest from statically configured test stores, with no external listener."""
import hashlib,os,sys,struct,json
from pathlib import Path
def need(x,msg):
    if not x:raise ValueError(msg)
def h(data):return hashlib.sha256(data).digest()
def put(d,b):
    p=d/h(b).hex()
    if not p.exists():
        q=d/('.new.'+str(os.getpid()))
        with q.open('xb')as fh:
            fh.write(b)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(q,p)
        parent=os.open(d,os.O_DIRECTORY)
        try:os.fsync(parent)
        finally:os.close(parent)
    need(not p.is_symlink() and p.read_bytes()==b,'store readback')
def serve(d,req):
    need(len(req)==36 and req[:4]==b'GET1','request')
    p=d/req[4:].hex()
    need(p.is_file() and not p.is_symlink(),'availability')
    b=p.read_bytes()
    need(h(b)==req[4:],'digest')
    return struct.pack('>I',len(b))+b
def response(req,res):
    need(len(req)==36 and req[:4]==b'GET1' and len(res)>=4,'framing')
    b=res[4:]
    need(struct.unpack('>I',res[:4])[0]==len(b)and h(b)==req[4:],'response')
    return b
def manifest(data):
    need(len(data)==108,'manifest')
    magic,layout,k,width,n,m=struct.unpack('<4sBBHHH',data[:12])
    need(magic==b'I16L' and layout in (0,1)and 0<k<16 and width==257,'shape')
    need(n==(771*k+7)//8 and m==(771*(16-k)+7)//8,'piece sizes')
    return layout,k,n,m,data[12:44],data[44:76],data[76:108]
def open_piece(b,sz,bits,digest):
    need(len(b)==sz and h(b)==digest,'piece')
    value=int.from_bytes(b,'little')
    out=[]
    for i in range(771):
        value,v=divmod(value,1<<bits)
        out.append(v)
    need(value==0,'padding')
    return out
def loads(root,b,first,second=None):
    need(h(b)==root,'root')
    layout,k,n,m,matrix,x,y=manifest(b)
    head=open_piece(first,n,k,x)
    gap=1<<(16-k)
    v=[a*gap-32768 for a in head]
    if second is not None:
        tail=open_piece(second,m,16-k,y)
        v=[z+t for z,t in zip(v,tail)]
        need(h(struct.pack('<771h',*v))==matrix,'matrix')
    return v,layout,0 if second is not None else gap-1
def infer(model,row):
    v,layout,err=model
    need(len(row)==257 and all(type(x)is int and -8<=x<=8 for x in row),'features')
    loss=sum(min(t,0)*err for t in row)
    gain=sum(max(t,0)*err for t in row)
    score=[sum(x*v[j*3+c if layout else c*257+j]for j,x in enumerate(row))for c in range(3)]
    for c in range(3):
        if all((score[c]+loss,-c)>(score[j]+gain,-j)for j in range(3)if j!=c):return c
    return None
def select(d,root):
    man=(d/root.hex()).read_bytes()
    need(h(man)==root,'published root')
    a,b=manifest(man)[5:]
    model=loads(root,man,(d/a.hex()).read_bytes(),(d/b.hex()).read_bytes())
    current=d/'CURRENT'
    tmp=d/('.select.'+str(os.getpid()))
    with tmp.open('xb')as f:
        f.write(root)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,current)
    parent=os.open(d,os.O_DIRECTORY)
    try:os.fsync(parent)
    finally:os.close(parent)
    return model
def active(d):
    root=(d/'CURRENT').read_bytes()
    need(len(root)==32,'pointer')
    man=(d/root.hex()).read_bytes()
    a,b=manifest(man)[5:]
    return root,loads(root,man,(d/a.hex()).read_bytes(),(d/b.hex()).read_bytes())
