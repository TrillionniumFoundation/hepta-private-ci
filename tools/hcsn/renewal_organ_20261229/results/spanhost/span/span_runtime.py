"""Clean-room controlled command stream and Q38/HIA CPU execution."""
from pathlib import Path
import sys,ctypes as C,struct,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_cert import *
OPS=('wait','at A','at B','clear')
RESET=(0,3,0)
def parse(text):
    """One command per line. Syntax 'GAP [not ](at A|at B|wait|clear)'."""
    for line in text.splitlines():
        raw,sep,s=line.strip().partition(' ')
        if not sep or not raw.isascii()or not raw.isdecimal()or int(raw)>=1<<64:
            raise ValueError('invalid delay')
        neg=s.startswith('not ')
        op=OPS.index(s[4:]if neg else s)
        yield int(raw),op,int(neg)
def atom(dt,op,neg):
    if not (0<=dt<1<<64 and 0<=op<=3 and 0<=neg<=1):raise ValueError('event')
    return 0 if neg else op
def fsm(state,e):
    """Minimal discrete reference. 0 empty, else one of 34 age-location states."""
    gap,v,n=e
    k=atom(gap,v,n)
    if k:return 0 if k==3 else (k-1)*(H+1)+1
    if not state:return 0
    return state+gap if (state-1)%(H+1)+gap<=H else 0
def direct(events):
    s=0
    for event in events:
        s=fsm(s,event)
        yield 0 if not s else 1+(s-1)//(H+1)
def integer(events,header,w,scale=Q,den=K,start=None):
    b,r=start or (scale//2,scale//2)
    hi,lo=header
    for e in events:
        dt,op,n=e
        tag=atom(*e)
        d,g,c,a,f=w[tag*(LIMIT+1)+min(dt,LIMIT)]
        b,r=(d*b+g*r+c*scale)//den,(a*r+f*scale)//den
        yield b,r,(1 if b>hi else 2 if b<lo else 0)
class Span:
    def __init__(self,so,header,w):
        self.lib=C.CDLL(str(Path(so).resolve()))
        self.fn=self.lib.span
        self.fn.argtypes=[C.c_void_p,C.c_size_t]*3
        self.fn.restype=C.c_uint64
        self.bank=encode(header,w)
        self.state=(Q//2,Q//2)
        self.reset()
    def reset(self):
        self.state=(Q//2,Q//2)
        assert self.chunk([RESET])[-1]==0
    def apply(self,matrix):
        if matrix.ndim!=2 or matrix.shape[1]!=3 or matrix.dtype!=np.dtype('<u8') or not matrix.flags.c_contiguous:
            raise ValueError('expected contiguous little-endian u64 triples')
        if not 0<len(matrix)<=4096:raise ValueError('empty or too large')
        out=np.empty_like(matrix)
        out[0,:2]=self.state
        rc=self.fn(matrix.ctypes.data,matrix.nbytes,self.bank,len(self.bank),out.ctypes.data,out.nbytes)
        if rc!=0:raise ValueError('kernel rejected record')
        self.state=tuple(map(int,out[-1,:2]))
        return out
    def chunk(self,events):
        rows=list(events)
        for e in rows:atom(*e)
        return self.apply(np.asarray(rows,dtype='<u8'))[:,2].tolist()
    def query(self,text):return self.chunk(parse(text))[-1]
def from_paths(root,so):
    core,_=attach(Path(root).resolve())
    hold,_,_,ops=init(core)
    return Span(so,*stream_weights(hold,ops))
