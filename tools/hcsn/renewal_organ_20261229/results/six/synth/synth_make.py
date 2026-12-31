"""Write 100 label-free audio files in a fresh directory, plus a detached synthetic key."""
import hashlib,json,sys,io,wave,os
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PINS={
    "synth.py": "adcd5319e0886bae144120b9e8776804ece9cec1872c26258383796419da25a4",
    "synth_track.py": "6e836bd08caa73500f82c73b7623b2672777b551ebd09f21751a6de051d579e2",
    "synth_words.py": "a10712fc7ae0721e9b18ead318736c7ac8a5173c23b0de2fcfd020a3d974a86a",
    "synth_trial.py": "983d1c5213830305b13b87a9bff4efb13613f5f21bfd382107ed724397585cd6"
}
def sha(x):return hashlib.sha256(x).hexdigest()
def check(v,name):
    if not v:raise ValueError(name)
def frozen():
    check({n:sha((HERE/n).read_bytes())for n in PINS}==PINS,'source identity')
def pack(o):
    return (json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def decode(raw):
    with wave.open(io.BytesIO(raw),'rb')as f:
        n=f.getnframes()
        check(f.getsampwidth()==2 and f.getnchannels()==1 and f.getframerate()==16000 and f.getcomptype()=='NONE','wave format')
        out=np.frombuffer(f.readframes(n),dtype='<i2')
        check(raw[36:40]==b'data' and len(raw)==44+2*n and out.size==n,'metadata')
        return out
def make(root):
    os.umask(0o077)
    frozen()
    from synth_trial import suite
    from synth import wav
    out=root/'blind_wav'
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    key=[]
    order=hashlib.sha256()
    for i,(v,y)in enumerate(suite()):
        raw=wav(y,v)
        x=decode(raw)
        name='%03d.wav'%i
        (out/name).write_bytes(raw)
        check((out/name).read_bytes()==raw,'write')
        key.append(dict(file=name,samples=len(x),sha256=sha(raw),style=v,y=list(y)))
        order.update(raw)
    check(len(set(r['sha256']for r in key))==100,'identical rendering')
    (root/'synth_key.json').write_bytes(pack(key))
    receipt=dict(sources=PINS,key_sha=sha(pack(key)),ordered_wav_sha=order.hexdigest(),total_samples=sum(r['samples']for r in key))
    (root/'synth_lock.json').write_bytes(pack(receipt))
    return receipt
if __name__=='__main__':print(pack(make(Path(sys.argv[1]))).decode(),end='')
