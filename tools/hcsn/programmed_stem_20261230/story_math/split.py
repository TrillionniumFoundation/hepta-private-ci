"""Freeze splits without reading gold, types, formulae or problem IDs."""
import hashlib,json,re,sys
from pathlib import Path
repo='arkilpatel/SVAMP'
commit='78e727689e1c1bebfc4be39c446898e8e10b0518'
oid='aad093525105c6331581d7082250b9c22578271e'
def h(b):return hashlib.sha256(b).hexdigest()
def pack(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def normalize(s):
    return ' '.join(re.findall('[a-z]+|#',re.sub(r'\d+(?:\.\d+)?','#',s.lower())))
def capture(path):
    b=path.read_bytes()
    assert len(b)==339970 and hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid
    raw=json.loads(b)
    assert len(raw)==1000
    text=[[x['Body'],x['Question']] for x in raw]
    assert all(isinstance(z,str) for pair in text for z in pair)
    return text
def divide(text):
    # All questions about an identical number-normalized body stay together.
    return ['dev' if int(h(('hepta-sv-1/'+normalize(x)).encode())[:8],16)%4==0 else 'hold' for x,_ in text]
def freeze(path,output):
    text=capture(path);split=divide(text)
    output.mkdir(exist_ok=False)
    for mode in ['dev','hold']:
        items=[x for x,z in zip(text,split,strict=True) if z==mode]
        (output/(mode+'.json')).write_bytes(pack(items))
    report=dict(commit=commit,oid=oid,inputs=h(pack(text)),split=h(pack(split)),
        panels={mode:dict(n=split.count(mode),sha=h((output/(mode+'.json')).read_bytes())) for mode in ['dev','hold']})
    print(json.dumps(report,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    freeze(*map(Path,sys.argv[1:]))
