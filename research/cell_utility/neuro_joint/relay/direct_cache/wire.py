"""A cache hint becomes usable only after a completed prior wave of this ordered session."""
from dataclasses import dataclass

from ..direct_bitpack.codec import TYPE,reference
from ..direct_schur.project import DIRECTION
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER
from .codec import SIZE,pack,split,unpack


UP,DOWN = 0,1
ABS_UP,ABS_DOWN,DELTA_UP,DELTA_DOWN,ASK,PLAIN,SHORT = range(112,119)
RAW = (TYPE,DIRECTION)
ABS = (ABS_UP,ABS_DOWN)
DELTA = (DELTA_UP,DELTA_DOWN)
LIMITS = dict(one=1,eight=8,wide=24)
POLICIES = ("raw","absolute",*LIMITS,"adaptive")
LOSSES = ("normal","loss")


@dataclass(frozen=True)
class Prior:
    seq: int
    raw: bytes


@dataclass
class Record:
    attempts: int = 0
    failures: int = 0


@dataclass(frozen=True)
class Candidate:
    direction: int
    slot: int
    seq: int
    n: int
    prefix: bytes
    current: bytes

    def wrap(self,kind,raw):
        return frame(kind,self.slot,self.n,raw,bits=4,seq=self.seq)

    def compressed(self,kind,lex):
        data = (bytes([len(self.prefix)-4]) if self.direction==UP else b"")+self.prefix+lex
        return self.wrap(kind,data)

    def original(self):
        return self.wrap(RAW[self.direction],self.prefix+self.current)


def source(blob,direction,slot,seq):
    check(direction in (UP,DOWN) and 1<=slot<=7 and 1<=seq<=4 and len(blob)>=HEADER.size+SIZE,"source")
    n = HEADER.unpack_from(blob)[5]
    raw = body(blob,RAW[direction],slot,n,bits=4,seq=seq)
    prefix,current = raw[:-SIZE],raw[-SIZE:]
    check((direction==UP and 7<=len(prefix)<=179) or (direction==DOWN and n==1 and not prefix),"shape")
    return Candidate(direction,slot,seq,n,prefix,current)


def live(base,seq):
    return base is not None and seq>=2 and base.seq==seq-1


def choose(item,policy,base,record):
    check(policy in POLICIES,"policy")
    direction = item.direction
    full = item.original()
    if policy=="raw":
        return full,None
    absolute = pack(item.current)
    coded = item.compressed(ABS[direction],absolute)
    best = min(full,coded,key=len)
    if policy=="absolute" or not live(base,item.seq):
        return best,None
    difference = bytes([base.seq])+pack(item.current,base.raw)
    proposal = item.compressed(DELTA[direction],difference)
    gain = len(best)-len(proposal)
    recovery = HEADER.size*2+1+min(SIZE,len(absolute))
    use = (gain*(record.attempts+1)>record.failures*recovery if policy=="adaptive"
           else gain>=LIMITS[policy])
    return (proposal,absolute) if use else (best,None)


def receive(blob,direction,slot,seq,base):
    check(direction in (UP,DOWN) and 1<=slot<=7 and 1<=seq<=4 and len(blob)>HEADER.size,"incoming")
    _,_,_,kind,_,n,_ = HEADER.unpack_from(blob)
    check(kind in (RAW[direction],ABS[direction],DELTA[direction]) and 1<=n<=512,"opcode")
    raw = body(blob,kind,slot,n,bits=4,seq=seq)
    if direction==UP:
        if kind==TYPE:
            prefix,raw = raw[:-SIZE],raw[-SIZE:]
        else:
            count = 4+raw[0]
            prefix,raw = raw[1:1+count],raw[1+count:]
        check(len(prefix)>=7 and COUNT.unpack_from(prefix)[0]>=24,"quote")
        reference(n,raw=prefix[4:])
    else:
        check(n==1,"down")
        prefix = b""
    if kind==RAW[direction]:
        split(raw)
        decoded = raw
    elif kind==ABS[direction]:
        decoded = unpack(raw)
    else:
        check(len(raw)>1 and seq>1 and raw[0]==seq-1,"predecessor")
        decoded = unpack(raw[1:],base.raw) if live(base,seq) else unpack(raw[1:],missing=True)
    return n,prefix,decoded


def request(slot,seq):
    check(seq>=2,"no previous version")
    return frame(ASK,slot,1,bytes([seq-1]),seq=seq)


def respond(item,absolute,message):
    raw = body(message,ASK,item.slot,1,seq=item.seq)
    check(raw==bytes([item.seq-1]) and item.seq>=2,"replacement request")
    kind,payload = (SHORT,absolute) if len(absolute)<SIZE else (PLAIN,item.current)
    return frame(kind,item.slot,1,payload,seq=item.seq)


def repair(slot,seq,packet):
    check(seq>=2 and len(packet)>HEADER.size,"incomplete replacement")
    kind = HEADER.unpack_from(packet)[3]
    check(kind in (PLAIN,SHORT),"replacement")
    raw = body(packet,kind,slot,1,seq=seq)
    if kind==PLAIN:
        split(raw)
        return raw
    return unpack(raw)


def exchange(item,policy,tx,rx,history):
    d,i,t = item.direction,item.slot,item.seq
    message,backup = choose(item,policy,tx,history)
    n,prefix,current = receive(message,d,i,t,rx)
    attempt = backup is not None
    request_size = response_size = 0
    if current is None:
        check(attempt,"repair without delta")
        wanted = request(i,t)
        replacement = respond(item,backup,wanted)
        current = repair(i,t,replacement)
        request_size,response_size = len(wanted),len(replacement)
        history.failures += 1
    history.attempts += int(attempt)
    check(history.attempts>=history.failures,"availability history")
    normalized = frame(RAW[d],i,n,prefix+current,bits=4,seq=t)
    return normalized,[len(message),int(attempt),request_size,response_size]
