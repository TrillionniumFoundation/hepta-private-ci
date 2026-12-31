"""Directly assign an operator kernel and guarded routing thresholds."""
from dataclasses import dataclass
import struct
from quantity_symbolic.exact import need
# form 1 binary, 2 unary prefix, 3 unary postfix. The left/right powers are Pratt binding powers.
# mode 1 reads a bilinear numerator and denominator in coordinates [1, u, v, u*v].
# Other modes dispatch guarded power, factorial, absolute value and exact radical.
ZERO=(0,0,0,0)
ONE=(1,0,0,0)
def row(form,l,r,mode,n=ZERO,d=ONE,guard=0,limit=0):
    return form,l,r,mode,guard,limit,*n,*d
ROWS={
 "+":row(1,20,21,1,(0,1,1,0)),
 "-":row(1,20,21,1,(0,1,-1,0)),
 "*":row(1,40,41,1,(0,0,0,1)),
 "/":row(1,40,41,1,(0,1,0,0),(0,0,1,0),1),
 "^":row(1,80,80,2,guard=2,limit=96),
 "neg":row(2,0,60,1,(0,-1,0,0)),
 "pos":row(2,0,60,1,(0,1,0,0)),
 "!":row(3,100,0,3,guard=4,limit=80),
 "%":row(3,100,0,1,(0,1,0,0),(100,0,0,0)),
 "abs":row(2,0,110,4),
 "sqrt":row(2,0,110,5,guard=8,limit=2),
 "cube_root":row(2,0,110,5,limit=3),
}
ORDER=tuple(ROWS)
LEX=struct.Struct("14b")
CUES=("body","equality","goal","function","roots","mod","hole","letters",
      "declared","list","unsupported","multiple","calculation","series","numeric","ratio")
# Route selection; the exact frame parser is mandatory even after an activation.
RULES=[
    ("expr","body numeric","equality function roots mod hole series"),
    ("system","body equality letters","function roots mod hole series"),
    ("unknown","body equality hole","function roots mod letters series"),
    ("vieta","body equality roots letters","function mod hole series"),
    ("function","body function equality goal","roots mod hole series"),
    ("mod","body mod numeric","function roots hole letters series"),
    ("series","body series numeric","function roots hole letters mod"),
]
TAGS=tuple(op for op,_,_ in RULES)
ROUTE=struct.Struct("<HHBB")
OFFSET=LEX.size*len(ORDER)
CONFIG=struct.Struct("<10H")
CONFIGURATION=(1400,384,240,32,3,10,12,8,40,64) # chars, math size, tokens, stack, variables, clauses, degree, linear reductions, digit budget, nodes
SIZE=OFFSET+len(RULES)*ROUTE.size+CONFIG.size
need(8*SIZE<=10216)

def mask(vals):return sum(1<<CUES.index(k) for k in set(vals))

def image():
    out=b"".join(LEX.pack(*r) for r in ROWS.values())
    for i,(key,p,n) in enumerate(RULES):
        yes,no=mask(p.split()),mask(n.split()+["unsupported","multiple"])
        need(not yes&no)
        out+=ROUTE.pack(yes,no,yes.bit_count(),i+1)
    return out+CONFIG.pack(*CONFIGURATION)

@dataclass(frozen=True)
class Operator:
    form:int
    left:int
    right:int
    mode:int
    guard:int
    limit:int
    top:tuple
    bottom:tuple

class Page:
    def __init__(self,raw):
        need(type(raw) is bytes and len(raw)==SIZE,"size")
        self.raw=raw
        self.ops={}
        for op,vals in zip(ORDER,LEX.iter_unpack(raw[:OFFSET]),strict=True):
            data=Operator(*vals[:6],vals[6:10],vals[10:])
            need(0<=data.form<=3 and 0<=data.mode<=5 and 0<=data.guard<=15,"opcode")
            need(min(data.left,data.right,data.limit)>=0 and data.limit<=96,"operator_limit")
            self.ops[op]=data
        self.rules=list(ROUTE.iter_unpack(raw[OFFSET:-CONFIG.size]))
        for y,n,h,k in self.rules:need(not (y&n) and h<=16 and k<=len(TAGS),"router")
        cfg=CONFIG.unpack(raw[-CONFIG.size:])
        need(all(v<=m for v,m in zip(cfg,CONFIGURATION)),"budget")
        self.cfg=cfg

    def choose(self,signals):
        x=mask(signals)
        return tuple(dict.fromkeys(TAGS[k-1] for a,b,t,k in self.rules
                 if k and (x&a).bit_count()-(x&b).bit_count()>=t))

def edit(raw,key,offset,value):
    """Single signed coefficient write with readback. No mutation of the caller's bytes."""
    Page(raw)
    need(key in ORDER and 0<=offset<LEX.size and -128<=value<=127,"address")
    pos=ORDER.index(key)*LEX.size+offset
    b=raw[:pos]+bytes((value%256,))+raw[pos+1:]
    Page(b)
    return b
