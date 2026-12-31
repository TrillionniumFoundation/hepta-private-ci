"""Local public research archive, no extraction, no member-supplied paths."""
from pathlib import Path
import urllib.request,hashlib,os,zipfile
URL='https://huggingface.co/datasets/HAL-9001/spider-databases/resolve/4a01bbac6520cd35b216db9e1724e5e1ada60aa4/spider_data.zip'
N=205800266
SHA='00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate(p):
    need(p.stat().st_size==N,'size')
    with p.open('rb')as f:need(hashlib.file_digest(f,'sha256').hexdigest()==SHA,'sha256')
    with zipfile.ZipFile(p)as z:
        files=z.infolist()
        need(len(files)<=10000 and len(set(x.filename for x in files))==len(files),'members')
        return dict(sha256=SHA,bytes=N,entries=len(files),sqlite=sum(x.filename.endswith('.sqlite')for x in files),
            largest_sqlite=max(x.file_size for x in files if x.filename.endswith('.sqlite')),
            expanded=sum(x.file_size for x in files),root={x.filename:x.file_size for x in files if x.filename.endswith('.json')and x.filename.count('/')<=1})
def fetch(path):
    path=Path(path)
    if path.exists():return validate(path)
    stage=path.with_name(path.name+'.partial')
    for trial in range(12):
        start=stage.stat().st_size if stage.exists()else 0
        if start==N:break
        stop=min(start+33554432,N)-1
        req=urllib.request.Request(URL,headers={'Range':f'bytes={start}-{stop}','Accept-Encoding':'identity'})
        try:
            with urllib.request.urlopen(req,timeout=90)as f:
                partial=f.status==206
                if partial:
                    need(f.headers.get('Content-Range')==f'bytes {start}-{stop}/{N}','range')
                else:need(f.status==200,'status')
                if not partial and start:
                    # Compare any duplicated prefix before resuming.
                    with stage.open('rb')as src:
                        while buf:=src.read(524288):need(buf==f.read(len(buf)),'prefix')
                with stage.open('ab')as g:
                    while raw:=f.read(524288):
                        start+=len(raw);need(start<=N,'length')
                        g.write(raw)
        except OSError as err:
            if err.errno in (28,122):raise
            print('transient',type(err).__name__,err.errno,getattr(err,'code',None),flush=True)
        print('received',stage.stat().st_size if stage.exists()else 0,flush=True)
    result=validate(stage)
    os.link(stage,path)
    stage.unlink()
    return result
