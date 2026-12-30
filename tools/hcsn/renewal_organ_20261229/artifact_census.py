"""Recollect HCSN-named paths at the pinned revision, then validate raw bytes.

Run --checkout ROOT to collect from the local git object store, or use an
equivalent downloaded path/sha/size manifest and a directory of raw blobs.
Archives are streamed without extraction, imports, pickle or executable loads.
"""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import argparse
import gzip
import json
import subprocess
import zipfile

PIN='b5b4cf1fe2305c1c620dc2a8c77754936e439fae'
MAX_MEMBER=256*2**20
MAX_TOTAL=512*2**20
SUFFIXES={'.cc','.cpp','.cu','.h','.hepta','.hia','.hiaasm','.md','.py','.rs','.toml','.ts'}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def identity(buf):
    return sha1(b'blob %d\0'%len(buf)+buf).hexdigest()


def collect(repo,dest,manifest):
    dest.mkdir(parents=True,exist_ok=True)
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args])
    raw=git('ls-tree','-lz','-r',PIN)
    found=[]
    for row in raw.split(b'\0'):
        if not row:
            continue
        meta,path=row.split(b'\t',1)
        _,kind,oid,length=meta.decode('ascii').split()
        if kind!='blob' or b'hcsn' not in path.lower():
            continue
        found.append([path.decode(),oid,int(length)])
        target=dest/oid
        if not target.exists():
            with target.open('xb') as f:
                f.write(git('cat-file','blob',oid))
    with manifest.open('x') as f:
        json.dump(found,f,separators=(',',':'))


def consume(reader,remaining):
    count=0
    while True:
        data=reader.read(65536)
        if not data:
            return count
        count+=len(data)
        require(count<=min(MAX_MEMBER,remaining),'stream cap')


def archive(path,ext):
    if ext=='.gz':
        with gzip.open(path,'rb') as f:
            return {'files':1,'expanded':consume(f,MAX_MEMBER)}
    total,count=0,0
    with zipfile.ZipFile(path) as z:
        leaves=[item for item in z.infolist() if not item.is_dir()]
        require(sum(it.file_size for it in leaves)<=MAX_TOTAL,'total cap')
        for it in leaves:
            require(it.file_size<=MAX_MEMBER,'member cap')
            with z.open(it) as f:
                n=consume(f,MAX_TOTAL-total)
            require(n==it.file_size,'incomplete archive')
            total+=n
            count+=1
    return {'files':count,'expanded':total}


def census(rows,cache):
    by_id=defaultdict(list)
    stats=defaultdict(Counter)
    manifest=sha256()
    for path,oid,size in sorted(rows):
        require('hcsn' in path.lower() and len(oid)==40 and int(oid,16)>=0 and size>=0,'path')
        ext=Path(path).suffix.lower() or '(none)'
        by_id[oid].append((path,ext,size))
        stats[ext].update(paths=1,path_bytes=size)
        manifest.update(('%s\0%s\0%d\n'%(path,oid,size)).encode())
    require(len(rows)==len({r[0] for r in rows})==2625 and len(by_id)==2295,'wrong coverage')
    total=0
    just_text=set()
    archives=defaultdict(Counter)
    failures=[]
    for oid,items in sorted(by_id.items()):
        source=cache/oid
        buf=source.read_bytes()
        require(identity(buf)==oid and all(len(buf)==n for _,_,n in items),'identity '+oid)
        total+=len(buf)
        for ext in set(ext for _,ext,_ in items):
            stats[ext].update(unique_blobs=1,unique_bytes=len(buf))
            if ext in SUFFIXES:
                just_text.add(oid)
            if ext in ('.zip','.npz','.gz'):
                try:
                    r=archive(source,ext)
                except (ValueError,RuntimeError,OSError,EOFError,zipfile.BadZipFile) as exc:
                    failures.append([oid,ext,type(exc).__name__])
                else:
                    archives[ext].update(streams=1,members=r['files'],expanded_bytes=r['expanded'])
    require(sum(size for _,_,size in rows)==133947280 and len(just_text)==925,'baseline')
    return dict(commit=PIN,script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        path_identity_sha256=manifest.hexdigest(),paths=len(rows),unique=len(by_id),
        bytes_by_path=sum(r[2] for r in rows),bytes_unique=total,previous=len(just_text),
        added=len(by_id)-len(just_text),multi_path_objects=sum(len(v)>1 for v in by_id.values()),
        objects_with_multiple_suffixes=sum(len(set(t[1] for t in v))>1 for v in by_id.values()),
        by_extension=dict(sorted(stats.items())),streamed=dict(sorted(archives.items())),
        failed_archives=failures,scope='fixed HCSN paths only, raw identity and container integrity')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('manifest',type=Path)
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--checkout',type=Path)
    args=parser.parse_args()
    require(not args.out.exists(),'choose a new output')
    if args.checkout:
        collect(args.checkout,args.cache,args.manifest)
    result=census(json.loads(args.manifest.read_text()),args.cache)
    with args.out.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
