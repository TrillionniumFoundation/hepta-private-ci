"""Directly written visual, sequence and successor readouts. No Qt or task labels."""
import numpy as np
import hia_q38 as h
from hashlib import sha256
import json

Q,S=h.Q,h.S
ZERO=(0,)*20
# Dimensionless probe positions inside an icon, using the short edge of the
# observed control. Glyph drawing is not imported into this module.
PROBES=((0,.62),(0,-.62),(-.43,.33),(-.43,-.62),(.43,.33),(.43,-.62),(0,0),(.72,.55))
# play, pause, stop, add, subtract, previous, next
WORDS=('00110010','00111100','11111111','11000010','00000010','00001011','00100011')
BAD=4095
METHODS=('current','window4','ordinary','hia','ungated')


def pad(rows):
    rows=tuple(rows)
    if len(rows)>20:
        raise ValueError('too wide')
    return rows+((0,)*5,)*(20-len(rows))


def ave(i,j):
    return i,j,S//2,S//2,0


def design():
    # 7 handwritten patterns. Share identical pair tests in the first stage.
    first=[]
    second=[]
    for word in WORDS:
        cells=[i if v=='1' else i+8 for i,v in enumerate(word)]
        addresses=[]
        for i in range(0,8,2):
            row=ave(cells[i],cells[i+1])
            if row not in first:
                first.append(row)
            addresses.append(first.index(row))
        second.extend((ave(*addresses[:2]),ave(*addresses[2:])))
    return pad(first),pad(second),pad(ave(2*i,2*i+1) for i in range(7))


