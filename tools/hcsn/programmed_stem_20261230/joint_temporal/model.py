"""Thirty-two independent contexts, two tickets each. Explicit input-conditioned HIA gates."""
from hashlib import sha256
import math
import numpy as np

OFFSET = 44336
BITS = 6000
HEADER = b'HXTEMP01'
SCALE = 1 << 20
NAMES = ('retry','done','expired_or_missing','unknown')


def require(ok):
    if not ok:
        raise ValueError('bad temporal contract')


def bipolar(i):
    return 2*((i >> np.arange(6))&1)-1


def validate(c,ticket,role,elapsed):
    require(all(type(x) is int for x in (c,ticket,role,elapsed)))
    require(0 <= c < 32 and ticket in (0,1) and 0 <= role <= 4 and 0 <= elapsed <= 1000000)


def build():
    # Five input symbols: query, write -, write +, confirm and cancel.
    # Each cell has six independent pairs b' = db*b + g*a + rb, a' = da*a + ra.
    keys = np.stack([bipolar(x) for x in range(64)])
    control = np.zeros((5,5,6),dtype='i1')
    for role in range(5):
        db,g,rb,da,ra = control[role]
        for j,(remember,trigger) in enumerate(((1,3),(3,1),(2,3),(3,2))):
            db[j],g[j] = int(role != trigger),int(role == trigger)
            da[j],ra[j] = int(role != remember),int(role == remember)
        # Armed a[4] is consumed by the first write. Repeated writes cannot refresh it.
        db[4],g[4],da[4] = 1,int(role in (1,2)),int(role not in (1,2))
        da[5],ra[5] = int(role != 4),int(role == 4)
    decay = [0,0,0,0,1,0]
    init = np.zeros((2,6),dtype='i1')
    init[1,4] = 1
    # Inputs: four paired matches, wrote -, wrote +, confirmation, cancel, fresh, bias.
    # Odd biases and doubled integer coefficients give signed margins of at least one.
    gate = [
        [2,2,0,0, 0,-4, 0,-4, 4,-5],
        [0,0,2,2,-4, 0, 0,-4, 4,-5],
        [0,0,0,0,-2,-2, 2,-2, 0,-1],
        [0,0,0,0, 2,-2,-2,-2, 2,-3],
        [0,0,0,0,-2, 2,-2,-2, 2,-3]]
    # Two sets of five gates. Higher ticket wins only when ready.
    decoder = [[4,0,0,0,0, 8,0,0,0,0, 0],
               [0,4,0,0,0, 0,8,0,0,0, 0],
               [0,0,0,0,0, 0,0,0,0,0, 1],
               [0,0,2,2,2, 0,0,2,2,2, 0]]
    arrays = (keys,control,decay,init,gate,decoder)
    data = HEADER+b''.join(np.asarray(a,dtype='i1').tobytes() for a in arrays)
    data += b''.join((3 << (18-((5*c+3)%16))).to_bytes(3,'little') for c in range(32))
    out = np.unpackbits(np.frombuffer(data,'u1'),bitorder='little')
    require(len(out) == BITS)
    return out


def edit_duration(bits,c,limit):
    require(type(c) is int and 0 <= c < 32 and type(limit) is int and 0 <= limit <= 15)
    out = bits.copy()
    cut = (3 << (18-limit)).to_bytes(3,'little')
    start = BITS-32*24+24*c
    out[start:start+24] = np.unpackbits(np.frombuffer(cut,'u1'),bitorder='little')
    return out


class Reader:
    """Use a verified NativeAffineStep for actual HIA, or NumPy for a numerical control."""
    def __init__(self,bits,native=None,*,arm='coupled'):
        require(type(bits) is np.ndarray and bits.dtype == np.uint8 and bits.shape == (BITS,))
        require(int(bits.max()) <= 1)
        require(arm in ('coupled','no_bridge','no_reverse','no_clock','refresh','no_cancel',
                        'no_context','no_ticket','latest_event'))
        self.arm = arm
        self.native = native
        raw = np.packbits(bits,bitorder='little').tobytes()
        require(raw[:8] == HEADER)
        self.identity = sha256(bits.tobytes()).hexdigest()
        cursor = 8

        def read(shape):
            nonlocal cursor
            n = math.prod(shape)
            values = np.frombuffer(raw,'i1',n,cursor).reshape(shape).astype('f8')
            cursor += n
            return values
        self.keys = read((64,6))
        self.control = read((5,5,6))
        self.decay = read((6,))
        self.init = read((2,6))
        self.gate = read((5,10))
        self.decoder = read((4,11))
        require(cursor == len(raw)-96)
        self.cuts = np.array([int.from_bytes(raw[k:k+3],'little') for k in range(cursor,len(raw),3)])
        legal = [3 << (18-j) for j in range(16)]
        require(all(x in legal for x in self.cuts))
        require(raw[:cursor] == np.packbits(build(),bitorder='little').tobytes()[:cursor])
        if arm == 'no_bridge':
            self.control[:,1,:4] = 0
        if arm == 'no_reverse':
            self.control[:,1,[1,3]] = 0
        if arm == 'no_clock':
            self.decay.fill(0)
        if arm == 'no_cancel':
            self.control[4] = self.control[0]
        if arm == 'refresh':
            self.control[1:3,0,4] = 0
            self.control[1:3,1,4] = 0
            self.control[1:3,2,4] = 1
        self.reset()

    def reset(self):
        self.b,self.a = np.broadcast_to(self.init[:,None,:],(2,64,6)).copy()
        self.scores = None

    def logits(self,c):
        require(type(c) is int and 0 <= c < 32)
        b,a = self.b[2*c:2*c+2],self.a[2*c:2*c+2]
        fresh = (b[:,4]*SCALE > self.cuts[c]).astype('f8')
        features = np.column_stack((b[:,:4],a[:,[0,2,1,5]],fresh,np.ones(2)))
        fired = features @ self.gate.T > 0
        return self.decoder @ np.r_[fired.ravel().astype('f8'),1.]

    def step(self,c,ticket,role,elapsed=0):
        validate(c,ticket,role,elapsed)
        if self.arm == 'latest_event' and role:
            self.reset()
        x = bipolar(2*c+ticket)
        if self.arm == 'no_context':
            x[1:] = 0
        if self.arm == 'no_ticket':
            x[0] = 0
        match = self.keys @ x == np.abs(x).sum()
        ctrl = self.control[match.astype('i8')*role].copy()
        rate = math.ldexp(1.,-min(elapsed,1075))
        ctrl[:,0] *= np.where(self.decay == 1,rate,1.)
        db,g,rb,da,ra = np.moveaxis(ctrl,1,0)
        if self.native is None:
            self.b,self.a = db*self.b+g*self.a+rb,da*self.a+ra
        else:
            self.b,self.a = self.native.step(self.b,self.a,dict(db=db,g=g,rb=rb,da=da,ra=ra))
        self.scores = self.logits(c)
        return int(self.scores.argmax())
