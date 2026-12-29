from pathlib import Path
import hashlib,json,os,time,sys,base64,zlib,subprocess as sp
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def emit(label,data):
    raw=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    print(label,sha(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
def utc():return time.strftime('%FT%TZ',time.gmtime())
def index(tree):
    raw=sp.check_output(['git','--no-optional-locks','ls-files','-s','-z'],cwd=tree,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_ALLOW_PROTOCOL':'file'})
    data={}
    for item in raw.rstrip(b'\0').split(b'\0'):
        row,path=item.split(b'\t',1);mode,k,stage=row.decode().split();check(stage=='0'and mode in ('100644','100755','120000'),'mode')
        data[os.fsdecode(path)]=(k,mode)
    return sha(raw),data
def summarize(values):
    vals=sorted(set(values));return dict(count=len(vals),digest=sha(''.join(vals).encode()))
def prefixes(values):
    vals=sorted(set(values));short={k[:10]for k in vals}
    check(len(short)==len(vals),'use longer object names')
    return dict(**summarize(vals),suffix=base64.b64encode(bytes.fromhex(''.join(sorted(short)))).decode())
def old(root):
    os.nice(14)
    prior=root/'step14/unified46';area=root/'step15/strict'
    before=utc();origin,rows=index(prior)
    check(origin=='d9dc98ebe99539ff38fb80b54209224f90cb54af81a1e1e4a3dd50c6344cf75a'and len(rows)==22106,'legacy index')
    ids={h for h,_ in rows.values()}
    # Only the historical index is used here. No old physical coverage is assumed.
    targets=[area/n for n in ('distfiles','dist30','dist31','official37','joint33/dist')]
    oldcache=area/'cache/content_addressable/sha256'
    media=set();directory=0;physical=0;total=0
    for folder in targets:
        if not folder.is_dir()or folder.is_symlink():continue
        for p in folder.iterdir():
            if p.is_symlink()or not p.is_file():continue
            media.add(file_sha(p));physical+=1;total+=p.stat().st_size
    for branch in oldcache.iterdir():
        p=branch/'file'
        if not p.is_file()or p.is_symlink():continue
        check(len(branch.name)==64 and file_sha(p)==branch.name,'known cached artifact')
        directory+=1;total+=p.stat().st_size;media.add(branch.name)
    check(index(prior)[0]==origin,'old snapshot')
    return dict(utc=[before,utc()],index=origin,entries=len(rows),identities=prefixes(ids),
        archive=prefixes(media),verified_dist=physical,verified_cache=directory,total=total)
