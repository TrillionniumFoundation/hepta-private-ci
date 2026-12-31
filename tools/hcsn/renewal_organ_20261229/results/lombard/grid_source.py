"""Source adapter. Either local complete ZIP, or verified ZIP assembled in memory from a ranged resumption."""
import io,hashlib,zipfile,urllib.request
from grid_acquire import FILES,RECORD,name,validate
def front_source(d):
    sz,md=FILES['front']
    target=d/name('front')
    if target.is_file():
        print('front',validate(target,sz,md),flush=True)
        return target
    tmp=d/(target.name+'.part')
    offset=tmp.stat().st_size
    assert 0<offset<sz
    req=urllib.request.Request(RECORD+target.name+'?download=1',headers={'Range':'bytes=%d-'%offset,'Accept-Encoding':'identity'})
    fp=io.BytesIO()
    with tmp.open('rb')as f:
        while buf:=f.read(1048576):fp.write(buf)
    assert fp.tell()==offset
    with urllib.request.urlopen(req,timeout=120)as r:
        assert r.status==206 and r.headers['Content-Range']=='bytes %d-%d/%d'%(offset,sz-1,sz)
        while fp.tell()<sz:
            b=r.read(min(1048576,sz-fp.tell()))
            if not b:raise IOError('short response')
            fp.write(b)
        assert not r.read(1)
    assert hashlib.md5(fp.getbuffer()).hexdigest()==md
    digest=hashlib.sha256(fp.getbuffer()).hexdigest()
    with zipfile.ZipFile(fp)as z:
        items=z.infolist()
        assert len(items)<50000 and sum(i.file_size for i in items)<12*10**9
        assert len({i.filename for i in items})==len(items)
        assert z.testzip()is None
        print('front',sz,digest,sum(not v.is_dir()for v in items),flush=True)
    fp.seek(0)
    return fp
