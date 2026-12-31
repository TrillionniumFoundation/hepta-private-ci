"""Project training coordinates only, with no prompts, cell values or answers."""
from pathlib import Path
import gzip,hashlib,json,os,struct,sys
TRAIN='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
INITIAL='b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc'
CHILD='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'
def need(x):
    if not x:raise ValueError('mobile protocol')
def data(p,h):
    need(p.name!='key.jsonl')
    v=p.read_bytes();need(hashlib.sha256(v).hexdigest()==h)
    return [json.loads(k)for k in v.split(b'\n')[:-1]]
def pack(cells,r,c):
    z=bytearray((r*c+7)//8)
    for i,j in cells:
        need(type(i)is int and type(j)is int and 0<=i<r and 0<=j<c)
        bit=i*c+j
        z[bit//8]|=1<<(bit%8)
    return bytes(z)
def encode(t,a,b):
    tables=data(t,TRAIN)
    parent=data(a,INITIAL)
    child=data(b,CHILD)
    need(len(tables)==len(parent)==len(child)==4257)
    h=[hashlib.sha256() for _ in range(3)]
    n=changed=groups=blank_in=blank_out=0
    v=bytearray(b'CAL1')
    for (grid,q),p,c in zip(tables,parent,child):
        need(len(q)==len(p)==len(c))
        diff=False
        r,w=len(grid)-1,len(grid[0])
        for t,(x,y)in enumerate(zip(p,c),1):
            u=pack(x,r,w);z=pack(y,r,w)
            meta=bytes((r,w,t));d=u!=z
            v+=meta+u+z
            for s,a in enumerate((u,z,u)):
                h[s].update(struct.pack('>H',n)+meta+bytes((s if d else 0,))+a)
            n+=1;changed+=d;diff|=d
            blank_in+=bool(x)and not y;blank_out+=bool(y)and not x
        groups+=diff
    need(n==12276 and changed==501 and groups==390)
    blob=gzip.compress(bytes(v),mtime=0)
    out=dict(episodes=4257,rows=n,revisions=changed,revised_episodes=groups,
        active_to_blank=blank_in,blank_to_active=blank_out,
        initial=INITIAL,g6=CHILD,wire=hashlib.sha256(blob).hexdigest(),
        edited=h[1].hexdigest(),baseline=h[0].hexdigest(),undo=h[2].hexdigest(),exact=True)
    return blob,out
if __name__=='__main__':
    os.umask(0o077)
    blob,out=encode(*map(Path,sys.argv[1:4]))
    folder=Path(sys.argv[4])
    with (folder/'wire.bin').open('xb')as f:f.write(blob)
    with (folder/'handoff.json').open('x')as f:json.dump(out,f,sort_keys=True)
    print(json.dumps({k:v for k,v in out.items()if type(v)is int},sort_keys=True))
