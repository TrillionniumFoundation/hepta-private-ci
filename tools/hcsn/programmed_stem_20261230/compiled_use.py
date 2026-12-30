"""HCU1 proposal codec. No effects, UI access, credentials, or approval mechanism."""
from dataclasses import dataclass
import hashlib
import struct


@dataclass(frozen=True)
class Proposal:
    generation: int
    capability_digest: bytes
    frames: tuple
    proposal_digest: bytes
    authority: str = "DENY_ALL"


def _digest(b):
    return hashlib.sha256(b).digest()


def _require(condition):
    if not condition:
        raise ValueError('rejected HCU1 data')


def _bound_digest(x):
    _require(type(x) is bytes and len(x)==32 and any(x))
    return x


def _int(x,low,high):
    _require(type(x) is int and low<=x<=high)
    return x


def _i(x):
    return _int(x,-(1<<31),(1<<31)-1)


def _payload(action):
    _require(type(action) is tuple and len(action)>=1 and type(action[0]) is str)
    match action:
        case ('ReadAccessibilityTree',):
            return 1, b''
        case ('Click',target,x,y):
            return 2, _bound_digest(target)+struct.pack('>ii',_i(x),_i(y))
        case ('TypeText',text):
            _require(type(text) is str and 1<=len(text)<=160)
            b = text.encode('utf-8')
            _require(1<=len(b)<=160)
            return 3, struct.pack('>I',len(b))+b
        case ('Scroll',delta):
            return 4, struct.pack('>i',_i(delta))
        case ('CaptureRegion',x,y,w,h):
            _require(_int(w,1,2**32-1)*_int(h,1,2**32-1)<=16777216)
            return 5, struct.pack('>iiII',_i(x),_i(y),w,h)
        case _:
            raise ValueError('unsupported HCU1 action')


def _frame(action,seq,generation,capability_digest,allowed):
    opcode,data = _payload(action)
    _require(allowed & (1 << (opcode-1)))
    identity = struct.pack('>QQ',generation,seq) + capability_digest
    tag = _digest(b'hepta.compiled-use.action.v1\0'+identity+bytes([opcode])+data)
    return struct.pack('>4sHBB48s32sI164s',b'HCU1',1,opcode,0,identity,tag,len(data),data)


def propose(actions,generation,capability_digest,allowed):
    """Accept externally supplied action mask and identity only for data binding."""
    _int(generation,1,2**64-1)
    _bound_digest(capability_digest)
    _int(allowed,0,31)
    _require(type(actions) in (tuple,list) and 1<=len(actions)<=64)
    frames = tuple(_frame(a,i,generation,capability_digest,allowed) for i,a in enumerate(actions,1))
    record = b'hepta.compiled-use.proposal.v1\0'+struct.pack('>Q',generation)+capability_digest
    return Proposal(generation,capability_digest,frames,_digest(record+b''.join(frames)))


def _parse(frame):
    _require(type(frame) is bytes and len(frame)==256)
    op, n = frame[6], int.from_bytes(frame[88:92],'big')
    _require(n<=164)
    data = frame[92:92+n]
    if op==1 and n==0:
        return ('ReadAccessibilityTree',)
    if op==2 and n==40:
        return ('Click',*struct.unpack('>32sii',data))
    if op==3 and 4<n<=164 and int.from_bytes(data[:4],'big')==n-4:
        return ('TypeText',data[4:].decode('utf-8'))
    if op==4 and n==4:
        return ('Scroll',*struct.unpack('>i',data))
    if op==5 and n==16:
        return ('CaptureRegion',*struct.unpack('>iiII',data))
    raise ValueError('bad payload')


def verify(proposal,generation,capability_digest,allowed):
    """Rebuild every byte, including reserved and padding bytes, with current inputs."""
    _require(type(proposal) is Proposal and type(proposal.frames) is tuple)
    _require(1<=len(proposal.frames)<=64 and type(proposal.authority) is str)
    _int(proposal.generation,1,2**64-1)
    _bound_digest(proposal.capability_digest)
    _require(type(proposal.proposal_digest) is bytes and len(proposal.proposal_digest)==32)
    decoded = tuple(_parse(frame) for frame in proposal.frames)
    _require(propose(decoded,generation,capability_digest,allowed)==proposal)
    return decoded
