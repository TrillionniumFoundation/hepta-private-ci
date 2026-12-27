"""Four-rank recursive doubling. The channel forwards complete messages without reducing them."""
from hashlib import sha256
from pathlib import Path
from struct import Struct
from time import perf_counter_ns as clock
import json
import sys

from collect_kernel import COUNT,Kernel,controls,need,plus
from collect_stats import ORDER,VIEWS,body,digest,predict,recover,solve,stats

HEADER = Struct("<4sBBBB32s")
PAYLOAD = Struct("<"+str(COUNT*len(ORDER))+"i")
BYTES = HEADER.size+PAYLOAD.size+32


def indices(rank):
    return list(range(rank*16,rank*16+16))+list(range(64+rank*16,80+rank*16))


def assignment(part):
    rank,scope,rows = part["rank"],part["scope"],part["rows"]
    need(type(rank) is int and rank in range(4) and type(scope["version"]) is int and
         scope["version"]==1 and len(scope["ranks"])==4,"binding")
    need([row[0] for row in rows]==indices(rank) and digest(rows)==scope["ranks"][rank],"rank input")
    return rank,digest(scope),[stats(rows,m,k) for m,k in ORDER]


def members(rank,stage):
    need(type(rank) is int and type(stage) is int and 0<=rank<4 and 0<=stage<=2,"stage")
    return (1<<rank,3<<(rank&2),15)[stage]


def validate(rank,stage,rows):
    count = members(rank,stage).bit_count()
    need(len(rows)==len(ORDER),"batch")
    state = [recover(v,32*count)[0] for v in rows]
    need(state[:3]==state[3:] and state[0]<=16*count and state[0]<=state[1] and state[2]<=state[1],
         "membership count")
    return state


def encode(rank,stage,scope,rows):
    validate(rank,stage,rows)
    head = HEADER.pack(b"HCS1",rank,stage,members(rank,stage),len(ORDER),bytes.fromhex(scope))
    frame = head+PAYLOAD.pack(*(v for row in rows for v in row))
    return frame+sha256(frame).digest()


def decode(packet,rank,stage,scope):
    need(isinstance(packet,bytes) and len(packet)==BYTES and
         sha256(packet[:-32]).digest()==packet[-32:],"frame")
    h = HEADER.unpack_from(packet)
    need(h==(b"HCS1",rank,stage,members(rank,stage),len(ORDER),bytes.fromhex(scope)),"route")
    values = PAYLOAD.unpack_from(packet,HEADER.size)
    rows = [list(values[i:i+COUNT]) for i in range(0,len(values),COUNT)]
    validate(rank,stage,rows)
    return rows


def exchange(kernel,rank,stage,scope,local,remote):
    need(stage in (0,1),"finished")
    peer = rank^(1<<stage)
    owner,other = members(rank,stage),members(peer,stage)
    need(not owner&other and owner|other==members(rank,stage+1),"distinct ranks")
    a = decode(local,rank,stage,scope)
    b = decode(remote,peer,stage,scope)
    before = clock()
    merged = [kernel.add(x,y) for x,y in zip(a,b,strict=True)]
    native = clock()-before
    before = clock()
    ref = [plus(x,y) for x,y in zip(a,b,strict=True)]
    python = clock()-before
    need(merged==ref,"native equivalence")
    return encode(rank,stage+1,scope,merged),[native,python]


def evaluate(rank,stage,scope,packet,tests):
    rows = decode(packet,rank,stage,scope)
    estimators = []
    for v,(mode,epoch) in zip(rows,ORDER,strict=True):
        start = clock()
        n,den,coeff = solve(v)
        done = clock()
        plan = predict(den,coeff,tests[VIEWS.index(mode)])
        stop = clock()
        estimators.append(dict(view=mode,epoch=epoch,n=n,solution=digest([den,coeff]),
                               actions=plan,timing=[done-start,stop-done]))
    return dict(stage=stage,rank=rank,scope=scope,statistics=digest(rows),
                packet=sha256(packet).hexdigest(),estimators=estimators)


def save(path,raw):
    if path.exists():
        need(path.read_bytes()==raw,"conflicting delivery")
        return False
    with path.open("xb") as f:
        f.write(raw)
    return True


def run(folder,rank,stage):
    # Retain the local prior frame. Only the other rank's packet is delivered to each transition.
    need(0<=stage<=2 and 0<=rank<=3,"round")
    root = Path(folder)
    start = clock()
    init = json.loads((root/"local.json").read_bytes())
    own,scope,values = assignment(init)
    need(own==rank,"rank")
    tests = json.loads((root/"queries.json").read_bytes())
    need(len(tests)==2 and all(len(x)==512 for x in tests) and
         digest(tests)==init["scope"]["query"],"queries")
    engine = Kernel(root)
    checks = controls(engine)
    replay = encode(rank,0,scope,values)
    timing = []
    inbound = []
    for j in range(stage):
        local = (root/f"out{j}.bin").read_bytes()
        need(replay==local,"state changed")
        peer = (root/f"in{j}.bin").read_bytes()
        inbound.append(sha256(peer).hexdigest())
        replay,t = exchange(engine,rank,j,scope,local,peer)
        duplicate,_ = exchange(engine,rank,j,scope,local,peer)
        need(replay==duplicate,"same exchange")
        timing.append(t)
    path = root/f"out{stage}.bin"
    created = save(path,replay)
    need(not save(path,replay),"replay")
    report = evaluate(rank,stage,scope,replay,tests)
    report.update(first=created,inbound=inbound,native=checks,timing=timing,elapsed=clock()-start)
    return report


if __name__=="__main__":
    result = run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
    print(body(result).decode())
