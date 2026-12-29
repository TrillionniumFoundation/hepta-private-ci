"""Incremental HRS1 requests fixed to the authenticated index and decoded prefix."""
from pathlib import Path
import hashlib,base64,runpy,sys,json
P=Path(__file__).resolve().parent
receiver=runpy.run_path(str(P/"stripe409.py"))["Receiver"]
assign=runpy.run_path(str(P/"minimize_roles.py"))["minimize_roles"]
KEY='2a4001310e1b9142a3909e68f9a026832496e012b7af63cb72e0df473431791a'
# Published prefix bounds for the four-frame fixture. Verify them after header acquisition.
ENDS=[1383,1772,2090,2899]
LIVE=[7,5,6,3]
def ck(x,n):
    if not x:raise ValueError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def ask(r,i):
    needed=r.missing(0,ENDS[i],LIVE[i])
    planned,status=assign(58,82,[(1000000,1000000)]*3,[(m,q) for _,m,q in needed])
    ck(planned is not None and status['certified'],'feasibility')
    _,masks=planned
    out={}
    for j,role in enumerate("ABC"):
        take=sum(1<<stripe for (stripe,m,q),sel in zip(needed,masks) if sel&(1<<j))
        if take:
            out[role]=r.request(role,take)
    return out
def consume(path,step):
    r=receiver((path/'index.bin').read_bytes(),KEY)
    receipts=[]
    for i in range(step):
        queries=ask(r,i)
        before=r.ledger.copy()
        for role,request in queries.items():
            ident=str(i+1)+role
            ck((path/(ident+".req")).read_bytes()==request,'exact query')
            response=(path/(ident+".reply")).read_bytes()
            r.accept(response,request)
        prefix=r.read(0,ENDS[i])
        ck(not r.missing(0,ENDS[i]),'prefix')
        ck(i==3 or r.missing(ENDS[i],r.size-ENDS[i]),'partial')
        diff={k:v-before[k]for k,v in r.ledger.items()}
        ck(diff['new_share_B']==diff['payload_B'],'once')
        receipts.append(dict(sequence=i+1,roles=sorted(queries),end=ENDS[i],digest=sha(prefix),counts=diff))
    return r,receipts
if __name__=='__main__':
    root=P/"responses"
    k=int(sys.argv[1])
    ck(1<=k<=5,'round')
    r,events=consume(root,k-1)
    for role,frame in (ask(r,k-1) if k<5 else {}).items():
        p=root/(str(k)+role+".req")
        if not p.exists():
            with p.open('xb') as f:f.write(frame)
        ck(p.read_bytes()==frame,'query')
    if k==5:ck(sha(r.full())==r.total_sha256,'archive')
    print(json.dumps(dict(completed=events,counts=r.ledger),indent=2,sort_keys=True))
