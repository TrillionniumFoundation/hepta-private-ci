"""Combine raw public signal moments with binary64 scalar arithmetic."""
import hashlib,struct,json,os,math
from pathlib import Path
def H(b):return hashlib.sha256(b).hexdigest()
def calculate():
    count=0
    mean=[0.]*9
    scatter=[0.]*9
    sources=[]
    for key in (2,3,4):
        raw=Path('r%d.bin'%key).read_bytes()
        sources.append(H(raw))
        n,*v=struct.unpack('<Q18d',raw)
        if n!=1140*125:raise ValueError('sample count')
        ratio=n/(count+n)
        factor=count*n/(count+n)
        for i in range(9):
            diff=v[i]-mean[i]
            mean[i]+=ratio*diff
            scatter[i]=scatter[i]+v[i+9]+factor*diff*diff
        count+=n
    sig=[math.sqrt(t/count) for t in scatter]
    if not all(math.isfinite(a) for a in mean+sig) or min(sig)<=0:raise ValueError('header')
    body=struct.pack('<18d',*mean,*sig)
    with Path('header.bin').open('xb') as f:
        f.write(body);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(body),packets=sources,samples=count,sha=H(body))
if __name__=='__main__':print(json.dumps(calculate(),sort_keys=True))
