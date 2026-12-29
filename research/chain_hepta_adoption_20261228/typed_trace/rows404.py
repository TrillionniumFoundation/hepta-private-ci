"""Development-only 256-row store. Lossless across full, delta and repeat records."""
from itertools import groupby
from struct import Struct,pack,unpack_from

W=256
ROW=26
HEAD=285
END=32
L=HEAD+W*ROW+END
HEADER=Struct(">4sIH")   # version, number of frames, HRQ1 bytes
MODES=("raw","dictionary","repeat","patch","patch_dictionary")
def need(ok,why):
    if not ok:raise ValueError(why)

def split(frame):
    need(len(frame)==L and frame[:5]==b'HTE5\1' and int.from_bytes(frame[277:285],"big")==W,"HTE5 width")
    return frame[:HEAD]+frame[-END:],tuple(frame[i:i+ROW] for i in range(HEAD,L-END,ROW))

def dictionary(rows):
    words=dict.fromkeys(rows)
    table={w:i for i,w in enumerate(words)}
    k=(len(table)-1).bit_length()
    codes=0
    for row in rows:codes=(codes<<k)+table[row]
    return bytes([len(table)-1])+b"".join(words)+codes.to_bytes((k*len(rows)+7)//8,"big")

def unpack_rows(data,n,coded):
    if not coded:
        need(len(data)==ROW*n,"literal size")
        return tuple(data[i:i+ROW] for i in range(0,len(data),ROW))
    size=data[0]+1
    k=(size-1).bit_length()
    need(len(data)==1+size*ROW+(k*n+7)//8,"dictionary size")
    table=unpack_rows(data[1:1+ROW*size],size,False)
    codes=int.from_bytes(data[1+ROW*size:],"big")
    return tuple(table[(codes>>((n-1-i)*k))&((1<<k)-1)] for i in range(n))

def map_bytes(indices):
    runs=[]
    for _,group in groupby(enumerate(indices),key=lambda p:p[1]-p[0]):
        ids=[v for _,v in group]
        runs.extend([ids[0],len(ids)-1])
    if len(runs)<32:return bytes([len(runs)//2]+runs)
    return bytes([0])+sum(1<<i for i in indices).to_bytes(32,"little")

def unmap(data):
    n=data[0]
    if n:
        ids=[i for off in range(1,1+2*n,2) for i in range(data[off],data[off]+data[off+1]+1)]
        return ids,data[1+2*n:]
    bits=int.from_bytes(data[1:33],"little")
    return [i for i in range(W) if bits&(1<<i)],data[33:]

def options(frame,previous,coded):
    outer,rows=split(frame)
    emit=lambda t,b:bytes([t])+outer+b
    choices=[emit(0,b"".join(rows))]
    if coded:choices.append(emit(1,dictionary(rows)))
    if previous is not None:
        old=split(previous)[1]
        ids=[i for i in range(W) if rows[i]!=old[i]]
        if not ids:choices.append(emit(2,b""))
        else:
            changed=[rows[i] for i in ids]
            positions=map_bytes(ids)
            choices.append(emit(3,positions+b"".join(changed)))
            if coded:choices.append(emit(4,positions+dictionary(changed)))
    return choices

def select(frames,depth,coded=True):
    """Minimize bytes. Break ties by total reference depth then lexical mode order."""
    need(frames and 0<=depth<=255,"frame count and depth")
    costs={0:(0,0,())}
    parents=[]
    for i,frame in enumerate(frames):
        items=options(frame,frames[i-1] if i else None,coded)
        nxt={}
        parent={}
        for prior,(total,cum,path) in costs.items():
            for data in items:
                dep=0 if data[0]<2 else prior+1
                if dep>depth:continue
                key=(total+len(data),cum+dep,path+(data[0],))
                if dep not in nxt or key<nxt[dep]:
                    nxt[dep]=key
                    parent[dep]=(prior,data)
        costs=nxt
        parents.append(parent)
    depth=min(costs,key=costs.get)
    selected=[]
    for parent in reversed(parents):
        depth,item=parent[depth]
        selected.append(item)
    return selected[::-1]

def serialize(hrq,parts,plain=False):
    records=bytearray()
    table=bytearray()
    for item in parts:
        table.extend(pack(">I",len(records)))
        records.extend(item)
    return HEADER.pack(b"HRF1" if plain else b"HRS1",len(parts),len(hrq))+hrq+table+records

def encode(hrq,frames,depth,coded=True):
    return serialize(hrq,select(frames,depth,coded))


def read_file(stream,i):
    """Seek only the records on i's predecessor path. Logical bytes exclude filesystem metadata."""
    counted=0
    def take(pos,n):
        nonlocal counted
        stream.seek(pos)
        data=stream.read(n)
        counted+=len(data)
        need(len(data)==n,"complete read")
        return data
    magic,n,h=HEADER.unpack(take(0,HEADER.size))
    need(magic in (b"HRF1",b"HRS1") and 0<=i<n,"archive index")
    hrq=take(HEADER.size,h)
    end=HEADER.size+h
    start=end+n*4
    def offset(k):
        if k==n:return stream.seek(0,2)
        return start+unpack_from(">I",take(end+4*k,4))[0]
    right=offset(i+1)
    records=[]
    for j in range(i,-1,-1):
        left=offset(j)
        rec=take(left,right-left)
        if magic==b"HRF1":return hrq,rec,0,len(rec),counted
        records.append(rec)
        if rec[0]<2:break
        right=left
    rows=None
    for rec in reversed(records):
        tag=rec[0]
        outer=rec[1:1+HEAD+END]
        data=rec[1+HEAD+END:]
        if tag in (0,1):rows=list(unpack_rows(data,W,tag==1))
        elif tag in (3,4):
            ids,body=unmap(data)
            for at,item in zip(ids,unpack_rows(body,len(ids),tag==4)):rows[at]=item
        else:need(tag==2 and not data,"repeat")
    return hrq,outer[:HEAD]+b"".join(rows)+outer[HEAD:],len(records)-1,sum(map(len,records)),counted

def read(blob,i):
    from io import BytesIO
    return read_file(BytesIO(blob),i)[:4]
