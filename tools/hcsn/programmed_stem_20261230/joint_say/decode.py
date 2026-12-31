"""Each recognizer receives a bare 16 kHz waveform only, in a fresh decoding session."""
from pathlib import Path
import json,sys,hashlib,tempfile,contextlib,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from judge import judge
from projection import require
import numpy as np


@contextlib.contextmanager
def decoder(mode,bundle):
    if mode=='vosk':
        with judge(bundle) as v:
            yield lambda x:v.transcript(x)[0]
    elif mode=='full':
        from compat import Full
        yield Full().decode
    elif mode=='wide':
        from compat import Listener
        with tempfile.TemporaryDirectory(dir=bundle) as tmp:
            v=Listener(tmp)
            yield lambda x:v.decode(x,'wide',16000)
    else:raise ValueError('mode')


def run(folder,bundle,mode):
    files=sorted(folder.glob('*.raw'))
    require(len(files)==538)
    opened=time.monotonic()
    seq=folder/(mode+'.jsonl')
    # Partial results may only be resumed for the exact same ordered PCM inputs.
    rows=[] if not seq.exists() else [json.loads(s) for s in seq.read_text().splitlines()]
    require(len(rows)<=len(files))
    with decoder(mode,bundle) as decode,seq.open('a') as fp:
        for i,p in enumerate(files):
            b=p.read_bytes()
            h=hashlib.sha256(b).hexdigest()
            if i<len(rows):
                require(rows[i][0]==h)
                continue
            text=decode(np.frombuffer(b,'<i2').copy())
            fp.write(json.dumps([h,text],separators=(',',':'))+'\n')
            fp.flush()
            if i%32==31 or i+1==len(files):
                print(mode,i+1,round(time.monotonic()-opened,2),flush=True)
    print(mode,hashlib.sha256(seq.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
