"""Retrieve public tagged source text as inert bytes. Never import or execute corpus code."""
from pathlib import Path
import hashlib,json,sys,time,urllib.request
VERSIONS=[["numpy/numpy","v2.2.0","numpy/lib/_function_base_impl.py","3fa9c5f99d95352ffc29ade5d33531ccc1f90ead"]]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def gather(where):
    where.mkdir(exist_ok=True)
    records={}
    for k,(repo,ref,name,expected) in enumerate(VERSIONS):
        url='https://raw.githubusercontent.com/'+repo+'/'+ref+'/'+name
        target=where/(str(k)+'.bytes')
        if target.exists():data=target.read_bytes()
        else:
            for t in range(3):
                try:
                    with urllib.request.urlopen(url,timeout=55) as f:
                        assert f.status==200 and f.geturl()==url
                        data=f.read(800000)
                    if blob(data)==expected:break
                except OSError:
                    time.sleep(1.)
            else:raise ValueError('unavailable locked edition '+name)
            with target.open('xb') as out:out.write(data)
        assert 131072<len(data)<800000 and blob(data)==expected
        data.decode('utf-8-sig')
        records[str(k)]=dict(url=url,git_blob=expected,bytes=len(data),sha256=sha(data))
    return records
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    print(json.dumps(gather(Path(sys.argv[1])),indent=1,sort_keys=True))
