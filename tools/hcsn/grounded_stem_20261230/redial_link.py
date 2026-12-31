"""Recompute all pending labels from each admissible ending. No test label is passed to a port."""
from pathlib import Path
from hashlib import sha256
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import redial_source as source
HERE=Path(__file__).resolve().parent
Q=1<<32
def need(ok,why):
    if not ok:
        raise ValueError(why)
def packet(data):
    return json.dumps(data,separators=(',',':')).encode()
def digest(data):
    return sha256(packet(data)).hexdigest()
def clipped(a,n,x):
    c=min(a,Q-a)//8
    return min(a+c,max(a-c,(16*a+Q*x)//(n+16)))
def cost(a,p,t):
    if a==p:
        return 0
    if not t:
        a,p=Q-a,Q-p
    v=a-p
    w=a+p
    need(15*abs(v)<=w,'log tail')
    return 1-sum((-2*Q*v**i)//(i*w**i) for i in [1,3,5,7])
def update(row,a,p,y):
    row[0]+=cost(a,p,y)
    row[1]+=(p-Q*y)**2-(a-Q*y)**2
    row[2]+=int((p>=Q//2)!=y)-int((a>=Q//2)!=y)
    row[3+10*p//Q]+=p-Q*y
    row[3+10*a//Q]-=a-Q*y
def risk(row):
    return row[0],row[1],sum(map(abs,row[3:])),row[2]
def accept(z):
    return all(x<=b for r in z for x,b in zip(risk(r),(Q,Q**2,2*Q,2),strict=True))
def settle(ledger,pending,total):
    out=[a.copy() for a in ledger]
    for t,i,a,p in pending:
        for h,d in enumerate((1,3)):
            update(out[h],a[h],p[h],int(total-t>=d))
    return out
def rollout(path,base,port=None):
    need(len(base)==64 and all(0<y<=x<Q for x,y in base),'table')
    counts=[[0]*3 for _ in base]
    ledger=[[0]*13 for _ in range(2)]
    peak=[[0]*4 for _ in range(2)]
    history=sha256()
    edits=sha256()
    payload=sha256()
    hist={k:0 for k in [16,8,4,2,1,0]}
    old=[[0]*10 for _ in range(2)]
    changed=proposed=n=dialogs=0
    with source.verify(path) as z:
        for _,_,dialog in source.read(z,'test'):
            dialogs+=1
            pending=[]
            last=0
            for event in source.steps(dialog):
                if event[0]=='end':
                    total=event[1]
                    ledger=settle(ledger,pending,total)
                    need(accept(ledger),'closed')
                    for t,i,a,p in pending:
                        counts[i][0]+=1
                        for h,d in enumerate((1,3)):
                            y=int(total-t>=d)
                            counts[i][1+h]+=y
                            old[h][10*a[h]//Q]+=a[h]-Q*y
                    history.update(b'end\n')
                    break
                _,t,i=event
                need(t>=last,'order')
                last=t
                n+=1
                a=base[i]
                c=counts[i]
                target=[clipped(a[h],c[0],c[h+1]) for h in range(2)]
                active=target!=a
                proposed+=active
                prev=[settle(ledger,pending,t+j) for j in range(4)]
                for k in ([16,8,4,2,1,0] if active else [0]):
                    p=[x+k*(u-x)//16 for x,u in zip(a,target,strict=True)]
                    need(0<p[1]<=p[0]<Q,'nested')
                    cases=[settle(row,[(t,i,a,p)],t+j) for j,row in enumerate(prev)]
                    if all(map(accept,cases)):
                        break
                else:
                    raise ValueError('identity unavailable')
                for row in cases:
                    for h in range(2):
                        peak[h]=list(map(max,peak[h],risk(row[h])))
                hist[k]+=1
                if p!=a:
                    changed+=1
                    # Only the approved integer pair reaches the ephemeral physical output.
                    if port is not None:
                        actual=port.edit(p.copy())
                        need(list(map(int,actual))==p and all(type(v) is int for v in actual),'port')
                        p=list(actual)
                    payload.update(b''.join(v.to_bytes(4,'little') for v in p))
                    edits.update(packet([n,*p])+b'\n')
                history.update(packet([t,i,*p])+b'\n')
                pending.append((t,i,a,p))
            else:
                raise ValueError('open')
    exact=[]
    for row,prior in zip(ledger,old,strict=True):
        diff=sum(abs(delta+before)-abs(before) for delta,before in zip(row[3:],prior,strict=True))
        exact.append(list(map(str,[row[0],row[1],diff,row[2]])))
    out=dict(n=n,dialogs=dialogs,moved=changed,offered=proposed,exact=exact,
          histogram={str(k):v for k,v in hist.items()},predictions=history.hexdigest(),
          peakTicks=[list(map(str,r)) for r in peak])
    # Test summary is never opened during decisions.
    ref=json.loads((HERE/'redial_result.json').read_bytes())['rows']['linked']
    for key,value in out.items():
        need(value==ref[key],key)
    return dict(**out,edits=edits.hexdigest(),order_u32le=payload.hexdigest(),base=digest(base))
def logic(path):
    train=(HERE/'redial_fit.json').read_bytes()
    need(sha256(train).hexdigest()=='eda982f3279a37e07a4b66085d65158cc9fae4eaa73e2b20bf26f77004ebff32','pin')
    return rollout(path,json.loads(train)['main']['forecasts']['fixed8'])
if __name__=='__main__':
    print(json.dumps(logic(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
