"""Session-local reservation. Declared bases are retained until direction delivery."""
from struct import Struct

from ..direct_bitpack.codec import CAP,TYPE
from ..direct_bitstar.protocol import (BITS,COST,OPS as RAW_OPS,TIMES as BASE_TIMES,
                                       Channel as Base,Position,announced,plan)
from ..direct_cache.codec import SIZE,pack,unpack
from ..direct_cache.wire import ABS,DELTA,DOWN,RAW,UP,Prior,live,source
from ..direct_pin.wire import HELD
from ..direct_shards.wire import body,frame
from ..model import check
from ..transport.frames import HEADER,receive


ARMS = (("raw","hia"),("absolute","hia"),("held","hia"),("drop","hia"),("absolute","c"))
TIMES = (*BASE_TIMES,"lexical_cpu")
CLOCK = Struct("<"+"Q"*(len(COST)+len(TIMES)))
OPS = ((TYPE,ABS[UP],HELD),(RAW[DOWN],ABS[DOWN],DELTA[DOWN]),*RAW_OPS[2:])


def retaining(mode):
    return mode in ("held","drop")


def current(prior,mode,seq,slot):
    if mode=="drop" and seq in (2,4) and slot in (1,2):
        return None
    return prior if retaining(mode) and live(prior,seq) else None


def upload(packet,slot,seq,mode,kernel,prior):
    if mode=="raw":
        return TYPE,packet[HEADER.size:]
    item = source(packet,UP,slot,seq)
    op = HELD if retaining(mode) and live(prior,seq) else ABS[UP]
    raw = bytes([len(item.prefix)-4])+item.prefix+kernel.encode(item.current)
    return op,raw


def restore_upload(packet,slot,seq,mode,kernel):
    if mode=="raw":
        check(HEADER.unpack_from(packet)[3]==TYPE,"raw")
        return packet,False
    op,n = HEADER.unpack_from(packet)[3:6:2]
    held = op==HELD
    check(op==ABS[UP] or held and retaining(mode) and seq>1,"declaration")
    data = body(packet,op,slot,n,bits=4,seq=seq)
    check(len(data)>1 and 3<=data[0]<=CAP,"count prefix")
    end = data[0]+5
    restored = data[1:end]+kernel.decode(data[end:])
    return frame(TYPE,slot,n,restored,bits=4,seq=seq),held


def offer(vector,seq,mode,kernel,prior,declarations):
    check(len(declarations)==7,"participants")
    if mode=="raw":
        return [(RAW[DOWN],vector)]*7
    absolute = kernel.encode(vector)
    delta = None
    if retaining(mode) and live(prior,seq) and any(declarations):
        candidate = bytes([seq-1])+pack(vector,prior.raw)
        if len(candidate)<len(absolute):
            delta = candidate
    return [(DELTA[DOWN],delta) if ok and delta else (ABS[DOWN],absolute) for ok in declarations]


def restore_offer(packet,slot,seq,mode,kernel,prior,declared):
    op = HEADER.unpack_from(packet)[3]
    data = body(packet,op,slot,1,bits=4,seq=seq)
    if mode=="raw":
        check(op==RAW[DOWN] and len(data)==SIZE,"raw direction")
        return data
    if op==DELTA[DOWN]:
        check(retaining(mode) and declared and live(prior,seq) and len(data)>1 and data[0]==seq-1,
              "undeclared or expired direction")
        return unpack(data[1:],prior.raw)
    check(op==ABS[DOWN],"absolute direction")
    return kernel.decode(data)


class Channel(Base):
    def mark(self,kind,n,raw):
        step = len(self.lengths)
        if step>=2 or kind in RAW_OPS[step]:
            return super().mark(kind,n,raw)
        check(kind in OPS[step],"message order")
        if not step:
            check(1<=n<=512 and 45<=len(raw)<=CAP+147,"summary")
        else:
            check(n==1 and 37<=len(raw)<=142,"direction")
        blob = frame(kind,self.node,n,raw,bits=BITS[step],seq=self.seq)
        self.log.update(blob)
        self.lengths.append(len(blob))
        return blob

    def take(self):
        step = len(self.lengths)
        check(step<len(OPS) and self.root==(step%2==0),"receive direction")
        _,_,op,n,raw = receive(self.sock,self.node,version=self.version,seq=self.seq,kinds=OPS[step])
        return self.mark(op,n,raw)
