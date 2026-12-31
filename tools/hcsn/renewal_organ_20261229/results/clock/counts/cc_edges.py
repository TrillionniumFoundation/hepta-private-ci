"""Static Bernoulli envelope and synthetic failures of exchangeability."""
from pathlib import Path
from math import comb,lcm
import sys,json,hashlib
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(Path(__file__).resolve().parent),str(ROOT),str(ROOT.parent)]
import numpy as np
import cc_field as ct
from cc_freeze import frame
from cc_eval import LOCK

def bernstein(rows,n,depth=5):
    den=lcm(*(comb(n,k)for k in range(n+1)))
    v=[0]*(n+1)
    for item in rows:
        k=item['k'];v[k]=item['our_charge']*(den//comb(n,k))
    blocks=[v]
    for i in range(depth):
        pieces=[]
        for b in blocks:
            lo=[];hi=[]
            for j in range(n+1):
                lo.append(b[0]<<(n-j));hi.append(b[-1]<<(n-j))
                b=[p+q for p,q in zip(b,b[1:])]
            pieces.extend([lo,hi[::-1]])
        den<<=n;blocks=pieces
    top=max(map(max,blocks))
    bottom=max(max(p[0],p[-1]) for p in blocks)
    ct.check(bottom<=top and top*512<=den)
    return dict(depth=depth,upper_at_1e12=(top*10**12+den-1)//den,
                envelope_sample_at_1e12=(bottom*10**12)//den)

def edges(out):
    ct.check(ct.rules()[0]==LOCK)
    hist=json.loads((out/'cc_audit.json').read_text())
    score=json.loads((out/'cc_score.json').read_text())
    ct.check(hist['rule_sha']==score['rule_sha']==LOCK)
    receipt={}
    for n in (32,96):
        item=score['nonexchangeable_failure'][str(n)]
        mask=item['positive_mask'];truth=item['static_truth']
        row=[1 if (mask>>j)&1 else -1 for j in range(n)]
        old,base,fee,*_=frame(np.array([row]))
        b=int(base[0]);f=int(fee[0])
        ct.check(truth==b)
        ref=None;longest=0
        for split in range(n+1):
            gate=ct.Gate(n)
            for s in row[:split]:gate.feed(s)
            s=gate.snapshot()
            longest=max(longest,len(s))
            gate=ct.Gate.resume(s)
            for sign in row[split:]:gate.feed(sign)
            ct.check(gate.finish(b,f)==-truth)
            if ref is None:ref=gate.snapshot()
            ct.check(ref==gate.snapshot())
        wrong=json.loads(ref);wrong[0]='stale'
        try:ct.Gate.resume(json.dumps(wrong))
        except ValueError:pass
        else:raise AssertionError('bad version')
        receipt[str(n)]=dict(restarts=n+1,max_snapshot_bytes=longest,wrong_version_rejected=True,
                             point_mass_loss=1,bernoulli=bernstein(hist[str(n)],n))
    raw=(json.dumps(receipt,sort_keys=True,indent=1)+'\n').encode()
    (out/'cc_edges.json').write_bytes(raw)
    print(receipt,hashlib.sha256(raw).hexdigest())
if __name__=='__main__':edges(Path(sys.argv[2]))
