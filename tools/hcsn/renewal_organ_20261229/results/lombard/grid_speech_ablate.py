"""Small fixed ablation family on development voices only."""
import numpy as np
from grid_vocoder import edited,encode,decode
from grid_audio_reader import consume
import json,hashlib
CANDIDATES=[(1.,0.),(0.,1.),(1.,1.),(1.,.65),(1.5,1.),(1.5,.65)]
def measure(w,readers):
    out=[]
    for strength,mix in CANDIDATES:
        series=[encode(edited(w,i,j,strength=strength,mix=mix))for j in range(4)for i in range(4)]
        z={'strength':strength,'mix':mix,'wave_sha':hashlib.sha256(b''.join(series)).hexdigest()}
        for name,reader in readers.items():
            pred=np.array([consume(reader,decode(item))for item in series])
            p=pred.argmax(1)
            margin=np.sort(pred,axis=1)[:,-1]-np.sort(pred,axis=1)[:,-2]
            z[name]=dict(scores=pred[:4].tolist(),pred=p.reshape(4,4).tolist(),direct=int((p[:4]==np.arange(4)).sum()),
                 correct=int((p==np.tile(np.arange(4),4)).sum()),min_gap=float(margin.min()))
        out.append(z)
    return out
