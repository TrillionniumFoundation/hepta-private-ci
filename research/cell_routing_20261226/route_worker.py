"""Private local replay store on each participant. No endpoint discovery or model authority."""
import base64
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import struct
import tempfile

from integer_verify import Block,D,HALF,WORDS
from neuron_workspace import require

VERSION = b"hepta-cell-ordered-26-v1"
MAGIC = b"QCT1"
FIELDS = struct.Struct("<4s32s3s32s32s")
LENGTH = FIELDS.size+WORDS.size+32
PEERS = "0123"
ZERO = "00"*32


def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()


def participants(ids):
    require(len(ids)==len(set(ids))==4 and all(len(bytes.fromhex(v))==32 for v in ids),"sources")
    return sha256(VERSION+canonical(ids)).hexdigest()


def routes(n,exclude=""):
    require(0<=n<=3,"depth")
    return ["".join(p) for p in permutations([v for v in PEERS if v!=exclude],n)]


def make(ids,path,previous,q):
    require(path in routes(len(path)) and len(path)>0,"route")
    require(all(type(v) is int and abs(v)+HALF<=16*HALF for v in q) and len(q)==D,"candidate")
    require(len(bytes.fromhex(previous))==32 and (len(path)!=1 or previous==ZERO),"parent format")
    h = FIELDS.pack(MAGIC,bytes.fromhex(participants(ids)),path.encode().ljust(3,b"-"),
                    bytes.fromhex(previous),bytes.fromhex(ids[int(path[-1])]))
    a = h+WORDS.pack(*q)
    return a+sha256(a).digest()


def unpack(ids,path,previous,data):
    require(len(data)==LENGTH,"packet length")
    q = list(WORDS.unpack(data[FIELDS.size:-32]))
    require(data==make(ids,path,previous,q),"route, identity or predecessor")
    return q


def shard(b):
    decoded = json.loads(b)
    require(canonical(decoded)==b and 1<=len(decoded)<=78,"shard")
    episodes = []
    for episode in decoded:
        require(1<=len(episode)<=11,"length")
        rows = []
        for words,y in episode:
            require(type(y) is int and y in (0,1) and len(words)<=256,"position")
            x = [0]*256+[1]
            prev = -1
            for j,v in words:
                require(type(j) is type(v) is int and prev<j<256 and 0<abs(v)<=8,"feature")
                prev = j
                x[j] = v
            rows.append((x,y))
        episodes.append(rows)
    return episodes


def fit(episodes,starts):
    factors = [Block(*zip(*rows,strict=True)) for rows in episodes]
    candidates = {}
    for path,q0 in starts.items():
        q = list(q0)
        for f in factors:
            f.apply(q)
        candidates[path] = q
    return candidates


def decisions(episodes,heads):
    groups = [j for j,e in enumerate(episodes) for _ in e]
    examples = [sample for episode in episodes for sample in episode]
    y = [v for _,v in examples]
    def predict(q):
        return [sum(t*v for t,v in zip(x,q,strict=True)) for x,_ in examples]
    scores = {p:predict(q) for p,q in heads.items()}
    def report(z):
        wrong = [i for i,b in enumerate(z) if b!=y[i]]
        fp = sum(not y[i] for i in wrong)
        return [fp,len(wrong)-fp,len(episodes)-len({groups[i] for i in wrong})]
    bits = {p:[v>=0 for v in a] for p,a in scores.items()}
    per = {p:report(a) for p,a in bits.items()}
    routes_by_size = [[p for p in sorted(scores) if len(p)==i] for i in (1,2,3)]
    require(list(map(len,routes_by_size))==[3,6,6],"coverage")
    extras = {"empty":[True]*len(y)}
    discard = {}
    for i,paths in enumerate(routes_by_size,1):
        vectors = list(zip(*(scores[p] for p in paths),strict=True))
        extras[f"mean{i}"] = [sum(row)>=0 for row in vectors]
        extras[f"majority{i}"] = [2*sum(v>=0 for v in row)>=len(paths) for row in vectors]
        discard[str(i)] = sum(min(row)<0<=max(row) for row in vectors)
    extras["last"] = [sum(scores[p[-1]][j] for p in routes_by_size[-1])>=0 for j in range(len(y))]
    require(extras["last"]==extras["mean1"],"last-only control")
    a,b = extras["mean3"],extras["mean1"]
    gap = [sum(v==t and w!=t for v,w,t in zip(a,b,y,strict=True)),
           sum(v!=t and w==t for v,w,t in zip(a,b,y,strict=True))]
    return dict(per=per,pooled={k:report(z) for k,z in extras.items()},ambiguous=discard,paired=gap,
                positions=len(y),positive=sum(y),dialogs=len(episodes))


def sync_packet(folder,key,blob):
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as temp:
        tmp = Path(temp.name)
        temp.write(blob)
        temp.flush()
        os.fsync(temp.fileno())
    try:
        try:
            os.link(tmp,folder/key)
        except FileExistsError:
            require((folder/key).read_bytes()==blob,"commit mismatch")
        fd = os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink()

def request(rank,ids,phase,packets,log):
    identity = str(rank)
    if phase==1:
        names = []
    elif phase in (2,3):
        names = routes(phase-1,identity)
    else:
        require(phase==4,"phase")
        names = [s for n in (1,2,3) for s in routes(n,identity)]
    parents = {s[:-1]:log[s[:-1]] if len(s)>1 else ZERO for s in names}
    return dict(rank=rank,ids=ids,run=participants(ids),phase=phase,roots=parents,
                packets={s:base64.b64encode(packets[s]).decode() for s in names})


def worker(storage,source,rank,ids,message):
    require(type(rank) is int and rank in range(4) and rank==message["rank"],"rank")
    require(sha256(source).hexdigest()==ids[rank] and message["ids"]==ids,"local source")
    require(participants(ids)==message["run"],"wrong version")
    phase = message["phase"]
    require(type(phase) is int and 1<=phase<=4,"phase")
    inputs = {p:base64.b64decode(s,validate=True) for p,s in message["packets"].items()}
    require(message==request(rank,ids,phase,inputs,message["roots"]),"shape")
    starts = {}
    for p,b in inputs.items():
        parent = message["roots"][p[:-1]]
        require(type(parent) is str and (len(p)!=1 or parent==ZERO) and len(bytes.fromhex(parent))==32,
                "predecessor")
        starts[p] = unpack(ids,p,parent,b)
    fingerprint = sha256(canonical(message)).hexdigest()
    key = f"layer-{phase}.json"
    target = storage/key
    if target.exists():
        obj = json.loads(target.read_bytes())
        require(obj["fingerprint"]==fingerprint and obj["checksum"]==sha256(canonical(obj["out"])).hexdigest(),
                "prior mismatch")
        return obj["out"],True
    episodes = shard(source)
    if phase==4:
        out = decisions(episodes,starts)
    else:
        if phase==1:
            starts[""] = [0]*D
        states = fit(episodes,starts)
        out = {}
        for p,q in states.items():
            path = p+str(rank)
            previous = sha256(inputs[p]).hexdigest() if p else ZERO
            packet = make(ids,path,previous,q)
            out[path] = base64.b64encode(packet).decode()
    sealed = dict(fingerprint=fingerprint,checksum=sha256(canonical(out)).hexdigest(),out=out)
    sync_packet(storage,key,canonical(sealed))
    return out,False
