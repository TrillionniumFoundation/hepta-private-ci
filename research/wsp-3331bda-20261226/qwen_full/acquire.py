"""Fetch a versioned public checkpoint into an isolated research directory."""
from pathlib import Path
import hashlib,json,os,time,shutil,urllib.request
REV='2fc06364715b967f1860aea9cf38778875588b17'
WEIGHT='model.safetensors-00001-of-00001.safetensors'
ROOT=Path('qwen35')
FILES={
'LICENSE':(11544,'f938136e3adacfd92be087f6e113b5d6d97f678f'),
'config.json':(2907,'715f0448b9d38103211f0ad88bbb4d6e4f4be8c9'),
'model.safetensors.index.json':(50900,'f691cefdb79d73270895ebd6d9594ddcecfc1838'),
'chat_template.jinja':(7755,'0ef09f214eaa6d9bca297988afc1454b5827b2c7'),
'tokenizer_config.json':(16709,'fae3ce993e07c092ad024dde45e592379fde91bb'),
'tokenizer.json':(12807982,'5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42'),
WEIGHT:(1746942600,'04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696')}
def validate(p,n,digest):
    if p.stat().st_size!=n:raise ValueError('size')
    if len(digest)==40:
        h=hashlib.sha1(('blob %d'%n).encode()+bytes(1)+p.read_bytes()).hexdigest()
    else:
        with p.open('rb') as f:
            h=hashlib.file_digest(f,'sha256').hexdigest()
    if h!=digest:raise ValueError('digest')
def ensure(name,n,digest):
    p=ROOT/name
    if not p.exists():
        tmp=ROOT/(name+'.part')
        for attempt in range(4):
            size=tmp.stat().st_size if tmp.exists() else 0
            if size==n:break
            url='https://huggingface.co/Qwen/Qwen3.5-0.8B/resolve/'+REV+'/'+name
            headers={'Accept-Encoding':'identity'}
            if size:headers['Range']='bytes=%d-%d'%(size,n-1)
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=65) as r:
                    if size and (r.status!=206 or r.headers.get('Content-Range')!='bytes %d-%d/%d'%(size,n-1,n)):
                        raise ValueError('range')
                    if not size and r.status!=200:raise ValueError('response')
                    with tmp.open('ab') as f:
                        if f.tell()!=size:raise ValueError('concurrent modification')
                        step=2**20
                        while size<n:
                            chunk=r.read(min(step,n-size))
                            if not chunk:raise IOError('incomplete')
                            f.write(chunk);size+=len(chunk)
                            if size%(64*step)==0:print(size,flush=True)
                        if r.read(1):raise ValueError('oversize')
                break
            except (OSError,TimeoutError) as e:
                print('transport',type(e).__name__,getattr(e,'code',None),size,flush=True)
                if attempt==3:raise RuntimeError('transfer failed') from None
                time.sleep(3+attempt)
        validate(tmp,n,digest)
        if p.exists():raise ValueError('conflict')
        tmp.rename(p)
    validate(p,n,digest)
    print(name,n,'verified',flush=True)
if __name__=='__main__':
    os.umask(0o077)
    ROOT.mkdir(mode=0o700,exist_ok=True)
    if shutil.disk_usage(ROOT).free<4_000_000_000:raise MemoryError('disk')
    for k,t in FILES.items():ensure(k,*t)
