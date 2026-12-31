"""Apply or undo the pinned 0.1B delta. No NumPy, source conversations or VM required."""
from pathlib import Path
import sys,os,base64,hashlib,zlib,json,tempfile

HERE=Path(__file__).resolve().parent
OLD='520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f'
NEW='fffdccae9f39f74f4de9a141ee5f59add458846deb0aaa1262e039e0bde358bf'
PATCH='45713184e3537f72421ceba62cdd03da2090facedec45890e7a0653cafd69fb7'
SIZE=403296368
N=69942
def check(v,k):
    if not v:
        raise ValueError(k)
def read_packet(folder):
    chunks=[]
    for i in range(8):
        p=folder/('redial_xor.part%02d'%i)
        check(p.is_file() and not p.is_symlink() and p.stat().st_size==(38500 if i<7 else 32772),'part')
        chunks.append(p.read_bytes())
    return b''.join(chunks)
def decode(raw):
    check(hashlib.sha256(raw).hexdigest()==PATCH,'patch')
    d=json.loads(raw)
    chunks=d.pop('pieces')
    check(d==dict(parent=OLD,target=NEW,size=SIZE,changed=N) and len(chunks)==4,'packet')
    masks=[]
    stop=0
    n=0
    for offset,data in chunks:
        check(stop<=offset<SIZE and offset%4==0,'offset')
        decoder=zlib.decompressobj()
        buf=decoder.decompress(base64.b64decode(data,validate=True),8388609)
        check(0<len(buf)<=8388608 and not len(buf)%4 and decoder.eof
              and not decoder.unused_data and not decoder.unconsumed_tail,'mask')
        stop=offset+len(buf)
        check(stop<=SIZE,'length')
        n+=sum(v!=0 for v in memoryview(buf).cast('I'))
        masks.append((offset,buf))
    check(n==N,'count')
    return masks
def file_hash(f):
    f.seek(0)
    return hashlib.file_digest(f,'sha256').hexdigest()
def apply(src,dst,undo=False,folder=HERE):
    a,b=(NEW,OLD) if undo else (OLD,NEW)
    check(src.is_file() and src.stat().st_size==SIZE,'size')
    if dst.is_symlink() or dst.exists():
        raise FileExistsError(dst)
    masks=decode(read_packet(folder))
    # Private, verified staging then an exclusive atomic link. Never mutate either input.
    with tempfile.TemporaryDirectory(dir=dst.parent) as td:
        stage=Path(td)/'image'
        with stage.open('x+b') as out:
            os.fchmod(out.fileno(),0o600)
            with src.open('rb') as f:
                h=hashlib.sha256()
                for data in iter(lambda:f.read(2**20),b''):
                    h.update(data)
                    out.write(data)
                check(out.tell()==SIZE and h.hexdigest()==a,'wrong source')
            for offset,mask in masks:
                out.seek(offset)
                data=out.read(len(mask))
                check(len(data)==len(mask),'short')
                x=int.from_bytes(data,'little')^int.from_bytes(mask,'little')
                out.seek(offset)
                out.write(x.to_bytes(len(mask),'little'))
            out.flush()
            os.fsync(out.fileno())
            check(file_hash(out)==b,'wrong output')
        os.link(stage,dst)
    return dict(source=a,destination=b,changed=N,undo=undo,bytes=SIZE,patch=PATCH,
        spans=[[offset,len(mask)] for offset,mask in masks])
if __name__=='__main__':
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=='--undo',
          'expected INPUT OUTPUT [--undo]')
    print(json.dumps(apply(Path(sys.argv[1]),Path(sys.argv[2]),len(sys.argv)==4),sort_keys=True))
