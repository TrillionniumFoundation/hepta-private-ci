"""Private acquisition of the published GRID Lombard files. Does not extract files or inspect individual utterances."""
from pathlib import Path
import hashlib,os,sys,json,zipfile,urllib.request,shutil,time
RECORD='https://zenodo.org/records/3736465/files/'
FILES={
 'alignment':(2532345,'0cd68f258d1dbf15f05c3681f8715bab'),
 'json':(64938,'070bf2b1570d9381215e7e57d8f58a21'),
 'audio':(652614041,'fa0cfc739705323b53ba50e148b3a144'),
 'front':(837239327,'63b546f53267ae3f4cffe0c772317ce1')}
def name(kind):return 'lombardgrid_'+kind+'.zip'
def validate(path,n,md5):
    assert path.stat().st_size==n
    with path.open('rb')as f:
        identity=hashlib.file_digest(f,'md5').hexdigest()
    assert identity==md5
    with path.open('rb')as f:
        observed=hashlib.file_digest(f,'sha256').hexdigest()
    with zipfile.ZipFile(path,'r')as z:
        meta=z.infolist()
        assert len(meta)<50000 and sum(v.file_size for v in meta)<12*10**9
        assert all(not Path(i.filename).is_absolute()and '..' not in Path(i.filename).parts for i in meta)
        assert len({i.filename for i in meta})==len(meta)
        count=sum(not v.is_dir()for v in meta)
        assert z.testzip()is None
    return dict(bytes=n,md5=identity,sha256=observed,files=count)
def acquire(d,k):
    length,verify=FILES[k]
    d.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=d/name(k)
    if target.exists():return validate(target,length,verify)
    tmp=d/(name(k)+'.part')
    size=tmp.stat().st_size if tmp.exists()else 0
    assert shutil.disk_usage(d).free>length-size+2*10**9
    if size<length:
        headers={'Accept-Encoding':'identity'}
        if size:headers['Range']='bytes=%d-'%size
        req=urllib.request.Request(RECORD+name(k)+'?download=1',headers=headers)
        with urllib.request.urlopen(req,timeout=75)as r:
            if size:
                assert r.status==206 and r.headers.get('Content-Range','').startswith('bytes %d-'%size)
            else:assert r.status==200
            with tmp.open('ab'if size else'xb')as f:
                while size<length:
                    b=r.read(min(1048576,length-size))
                    if not b:raise IOError('short file')
                    f.write(b);size+=len(b)
                assert not r.read(1)
    audit=validate(tmp,length,verify)
    os.link(tmp,target);tmp.unlink()
    return audit
if __name__=='__main__':
    os.umask(0o077)
    d=Path(sys.argv[1])
    for k in sys.argv[2:]:
        print(k,json.dumps(acquire(d,k),sort_keys=True),flush=True)
