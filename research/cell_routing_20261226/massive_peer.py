"""Public benchmark peer, local to the experiment. No private logs, no network, no settlement."""
import base64
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns as clock
import zlib

from collect_kernel import COUNT,Kernel,controls,need

D = 64
LABELS = 60
GRAM = D*(D+1)//2
SIZE = GRAM+D*LABELS
OFFSET = 1<<26
PACK = Struct("<5920i")
EVENT = Struct("<HB63bB")
META = Struct("<4sBBH32s")
LENGTH = META.size+PACK.size+32
TRI = [(i,j) for i in range(D) for j in range(i+1)]


def body(v):
    return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def stamp(v):
    return sha256(body(v)).hexdigest()


def public_rows(rows):
    need(len(rows)<=178 and all(type(i) is int and 0<=i<712 and type(mask) is int and
         1<=mask<=7 and type(a) is int and 0<=a<60 and len(x)==63 and
         all(type(v) is int and -124<=v<=124 for v in x) for i,mask,x,a in rows),"local data")
    ids = [r[0] for r in rows]
    need(ids==sorted(set(ids)),"local order")
    return b"".join(EVENT.pack(i,f,*x,a) for i,f,x,a in rows)


def stats(rows):
    out = [0]*SIZE
    for _,_,payload,a in rows:
        x = payload+[31]
        for n,(i,j) in enumerate(TRI):
            out[n]+=x[i]*x[j]
        for i,v in enumerate(x):
            out[GRAM+64*a+i]+=v
    return out


def check(state,count):
    need(len(state)==SIZE and 0<=count<=712 and
         all(type(v) is int and abs(v)<=count*124*124 for v in state),"range")
    need(state[GRAM-1]==count*961,"mass")
    tally = state[GRAM+63::64]
    need(sum(tally)==31*count and all(n>=0 and n%31==0 for n in tally),"support")
    for j in range(64):
        s = state[GRAM-64+j]
        need(s==31*sum(state[GRAM+j::64]),"first moment")
    return [t//31 for t in tally]


def encode(rank,base,scope,rows):
    need(rank in range(4) and base in ("m","e") and len(scope)==64,"binding")
    raw = public_rows(rows)
    values = stats(rows)
    counts = check(values,len(rows))
    # For a singleton the public sufficient statistic is the entire feature vector.
    exposed = 0
    for i,mask,x,a in rows:
        if counts[a]==1:
            p = GRAM+64*a
            need(values[p:p+64]==x+[31],"singleton")
            exposed+=1
    prefix = META.pack(b"HC94",rank,ord(base),len(rows),bytes.fromhex(scope))
    wire = prefix+PACK.pack(*values)
    frame = wire+sha256(wire).digest()
    info = [len(rows),sum(t>0 for t in counts),exposed,len(raw),len(zlib.compress(raw,9)),
            len(frame),len(zlib.compress(frame,9))]
    return frame,info


def decode(frame,rank,base,scope):
    need(type(frame) is bytes and len(frame)==LENGTH and
         sha256(frame[:-32]).digest()==frame[-32:],"wire")
    magic,r,b,n,h = META.unpack_from(frame)
    need(magic==b"HC94" and r==rank and b==ord(base) and h.hex()==scope and n<=178,"id")
    state = list(PACK.unpack_from(frame,META.size))
    check(state,n)
    return n,state


def combine(kernel,a,b,sign):
    need(sign in (-1,1) and len(a)==len(b)==SIZE,"update")
    merged = []
    for pos in range(0,SIZE,COUNT):
        x = a[pos:pos+COUNT]
        y = [sign*v for v in b[pos:pos+COUNT]]
        pad = [0]*(COUNT-len(x))
        result = kernel.add(x+pad,y+pad)
        need(result[len(x):]==pad,"padding")
        merged.extend(result[:len(x)])
    need(all(x+sign*y==r for x,y,r in zip(a,b,merged,strict=True)),"HIA arithmetic")
    return merged


def assignment(part,base):
    rank,scope,rows = part["rank"],part["scope"],part["rows"]
    need(base in ("m","e") and type(rank) is int and 0<=rank<4 and scope["key"]==base and
         scope["members"][rank]==stamp(rows) and len(scope["members"])==4,"source")
    return rank,stamp(scope),rows


def local(part,base):
    rank,scope,rows = assignment(part,base)
    packet,info = encode(rank,base,scope,rows)
    return dict(rank=rank,key=base,scope=scope,frame=sha256(packet).hexdigest(),
                sizes=info,packet=base64.b64encode(zlib.compress(packet,9)).decode())


def examine(part,base,frames,kernel):
    rank,scope,rows = assignment(part,base)
    local_packet,_ = encode(rank,base,scope,rows)
    need(len(frames)==4 and local_packet==frames[rank],"own frame")
    states = [decode(v,i,base,scope) for i,v in enumerate(frames)]
    n,here = states[rank]
    results = {}
    calls = 0
    def join(x,y,sign=1):
        nonlocal calls
        calls+=(SIZE+COUNT-1)//COUNT
        return combine(kernel,x,y,sign)
    tick = clock()
    for mask in range(1,16):
        if not mask&(1<<rank):
            continue
        count = n
        total = here
        for i,(m,v) in enumerate(states):
            if i!=rank and mask&(1<<i):
                total = join(total,v)
                count+=m
        check(total,count)
        results[mask] = [count,sha256(PACK.pack(*total)).hexdigest()]
    joined = clock()
    # Any source can leave. The statistic changes only at last-witness removal.
    withdrawals = []
    for available in range(8):
        retain = [r for r in rows if r[1]&available]
        lost = [r for r in rows if not r[1]&available]
        gone = stats(lost)
        active = join(here,gone,-1)
        check(active,len(retain))
        need(active==stats(retain) and join(active,gone)==here,"remove and restore")
        withdrawals.append([available,len(retain),sha256(PACK.pack(*active)).hexdigest()])
    end = clock()
    return dict(key=base,rank=rank,scope=scope,merged=results,withdrawals=withdrawals,
                calls=calls,time_ns=[joined-tick,end-joined],
                frames=[sha256(v).hexdigest() for v in frames])


def read_scope(path):
    return json.loads(Path(path).read_bytes())


def main(root,mode,lib):
    data = read_scope(root/"local.json")
    need(data and set(data)<={"m","e"},"model set")
    if mode=="offer":
        obj = {k:local(v,k) for k,v in data.items()}
    else:
        need(mode=="check","stage")
        delivery = read_scope(root/"deliver.json")
        kernel = Kernel(lib)
        need(controls(kernel)==[16,10,1],"native controls")
        obj = {k:examine(v,k,[zlib.decompress(base64.b64decode(x,validate=True)) for x in delivery[k]],
                         kernel) for k,v in data.items()}
    packet = body(obj)+b"\n"
    path = root/(mode+".json")
    if path.exists():
        need(path.read_bytes()==packet,"existing receipt")
    else:
        with path.open("xb") as f:
            f.write(packet)
    print(path.name,len(packet),sha256(packet).hexdigest())


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
