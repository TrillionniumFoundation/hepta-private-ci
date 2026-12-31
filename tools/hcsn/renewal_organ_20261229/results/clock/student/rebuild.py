"""Recompute the readout by normal equations, check exact canonical bytes; no writes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import learn as L

def check(data,f):
    raw=(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    expected=(ROOT/f).read_bytes()
    print(f,len(raw),L.sha(raw),'expected',L.sha(expected),flush=True)
    L.check(raw==expected,'rebuild drift '+f)

if __name__=='__main__':
    src,teacher=[Path(p).resolve() for p in sys.argv[1:3]]
    weights,sweep=L.train(src,teacher,batches=80,tune=24)
    check(weights,'clock_weights.json')
    check(sweep,'dev2_sweep.json')
