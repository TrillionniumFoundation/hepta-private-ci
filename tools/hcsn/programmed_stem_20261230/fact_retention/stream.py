"""Read blind path features and isolate delayed receipt access. No gold data or feedback loaded here."""
from pathlib import Path
import json,hashlib,random
from dataclasses import dataclass
D=Path(__file__).resolve().parent
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def checked(path,digest):
    b=path.read_bytes()
    assert sha(b)==digest,path.name
    return b
def source(i,j):return bool(i&1 and j&20)
def allowed(a):
    i,j=a%16,a//16
    return (i&7 in (0,1,3,7) and j&3!=1 and (j>>2)&3!=1)
VALID=[a for a in range(2048) if allowed(a)]
UNUSED=[a for a in range(2048) if not allowed(a)]
assert len(VALID)==576 and len(UNUSED)==1472
INDEX={a:i for i,a in enumerate(VALID)}
def encode(a,d,k):
    # No policy bit participates in this encoding. Preserve all old positions in the first slice.
    if a not in INDEX or d not in (2,3,4) or k not in (1,2,3):raise ValueError('unrepresentable address')
    w=min(d-2,k-1)
    return a if not w else UNUSED[576*(w-1)+INDEX[a]]
def groups(root,tag):
    prior=D.parent/'fact_decision'
    seal=json.loads((prior/'SEAL.json').read_bytes())
    limits=seal['reports'][tag]
    doc=json.loads((D.parent/'fact_world'/(tag.upper()+'_SEAL.json')).read_bytes())
    for part,ref in [('batch','requests'),('questions','questions')]:
        b=(root/'mq_world_input'/(tag+'_'+part+'.json')).read_bytes()
        assert b[-1:]==b'\n' and sha(b[:-1])==doc[ref]
    xy=json.loads(checked(root/'mq_features'/(tag+'_input.json'),limits['inputs']))
    paths=json.loads(checked(root/'mq_world_blind'/(tag+'_answers.json'),doc['predictions']))
    gates=json.loads(checked(root/'mq_gates'/(tag+'_decisions.json'),limits['outputs']))['either']
    assert len(xy)==len(paths)==len(gates)==limits['size'] and len(xy)%3==0
    rows=[]
    for r in range(0,len(xy),3):
        block=[]
        for h in range(r,r+3):
            x=xy[h]
            pred,signals=paths[h]['bound']
            if x is None:
                assert pred['agree'] is signals['winner'] is None and gates[h]==0
                continue
            i,j=x
            assert type(i)==type(j)==int and 0<=i<16 and 0<=j<128
            a=i+16*j
            d=len(signals['winner'])
            assert a in INDEX and d in (2,3,4) and pred['agree'] and int(source(i,j))==gates[h]
            block.append((a,d))
        if block:rows.append(tuple(block))
    assert sum(map(len,rows))==limits['eligible']
    return rows,limits['size']
IDS=dict(dev='4b357104931cec69f1b2338f92aff81abd05093df84af4b1098bd6af9f2e4a4e',
         new='0fa176f501d3de4b41bcc3e621a22d429a11866133764cca4cabec00d49ecdc4')
@dataclass(frozen=True)
class Envelope:
    tag:str
    offset:int
    size:int
    public:tuple
def index(tag,rows):
    # Both binary outcomes occupy exactly one character. Offsets computed from public signals only.
    out=[]
    pos=1
    for row in rows:
        n=len(pack([[a%16,a//16,0] for a,d in row]))
        out.append(Envelope(tag,pos,n,row))
        pos+=n+1
    return out
def schedules(streams):
    def pieces(x):return [x[t:t+128] for t in range(0,len(x),128)]
    a,b=streams['dev'],streams['new']
    allrows=a+b
    return dict(dev_new=(pieces(a)+pieces(b),len(pieces(a))),
                new_dev=(pieces(b)+pieces(a),len(pieces(b))),
                pooled=(pieces(allrows),0),reverse=(pieces(allrows[::-1]),0),
                shuffle=(pieces(random.Random(40909).sample(allrows,len(allrows))),0))
class Receipts:
    def __init__(self,root):
        self.root=root/'feedback_logs'
        self.touched=set()
        self.commitments=[]
    def reveal(self,envelopes,locked):
        # Stash all predictions (including fixed transfer controls) first. Seek only this block.
        rows=[r.public for r in envelopes]
        n=sum(map(len,rows))
        assert all(len(z)==n and set(z)<={0,1} for z in locked.values())
        self.commitments.append(sha(pack((rows,locked))))
        block=[]
        for r in envelopes:
            assert r not in self.touched
            with (self.root/(r.tag+'_ledger.json')).open('rb',buffering=0) as f:
                f.seek(r.offset)
                data=json.loads(f.read(r.size))
            assert len(data)==len(r.public)
            assert all((i+16*j)==a and b in (0,1) for (i,j,b),(a,d) in zip(data,r.public,strict=True))
            block.append(tuple(v[2] for v in data))
            self.touched.add(r)
        return block
    def close(self,streams):
        assert self.touched==set(streams['dev']+streams['new'])
        for tag in IDS:checked(self.root/(tag+'_ledger.json'),IDS[tag])
