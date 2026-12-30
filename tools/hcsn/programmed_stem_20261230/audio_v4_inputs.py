"""Read-only FSDD input selector. Same order and validation rules as audio_v3.

Free Spoken Digit Dataset contributors, CC BY-SA 4.0
https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1
Take the first 4096 samples at 8 kHz, scale PCM16 by 1/32768 and zero-pad.
Use the official recordings directory or an exact local subset fetched by blob.
No recordings distributed. Keep file names, labels and speakers out of model inputs.
"""
import hashlib
import io
import json
from pathlib import Path
import wave

import numpy as np

COMMIT='26eb9aaf76e81b692f806f9140c2d2777410d7a1'
PINS='37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d'
SPEAKERS=('theo','yweweler')


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def groups():
    result={}
    for s in SPEAKERS:
        names=[]
        for d in range(10):
            rank=sorted((f'{d}_{s}_{i}.wav' for i in range(50)),
                        key=lambda n:_sha(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode()))
            names+=rank[15:25]
        result[s]=tuple(sorted(names,key=lambda n:_sha(('audio-causal-v3:'+n).encode())))
    return result


def manifest():
    return dict(commit=COMMIT,pins=PINS,rank_inclusive=[16,25],sample_rate=8000,
                ordered_names_sha256={s:_sha('\n'.join(names).encode()) for s,names in groups().items()})


def load(folder,pins):
    """Return {speaker: (x float32[100,4096], lengths int32[100], y uint8[100])}."""
    raw=Path(pins).read_bytes()
    if _sha(raw)!=PINS or json.loads(raw)['publisher_commit']!=COMMIT:
        raise ValueError('source manifest changed')
    inventory={n:(size,tag) for n,size,tag in json.loads(raw)['records']}
    output={}
    for s,names in groups().items():
        x=np.zeros((len(names),4096),np.float32)
        lengths=np.empty(len(names),np.int32)
        for i,n in enumerate(names):
            p=Path(folder)/n
            size,blob=inventory[n]
            if p.is_symlink() or p.stat().st_size!=size:
                raise ValueError('unexpected input path or size')
            b=p.read_bytes()
            if len(b)!=size or hashlib.sha1(b'blob '+str(size).encode()+bytes(1)+b).hexdigest()!=blob:
                raise ValueError('unexpected Git object identity')
            with wave.open(io.BytesIO(b)) as w:
                if (w.getnchannels(),w.getframerate(),w.getsampwidth(),w.getcomptype())!=(1,8000,2,'NONE'):
                    raise ValueError('expected mono PCM16, 8000 Hz')
                samples=np.frombuffer(w.readframes(4096),dtype='<i2')
                lengths[i]=min(w.getnframes(),4096)
                if len(samples)!=lengths[i] or lengths[i]<200:
                    raise ValueError('truncated recording')
                x[i,:len(samples)]=samples.astype(np.float32)/32768
        output[s]=(x,lengths,np.array([int(n[0]) for n in names],dtype=np.uint8))
    return output


if __name__=='__main__':
    print(json.dumps(manifest(),indent=2))
