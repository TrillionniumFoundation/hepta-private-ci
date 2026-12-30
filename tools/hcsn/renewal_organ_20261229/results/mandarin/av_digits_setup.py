"""Optional public dependency staging, offline extraction. Nothing installed.
The model is subject to Apache-2.0 per https://alphacephei.com/vosk/models.
Use the original 0.3.45 Linux x86_64 wheel from PyPI. No Python module in the
wheel is imported. Only the pinned native Vosk library is used for scoring.
"""
import sys,hashlib,zipfile,stat,json
from pathlib import Path
items=(
 ('https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip',
  '3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba',45_000_000),
 ('https://files.pythonhosted.org/packages/fc/ca/83398cfcd557360a3d7b2d732aee1c5f6999f68618d1645f38d53e14c9ff/vosk-0.3.45-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.whl',
  '25e025093c4399d7278f543568ed8cc5460ac3a4bf48c23673ace1e25d26619f',12_000_000))
def digest(b):return hashlib.sha256(b).hexdigest()
def acquire(folder):
    import urllib.request
    folder.mkdir(exist_ok=False)
    for url,want,limit in items:
        with urllib.request.urlopen(url,timeout=40)as r:
            if r.geturl()!=url or r.status!=200:raise ValueError('source')
            data=r.read(limit+1)
        if len(data)>limit or digest(data)!=want:raise ValueError('inconsistent archive')
        with (folder/url.split('/')[-1]).open('xb') as f:f.write(data)
def extract(folder,target):
    target.mkdir(exist_ok=False)
    counts={};hashes={}
    for url,want,limit in items:
        name=url.split('/')[-1]
        path=folder/name
        if path.stat().st_size>limit or digest(path.read_bytes())!=want:raise ValueError('pin')
        counts[name]=path.stat().st_size
        with zipfile.ZipFile(path)as z:
            entries=z.infolist()
            if len(entries)>200 or sum(t.file_size for t in entries)>130_000_000:raise ValueError('scope')
            for t in entries:
                if t.is_dir():continue
                key=t.filename
                if name.endswith('whl')and key!='vosk/libvosk.so':continue
                if name.endswith('zip') and not key.startswith('vosk-model-small-cn-0.22/'):raise ValueError('model')
                dst=target/key
                if not dst.resolve().is_relative_to(target.resolve())or stat.S_ISLNK(t.external_attr>>16):raise ValueError('scope')
                dst.parent.mkdir(parents=True,exist_ok=True)
                raw=z.read(t)
                with dst.open('xb')as f:f.write(raw)
                hashes[key]=digest(raw)
    if 'vosk/libvosk.so' not in hashes:raise ValueError('incomplete wheel')
    return {'archives':counts,'native_and_weights':hashes,
        'extracted_bytes':sum((target/k).stat().st_size for k in hashes)}
if __name__=='__main__':
    if sys.argv[1]=='--download':acquire(Path(sys.argv[2]))
    elif sys.argv[1]=='--extract':print(json.dumps(extract(Path(sys.argv[2]),Path(sys.argv[3])),indent=2,sort_keys=True))
    else:raise ValueError('use --download or --extract')
