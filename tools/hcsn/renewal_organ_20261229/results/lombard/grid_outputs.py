"""Build and decode the four possible packets exactly once for each evaluation environment."""
from pathlib import Path
import json,hashlib,sys
import numpy as np
from grid_visual import emit,readback
from grid_vocoder import edited,encode,decode
from grid_audio_reader import consume
from grid_linear_reader import predict
def sha(b):return hashlib.sha256(b).hexdigest()
def observe(directory):
    def load(n):return json.loads((directory/n).read_bytes())
    r=np.asarray(load('linear.json')['reader'],dtype='<f4')
    ab=load('wave_heads.json')
    first=np.asarray(ab['sentence'],dtype='<f4')
    second=np.asarray(ab['isolated'],dtype='<f4')
    w=np.asarray(load('filter.json')['coefficients'],dtype='<f4')
    rows=[];entries=[]
    for i in range(4):
        text,png,mp4=emit(i)
        wav=encode(edited(w,i,style=0,strength=1.,mix=1.))
        out=readback(text,png,mp4)
        rec=[int(consume(m,decode(wav)).argmax())for m in (first,second)]
        rows.append([int(x)for x in out]+rec+[predict(r,wav)])
        entries.append({k:dict(sha256=sha(b),bytes=len(b))for k,b in zip(('text','png','mp4','wav'),(text,png,mp4,wav))})
    return dict(emitted=rows,products=entries)
if __name__=='__main__':
    print(json.dumps(observe(Path(__file__).resolve().parent),indent=1,sort_keys=True))
