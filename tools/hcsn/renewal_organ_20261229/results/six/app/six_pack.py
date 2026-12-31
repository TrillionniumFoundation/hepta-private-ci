"""Build two blinded private assets from predictions only. No I/O at import."""
import hashlib,json,operator,random,struct,sys
from pathlib import Path
SIZES=(4,4,4,25,10,4)
MAX=4096
PHASES=('ingest','resolve','interrupt','undo','read')
PROBES=[
    ((3,0,1,19,4,1),(3,0,1,19,4,1)),     # sentinel positive
    ((0,2,1,18,3,0),(2,0,1,18,3,0)),     # swap two fields
    ((1,0,3,17,9,3),(1,0,-1,17,9,3)),    # partial abstention
    ((0,1,2,5,6,3),(0,1,2,25,6,3)),      # invalid digit in letter slot
    ((2,1,0,3,8,3),(0,1,0,3,8,3)),       # reassigned whole row
    ((0,1,0,3,8,3),(2,1,0,3,8,3)),
]
def sha(a):return hashlib.sha256(a).hexdigest()
def packed(y):
    a,b,c,d,e,f=y
    return bytes((4*a+b,25*c+d,e,f))
def expand(x):
    a,b,c,d=x
    if not (a<16 and b<100 and c<10 and d<4):raise ValueError('action outside range')
    return [a//4,a%4,b//25,b%25,c,d]
def valid(y):return len(y)==6 and all(0<=i<k for i,k in zip(y,SIZES))
def bind(i,y):
    if not valid(y):return 0
    v=i+1
    for k,j in zip(SIZES,y):v=k*v+j
    return v
def prepare(predictions,folder,seed=321597):
    folder=Path(folder)
    rows=[]
    for row in predictions:
        row=tuple(row)
        if any(isinstance(j,bool) for j in row):raise ValueError('boolean')
        y=tuple(operator.index(j) for j in row)
        if len(y)!=6 or any(not -1<=i<k for i,k in zip(y,SIZES)):raise ValueError('expected six grammar ids or -1')
        if -1 in y:y=(-1,)*6
        rows.append((y,y))
        if len(rows)+len(PROBES)>MAX:raise ValueError('batch')
    n=len(rows)
    if not n:raise ValueError('empty')
    rows+=PROBES
    order=list(range(len(rows)));random.Random(operator.index(seed)).shuffle(order)
    packet=bytearray(struct.pack('>8si',b'SIXPK01\n',len(rows)))
    ledger=bytearray(struct.pack('>8si',b'SIXOR01\n',len(rows)))
    for i,pos in enumerate(order):
        wanted,actual=rows[pos]
        packet.extend(struct.pack('>6b',*actual))
        ledger.extend(struct.pack('>i',bind(i,wanted)))
    canonical=b''.join(struct.pack('>6b',*y) for y,_ in rows[:n])
    local=dict(n=n,order=order,packet=sha(packet),order_hash=sha(ledger),source=sha(canonical))
    folder.mkdir(mode=0o700)
    for name,data in [('packet.bin',packet),('order.bin',ledger),('private.json',json.dumps(local).encode())]:
        path=folder/name
        with path.open('xb') as h:h.write(data)
        path.chmod(0o600)
    return dict(n=n,probes=len(PROBES),packet=sha(packet),order=sha(ledger),
                bytes=[len(packet),len(ledger)],private=sha((folder/'private.json').read_bytes()))

def synthetic(n):
    if not 1<=n<=MAX-len(PROBES):raise ValueError('size')
    samples=[]
    for i in range(n):
        v=(25763*i+10141)%64000
        row=[]
        for k in reversed(SIZES):row.append(v%k);v//=k
        row.reverse()
        if i%19==12:row[i%6]=-1
        samples.append(row)
    return samples
if __name__=='__main__':
    print(json.dumps(prepare(synthetic(int(sys.argv[2])),sys.argv[1])))
