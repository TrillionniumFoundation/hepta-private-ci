"""I/O-only prefix of the first 4096 physical members. Preserve real keys."""
from pathlib import Path
import sys,os,re,io,json,struct,zipfile,zlib,hashlib
import numpy as np
def need(ok):
    if not ok:raise ValueError('archive validation')
def sha(b):return hashlib.sha256(b).hexdigest()
def build(cd,directory,dest):
    b=cd.read_bytes()
    need(sha(b)=='d9c9e4dff34a6f698b59cb89a736071c79a368b57ffd4f25db42baf86d54d855')
    entries=[];j=0
    while j<len(b):
        need(b[j:j+4]==b'PK\x01\x02')
        codec=struct.unpack_from('<H',b,j+10)[0]
        crc,cz,sz,n,e,m=struct.unpack_from('<IIIHHH',b,j+16)
        off=struct.unpack_from('<I',b,j+42)[0]
        key=b[j+46:j+46+n]
        need(re.fullmatch(rb'entity-[0-9]+\.npy',key)and codec in (0,8)and 0<sz<=1_000_000 and 0<cz<=1_000_000)
        entries.append((off,key,codec,crc,cz,sz));j+=46+n+e+m
    entries.sort()
    need(len(entries)==43234 and entries[0][0]==0)
    end=entries[4096][0]
    p=directory/'kb_entity.npz'
    if not p.is_file():p=directory/'entity.partial'
    need(p.stat().st_size>=end)
    with p.open('rb')as f:head=f.read(end)
    need(len(head)==end)
    dest.mkdir(exist_ok=True,mode=0o700)
    out=dest/'kb_entity.npz';part=dest/'prefix.partial'
    dig={};total=0
    with zipfile.ZipFile(part,'w')as z:
        for off,key,codec,crc,cz,sz in entries[:4096]:
            need(head[off:off+4]==b'PK\x03\x04')
            n,m=struct.unpack_from('<HH',head,off+26)
            need(head[off+30:off+30+n]==key)
            i=off+30+n+m
            v=head[i:i+cz]
            if codec==8:v=zlib.decompressobj(-15).decompress(v,sz+1)
            need(len(v)==sz and zlib.crc32(v)==crc)
            a=np.load(io.BytesIO(v),allow_pickle=False,max_header_size=1024)
            need(a.ndim==2 and a.shape[1]==20 and a.dtype.str=='<f8'and a.size>0 and np.isfinite(a).all())
            name=key.decode('ascii');dig[name]=sha(v)
            zi=zipfile.ZipInfo(name,(1980,1,1,0,0,0));zi.create_system=3;zi.external_attr=0o600<<16
            z.writestr(zi,v);total+=a.nbytes
    with zipfile.ZipFile(part,'r')as z:
        need(list(dig)==z.namelist()and len(dig)==4096)
        for key,digest in dig.items():need(sha(z.read(key))==digest)
    part.rename(out)
    return dict(program=sha(Path(__file__).read_bytes()),entries=4096,archive_bytes=out.stat().st_size,
                array_bytes=total,sha256=sha(out.read_bytes()),source_prefix_bytes=end,
                all_crc_checked=True,native_keys=True,index_order='physical',dtype='<f8',columns=20)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==4)
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
