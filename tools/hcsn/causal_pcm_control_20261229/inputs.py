"""Bounded development input. Never read other waveform paths or emit samples."""
from pathlib import Path
import io
import wave
import json
import re
import hashlib
import numpy as np

ROWS=64
WIDTH=4096
RATE=8000
PIN='f599ca1b15eb4b4c369b5eb35e65005537b07abc8b97a022e479e9a427818214'


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def inventory(source):
    selected=json.loads(Path(source).read_bytes())['theo']
    digest=hashlib.sha256(json.dumps(selected,separators=(',',':')).encode()).hexdigest()
    require(digest==PIN and len(selected)==ROWS and len({r[0] for r in selected})==ROWS,
            'development identity')
    return selected


def load(source,folder):
    selected=inventory(source)
    x=np.zeros((ROWS,WIDTH),dtype=np.float64)
    n=np.zeros(ROWS,dtype=int)
    for i,(name,size,blob) in enumerate(selected):
        require(re.fullmatch(r'[0-9]+_theo_[0-9]+\.wav',name),'development only')
        raw=(Path(folder)/name).read_bytes()
        require(len(raw)==size and hashlib.sha1(b'blob '+str(size).encode()+b'\0'+raw).hexdigest()==blob,
                'object digest')
        with wave.open(io.BytesIO(raw),'rb') as f:
            require((f.getnchannels(),f.getframerate(),f.getsampwidth(),f.getcomptype())==(1,RATE,2,'NONE'),
                    'mono signed PCM16 at 8 kHz')
            k=min(WIDTH,f.getnframes())
            words=np.frombuffer(f.readframes(k),'<i2')
            require(len(words)==k and k>0,'sample count')
        x[i,:k]=words.astype(np.float64)/32768.
        n[i]=k
    require(n.sum()==190330 and np.all((x*x).sum(1)>0),'valid lengths')
    return x,n
