"""Read-only, owner-side acquisition of the author's public, independent
entity MFCC bank. No MP3, no user-supplied voices and no credentials.
Bound all transfers to the pinned source size. Never extract ZIP paths.
"""
from pathlib import Path
import sys,os,time,hashlib,struct,json,io,re,zipfile,zlib,shutil
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import numpy as np
from meta_range import section,need
N=411411394
DICT='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
HEAD='c1285f28f9b02ec635a316c06821e5e39a8d6556a26297c136084a98daafb689'
TAIL='3e952e16c2397a193b261544573dc7dd0dae244d082cea52f5016fd40409374e'
CD='d9c9e4dff34a6f698b59cb89a736071c79a368b57ffd4f25db42baf86d54d855'
def digest(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    z=hashlib.sha256()
    with p.open('rb')as f:
        for data in iter(lambda:f.read(1024*1024),b''):z.update(data)
    return z.hexdigest()
def transfer(meta,path):
    """Continue a partially verified contiguous prefix. Download small ranges,
    persist each, and append in order. Public Google Drive anonymous only."""
    from concurrent.futures import ThreadPoolExecutor
    cache=path.parent/'pending'
    cache.mkdir(mode=0o700,exist_ok=True)
    offset=path.stat().st_size if path.exists()else 0
    need(0<=offset<=N)
    def fetch(at):
        size=min(2_000_000,N-at)
        q=cache/f'chunk-{at:012d}'
        if q.is_file()and q.stat().st_size==size:return q
        for j in range(6):
            try:
                payload=section(meta,at,size)
                need(payload is not None and len(payload)==size)
                if at==0:need(digest(payload[:65536])==HEAD)
                tmp=q.with_suffix('.new')
                tmp.write_bytes(payload)
                tmp.rename(q)
                return q
            except (ValueError,OSError,TimeoutError)as e:
                if getattr(e,'code',0)in(401,403,404):raise
                time.sleep(min(30,2**j))
        raise ValueError('public range unavailable')
    jobs=range(offset,N,2_000_000)
    with ThreadPoolExecutor(max_workers=5)as pool:
        for idx,(at,chunk)in enumerate(zip(jobs,pool.map(fetch,jobs),strict=True)):
            b=chunk.read_bytes();need(len(b)==min(2_000_000,N-at))
            with path.open('ab')as f:
                need(f.tell()==at);f.write(b);f.flush();os.fsync(f.fileno())
            chunk.unlink()
            if idx%10==0:print('bytes',at+len(b),flush=True)
    need(path.stat().st_size==N)
def review(path,labels):
    lines=labels.decode('utf8').splitlines();need(len(lines)==43234)
    terms=[]
    for i,row in enumerate(lines):
        index,name=row.split('\t');need(int(index)==i and name)
        terms.append(name)
    need(len(set(terms))==43234)
    with path.open('rb')as f:
        need(digest(f.read(65536))==HEAD)
        f.seek(N-65536);tail=f.read(65536);need(digest(tail)==TAIL)
        j=tail.rfind(b'PK\x05\x06');need(j>=0)
        n,size,start=struct.unpack_from('<HII',tail,j+10)
        need(n==43234 and size==2669398)
        f.seek(start);need(digest(f.read(size))==CD)
    names=set();dtypes=set();widths=set();amount=0;shapes=set();length=[];unique=set();empty=0
    with zipfile.ZipFile(path,'r')as z:
        entries=z.infolist();need(len(entries)==n)
        for e in entries:
            m=re.fullmatch(r'entity-([0-9]+)\.npy',e.filename)
            need(m and e.flag_bits&1==0 and 0<e.file_size<=1_000_000 and e.compress_type in (0,8))
            idx=int(m[1]);need(0<=idx<n and idx not in names)
            names.add(idx);widths.add(len(m[1]))
            raw=z.read(e);need(raw[:6]==b'\x93NUMPY' and zlib.crc32(raw)==e.CRC)
            a=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=1024)
            need(a.dtype.kind=='f'and a.ndim==2 and np.isfinite(a).all())
            dtypes.add(a.dtype.str);shapes.add(a.shape[1]);length.append(a.shape[0])
            amount+=a.nbytes;empty+=int(a.size==0)
            unique.add(digest(a.tobytes()))
    need(names==set(range(n)))
    return dict(rows=n,official_id_coverage='0..43233',dict_unique=len(set(terms)),widths=sorted(widths),
                columns=sorted(shapes),dtypes=sorted(dtypes),min_frames=min(length),max_frames=max(length),
                empty=empty,total_array_bytes=amount,distinct_raw_arrays=len(unique),
                file_bytes=N,sha256=file_sha(path),original_dictionary_sha256=DICT,
                central_directory_sha256=CD,source_catalogue=CAT,program=file_sha(Path(__file__)))
def main(catalogue,dictionary,dest):
    need(file_sha(catalogue)==CAT)
    meta=json.loads(catalogue.read_bytes())['entity/kb_entity.npz']
    need(meta['size']==N)
    source=dictionary.read_bytes();need(digest(source)==DICT)
    dest.mkdir(mode=0o700,exist_ok=True)
    stage=dest/'entity.partial';out=dest/'kb_entity.npz';labels=dest/'kb_entity_dict.txt'
    if not out.exists():
        need(shutil.disk_usage(dest).free>N+100000000)
        transfer(meta,stage);summary=review(stage,source)
        stage.rename(out)
    else:summary=review(out,source)
    if not labels.exists():
        with labels.open('xb')as f:f.write(source)
    need(file_sha(labels)==DICT)
    return summary
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==4)
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
