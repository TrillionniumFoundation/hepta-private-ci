"""Source adapter. Only the stateful threshold interface is given to each teaching policy."""
from decimal import Decimal,ROUND_HALF_UP
from datetime import date
from pathlib import Path
import json,hashlib,io,csv
import numpy as np

ROOT=Path(__file__).resolve().parent
def digest(raw):return hashlib.sha256(raw).hexdigest()
def pack(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def dump(path,z):
    with Path(path).open('xb') as f:f.write(pack(z))
def seal():
    names=['PIN.json','PLAN_ZH.md','world.py','policy.py','teach.py','compare.py','../stem_capacity/bank.py',
      '../stem_capacity/editor.py','../stem_capacity/LOCAL.json','../stem_capacity/RESULTS.json','../stem.py','../stem_capacity/bound.py','../stem_capacity/params.json','../stem_capacity/LOCK.json']
    return {n:digest((ROOT/n).read_bytes()) for n in names}
def check():
    assert json.loads((ROOT/'LOCK.json').read_bytes())==seal()
def cohorts(path):
    r=Path(path).read_bytes()
    pin=json.loads((ROOT/'PIN.json').read_bytes())
    assert len(r)==pin['size'] and hashlib.sha1(b'blob '+str(len(r)).encode()+b'\0'+r).hexdigest()==pin['sha']
    src=sorted((date.fromisoformat(row['week']),Decimal(row['price_usd'])) for row in
        csv.DictReader(io.StringIO(r.decode('utf-8-sig'))) if row['price_usd'])
    data=[[] for _ in range(5)]
    rng=np.random.Generator(np.random.PCG64(741661))
    for (d0,a),(d1,b) in zip(src,src[1:]):
        if (d1-d0).days!=7 or not 1991<=d1.year<=2025:continue
        t=int(((b-a)*100).to_integral_value(rounding=ROUND_HALF_UP))
        x=max(-7,min(8,t))+7
        pos=int(rng.integers(0,6))
        gate=int(rng.integers(0,8))
        fault=(pos+1) if gate<(4 if abs(x-7)>=4 else 1) else 0
        data[(d1.year-1991)//7].append((x,fault))
    assert all(data)
    return data
def threshold(x,error):
    used=0
    def ask(q):
        nonlocal used
        assert type(q)==int and 0<=q<15 and used<6
        used+=1
        return int((x<=q)^(used==error))
    return ask
def channel(data):
    for x,w in data:yield threshold(x,w)
if __name__=='__main__':dump(ROOT/'LOCK.json',seal())
