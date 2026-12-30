"""Streaming API for fused HIA v9 task projections. Caller owns the version bit and edit mask."""
from pathlib import Path
import ctypes as C,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bank_core import check,sha,IN,OUT,INITIAL,ZERO
def pack(w,v,s,n,e):
    valid=lambda x,a,b:type(x)is int and a<=x<=b
    check(len(w)==4 and all(valid(x,0,1023)for x in w),'unsigned words')
    check(valid(v,0,1)and valid(e,0,31),'switch')
    check(len(s)==len(n)==40,'lane count')
    raw=[*w,v]
    for st,nt in zip(s,n):
        check(len(st)==2 and all(valid(x,0,255)for x in st),'state')
        check(len(nt)==10 and all(valid(x,-3,3)for x in nt),'noise')
        raw.extend(st);raw.extend(nt)
    return IN.pack(*raw,e)
class Port:
    def __init__(self,so,digest):
        path=Path(so).resolve()
        check(sha(path.read_bytes())==digest,'object identity')
        f=C.CDLL(str(path)).streamframe
        f.argtypes=[C.c_void_p,C.c_size_t]*2
        f.restype=C.c_uint64
        self.f=f
    def run(self,data):
        check(len(data)==IN.size,'length')
        x=C.create_string_buffer(data,IN.size);y=C.create_string_buffer(OUT.size)
        check(self.f(x,IN.size,y,OUT.size)==0,'native return')
        return OUT.unpack(y.raw)
    def frame(self,words,version,old,noise=ZERO,edits=0):
        y=self.run(pack(words,version,old,noise,edits))
        state=tuple(zip(y[4:84:2],y[5:84:2]))
        result={}
        for j,tag in enumerate(('B','A','pair')):
            off=84+j*74
            result[tag]=(y[off:off+4],y[off+4:off+39],y[off+39:off+74])
        check(y[:4]==result['B'][0],'duplicate B port')
        return state,result
class Stream:
    def __init__(self,port):self.port=port;self.state=INITIAL
    def step(self,words,version,noise=ZERO,edits=0):
        self.state,result=self.port.frame(words,version,self.state,noise,edits)
        return result
