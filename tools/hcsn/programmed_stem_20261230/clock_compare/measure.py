"""Validate the fixed archive and all gain fields, run same-process JS CPU microbenchmarks."""
from pathlib import Path
import json,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'clock_machine'))
from clock import load
from replay import actual
from proofs import Kernel

def measure():
    k=Kernel()
    x=actual()
    assert x.shape==(3,912)
    payload=dict(t=k.T.tolist(),w=k.W.tolist(),raw=x.ravel().tolist(),levels=[y.tolist() for y in load().levels()])
    raw=subprocess.run(['/usr/bin/node',str(HERE/'compare.js')],input=json.dumps(payload).encode(),stdout=subprocess.PIPE,check=True)
    return json.loads(raw.stdout)
if __name__=='__main__':print(json.dumps(measure(),sort_keys=True,indent=1))
