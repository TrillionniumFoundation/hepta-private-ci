"""Fetch fixed public GPT-2 data, never code or pickle."""
import urllib.request,hashlib,os,shutil,json,struct,sys
from pathlib import Path
REV='607a30d783dfa663caf39e06633721c8d4cfcd7e'
DATA={'config.json':(665,'10c66461e4c109db5a2196bff4bb59be30396ed8'),
      'merges.txt':(456318,'226b0752cac7789c48f0cb3ec53eda48b7be36cc'),
      'vocab.json':(1042301,'1f1d9aaca301414e7f6c9396df506798ff4eb9a6'),
      'model.safetensors':(548105171,'248dfc3911869ec493c76e65bf2fcf7f615828b0254c12b473182f0f81d3a707')}
def collect(dest):
    dest.mkdir(exist_ok=True)
    if shutil.disk_usage(dest).free<3500000000:raise OSError("free space")
    for f,(n,expected) in DATA.items():
        p=dest/f
        if not p.exists():
            tmp=p.with_suffix('.tmp')
            with urllib.request.urlopen('https://huggingface.co/openai-community/gpt2/resolve/'+REV+'/'+f,timeout=50) as src,tmp.open('xb') as dst:
                while dst.tell()<=n:
                    block=src.read(min(1<<20,n+1-dst.tell()))
                    if not block:break
                    dst.write(block)
        else:tmp=p
        if tmp.stat().st_size!=n:raise ValueError('size')
        with tmp.open('rb') as g:sha=hashlib.file_digest(g,'sha256').hexdigest()
        check=sha if len(expected)==64 else hashlib.sha1(b'blob '+str(n).encode()+b'\0'+tmp.read_bytes()).hexdigest()
        if check!=expected:raise ValueError('digest')
        if tmp!=p:
            os.link(tmp,p)
            tmp.unlink()
        print(f,n,sha,flush=True)
    with (dest/'model.safetensors').open('rb') as f:
        n=struct.unpack('<Q',f.read(8))[0]
        if n>1<<20:raise ValueError('header')
        d=json.loads(f.read(n))
    print(len(d),list(d)[:8],list(d)[-5:],flush=True)
if __name__=='__main__':collect(Path(sys.argv[1]))
