"""Resume a verified GPT-2 public file. A complete digest is required before loading."""
from pathlib import Path
import urllib.request,hashlib,os,time,shutil,sys
REV="607a30d783dfa663caf39e06633721c8d4cfcd7e"
def resume(d):
    tmp=d/'model.tmp'
    out=d/'model.safetensors'
    expected=548105171
    if out.exists():
        tmp=out
    if not tmp.exists():tmp.touch(exist_ok=False)
    if shutil.disk_usage(d).free<3500000000:raise OSError("free space")
    for trial in range(12):
        base=tmp.stat().st_size
        if base==expected:break
        if base>expected or tmp==out:raise ValueError('size')
        req=urllib.request.Request('https://huggingface.co/openai-community/gpt2/resolve/'+REV+'/model.safetensors',headers={'Range':'bytes=%d-'%base})
        print(trial,base,flush=True)
        try:
            with urllib.request.urlopen(req,timeout=120) as src:
                if src.status!=206 or src.headers.get('Content-Range')!='bytes %d-%d/%d'%(base,expected-1,expected):
                    print('range not available',src.status,flush=True)
                    raise ValueError('range')
                with tmp.open('ab') as f:
                    if f.tell()!=base:raise ValueError('changed file')
                    while f.tell()<expected:
                        b=src.read(min(262144,expected-f.tell()))
                        if not b:break
                        f.write(b)
                        if f.tell()%(1<<24)==0:print(f.tell(),flush=True)
        except OSError as e:
            print(type(e).__name__,getattr(e,'code',0),flush=True)
            time.sleep(2)
    if tmp.stat().st_size!=expected:raise ValueError('incomplete')
    with tmp.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!='248dfc3911869ec493c76e65bf2fcf7f615828b0254c12b473182f0f81d3a707':
            raise ValueError('invalid digest')
    if tmp!=out:
        os.link(tmp,out)
        tmp.unlink()
    print('verified',out.stat().st_size,flush=True)
if __name__=='__main__':resume(Path(sys.argv[1]))
