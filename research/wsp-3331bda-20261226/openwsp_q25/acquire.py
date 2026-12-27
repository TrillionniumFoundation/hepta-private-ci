"""Fetch a versioned public checkpoint into an isolated research directory."""
from pathlib import Path
import hashlib,json,os,time,shutil,urllib.request
REV='7ae557604adf67be50417f59c2c2f167def9a775'
ROOT=Path('q25')
WEIGHT='model.safetensors'
FILES={
'LICENSE':(11343,'6634c8cc3133b3848ec74b9f275acaaa1ea618ab'),
'config.json':(659,'0dbb161213629a23f0fc00ef286e6b1e366d180f'),
'generation_config.json':(242,'dfc11073787daf1b0f9c0f1499487ab5f4c93738'),
'merges.txt':(1671839,'20024bfe7c83998e9aeaf98a0cd6a2ce6306c2f0'),
'tokenizer.json':(7031645,'443909a61d429dff23010e5bddd28ff530edda00'),
'tokenizer_config.json':(7305,'07bfe0640cb5a0037f9322287fbfc682806cf672'),
'vocab.json':(2776833,'4783fe10ac3adce15ac8f358ef5462739852c569'),
WEIGHT:(988097824,'fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe')}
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
            url='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/'+REV+'/'+name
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
