"""Verify the embedded PenDigits archive without executing upstream scripts."""
from pathlib import Path
from hashlib import sha256,sha1
import io,zipfile,re,base64
import numpy as np
def check(ok):
    if not ok:raise ValueError('expected registered artifact')
def sha(b):return sha256(b).hexdigest()
def member(source,name):
    src=source.read_bytes()
    check(sha1(b'blob %d\0'%len(src)+src).hexdigest()=='c58d80ffa13901cf65718456a940539faf10f2c0')
    encoded,=re.findall(br"^TRAIN='([a-zA-Z0-9+/=]+)'",src,re.M)
    data=base64.b64decode(encoded,validate=True)
    check(sha(data)=='42ed87db71c9c3442e6593af3ddc327375003026c9c6cfe57167b3b74cc9434d')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check(z.namelist().count(name+'.npy')==1)
        payload=z.read(name+'.npy')
    return np.load(io.BytesIO(payload),allow_pickle=False)
def features(source,split):
    check(split in ('train','test'))
    x=member(source,split+'_raw')
    check(x.dtype=='u1' and x.shape==((7494 if split=='train' else 3498),16) and x.max()<=100)
    return x