VISION=design()
SHIFT=pad(((0,1,S//8,S//2,0),))
HOLD=pad(((0,0,S,0,0),))
# Oldest digit first. Match all three bits and take the following digit,
# with a cyclic wrap at address three. No position labels enter these layers.
READ=(
 pad(ave(i,12+i%3) for i in range(12)),
 pad([ave(3*i,3*i+1) for i in range(4)]+[ave(3*i+2,3*i+2) for i in range(4)]),
 pad(ave(i,i+4) for i in range(4)),
 pad(ave(i,4+3*((i+1)%4)+k) for k in range(3) for i in range(4)),
 pad(ave(2*i,2*i+1) for i in range(6)),
 pad(ave(2*i,2*i+1) for i in range(3)))
# Initial carry S/2 implements OR (quotient) and XNOR (remainder high bit).
def high(n):
    return (S//2,)*n+(0,)*(20-n)


INITIAL=(high(12),ZERO,ZERO,ZERO,high(6),high(3))
PIN=sha256(json.dumps([PROBES,WORDS,VISION,SHIFT,HOLD,READ,INITIAL],separators=(',',':')).encode()).hexdigest()


def layer(engine,x,rows,carry=ZERO):
    return engine.step(tuple(x)+(0,)*(32-len(x)),rows,carry)


def recognize(engine,bits):
    v=tuple(Q*b for b in bits)+tuple(Q*(1-b) for b in bits)
    for rows in VISION:
        val,r=layer(engine,v,rows)
        if any(r):
            raise ArithmeticError('unexpected visual remainder')
        v=val
    winners=[i+1 for i,y in enumerate(v[:7]) if y==Q]
    return winners[0] if len(winners)==1 else -1


def update(engine,state,observed,gate=True):
    if not 0<=state<=BAD or not -1<=observed<=7:
        raise ValueError('code')
    if state==BAD or observed<0 or observed and state&7:
        return BAD
    op=SHIFT if observed or not gate else HOLD
    y,r=layer(engine,(state<<11,observed*(Q//8)),op)
    if any(r) or (gate or observed) and y[0]&2047:
        raise ArithmeticError('not a 12-bit state')
    return y[0]>>11


def successor(engine,state,query):
    if not 0<query<=7 or not 0<=state<=BAD:
        return None
    # Host rejects noncanonical cycles. It never chooses the successor.
    distinct={(state>>(3*i))&7 for i in range(4)}
    if 0 in distinct or len(distinct)!=4:
        return None
    bits=tuple((state>>i)&1 for i in range(12))
    x=bits+tuple((query>>i)&1 for i in range(3))
    _,r=layer(engine,x,READ[0],INITIAL[0])
    a,_=layer(engine,tuple(z>>37 for z in r[:12]),READ[1])
    b,_=layer(engine,a[:8],READ[2])
    if sum(b[:4])!=1:
        return None
    v,_=layer(engine,b[:4]+bits,READ[3])
    v,_=layer(engine,v[:12],READ[4],INITIAL[4])
    v,_=layer(engine,v[:6],READ[5],INITIAL[5])
    return v[0]+2*v[1]+4*v[2]


def spans(line):
    changes=np.flatnonzero(np.diff(np.r_[False,line,False].astype(np.int8)))
    return zip(changes[::2].tolist(),changes[1::2].tolist())


def regions(img):
    """Project blank separators; discard style, alpha and palette identity."""
    if type(img) is not np.ndarray or img.ndim!=3 or img.shape[2]!=3 or img.dtype!=np.uint8:
        raise ValueError('RGB pixels only')
    # All three channels of a board outside the controls are flat.
    fg=img[:,:,0]!=img[0,0,0]
    fg|=img[:,:,1]!=img[0,0,1]
    fg|=img[:,:,2]!=img[0,0,2]
    if not fg.any():
        return []
    boxes=[]
    for y,v in spans(fg.any(axis=1)):
        for x,u in spans(fg[y:v,:].any(axis=0)):
            yy=np.flatnonzero(fg[y:v,x:u].any(axis=1))
            if yy.size:
                boxes.append((x,y+int(yy[0]),u,y+int(yy[-1])+1))
    return boxes


def observe(img,box):
    x,y,u,v=box
    w,t=u-x,v-y
    cx,cy=(x+u-1)/2,(y+v-1)/2
    def samples(points):
        a=np.array([img[round(cy+b),round(cx+a)] for a,b in points],dtype=np.int16)
        return a
    def compass(q):
        return samples(((q*w,0),(-q*w,0),(0,q*t),(0,-q*t)))
    face=np.median(compass(.32),axis=0)
    active=np.count_nonzero(np.max(abs(compass(.44)-face),axis=1)>=64)>=3
    r=.295*min(w,t)
    points=samples([(a*r,b*r) for a,b in PROBES])
    bits=tuple(int(x) for x in (np.max(abs(points-face),axis=1)>=64))
    return bool(active),bits,(round(cx),round(cy))


def scan(engine,img,query=False):
    boxes=regions(img)
    if not boxes:
        return 0,{}
    if len(boxes)!=7:
        return -1,{}
    active=[]
    found={}
    for box in boxes:
        a,b,center=observe(img,box)
        if a or query:
            k=recognize(engine,b)
            if k<1 or k in found:
                return -1,{}
            found[k]=center
            if a:
                active.append(k)
    if len(active)!=1:
        return -1,{}
    return active[0],found if query else {}


def direct(seq,anchor):
    if len(seq)!=4 or len(set(seq))!=4 or min(seq)<1 or anchor not in seq:
        return None
    return seq[(seq.index(anchor)+1)%4]


class Reader:
    """All arms share the same frozen pixel-to-symbol evidence. No target, position or style hints."""
    def __init__(self,engine):
        self.e=engine
        self.state=0
        self.leaky=0
        self.window=[]
        self.listing=[]

    def see(self,pixels):
        k,_=scan(self.e,pixels)
        self.window=(self.window+[k])[-4:]
        if k:
            self.listing.append(k)
        self.state=update(self.e,self.state,k)
        self.leaky=update(self.e,self.leaky,k,False)
        return k

    def decide(self,pixels):
        cue,board=scan(self.e,pixels,True)
        if cue<1 or len(board)!=7:
            return dict.fromkeys(METHODS),cue
        prior=cue%7+1
        recent=[x for x in self.window if x>0]
        fixed=direct(recent,cue)
        if fixed is None and cue in recent and recent.index(cue)+1<len(recent):
            fixed=recent[recent.index(cue)+1]
        if fixed is None:
            fixed=recent[0] if recent and cue not in recent else prior
        predictions=(prior,fixed,direct(self.listing,cue),successor(self.e,self.state,cue),
                     successor(self.e,self.leaky,cue))
        return {k:board.get(pred) for k,pred in zip(METHODS,predictions)},cue
