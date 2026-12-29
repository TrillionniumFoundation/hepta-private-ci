"""Only derived signs and digests leave this in-memory reader."""
import hashlib
from datetime import datetime,timedelta
from decimal import Decimal
import json
from pathlib import Path
from score import *
import sys

HERE=Path(__file__).resolve().parent
PLAN='45c3ad3e2df9c2354ac806531381805bb3deccd868fa6c1ec4a940113816b8ee'
SCRIPT='5b8e8e50a2093b2309e78739c3627f56b5b47b0e57e2fe1b4e7ec02be4c68854'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def read(source):
    if not __debug__:raise ValueError('assertions required')
    assert sha((HERE/'PLAN_ZH.md').read_bytes())==PLAN and sha((HERE/'score.py').read_bytes())==SCRIPT
    b=source.read_bytes()
    assert sha(b)==SOURCE and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==GIT
    h,*rows=b.splitlines()
    assert len(rows)==17420 and h.decode('utf-8-sig').split(',')[-1]=='OT'
    values=[]
    for j,raw in enumerate(rows[:ORIGINS[-1]+5]):
        t,*x=raw.decode('ascii').split(',')
        assert len(x)==7
        tick=datetime.fromisoformat(t)
        if j:assert tick-previous==timedelta(hours=1)
        previous=tick
        values.append(Decimal(x[-1]))
        assert values[-1].is_finite()
    signs=[0]+[int(a>b)-int(a<b) for a,b in zip(values[1:],values)]
    out=[]
    for j,origin in enumerate(ORIGINS):
        x=encode([signs[origin-n] for n in range(16)])
        bits=[int(signs[origin+k]>0) for k in range(1,5)]
        # Commit context, exact horizon and signs as a fixed-width object.
        base=b'fixture.ett.ot.up.v1\0'+bytes.fromhex(SOURCE)+bytes.fromhex(PLAN)
        proof=sha(base+origin.to_bytes(8,'big')+bytes(bits))
        out.append(dict(origin=origin,bits=bits,commitment=proof,input_q24=x))
    return dict(plan=PLAN,score_source=SCRIPT,source=SOURCE,rows=out)

if __name__=='__main__':
    print(json.dumps(read(Path(sys.argv[1])),sort_keys=True,indent=2))
