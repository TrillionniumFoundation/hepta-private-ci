"""Compile an inverse readout as monotone preimages. Run seek/recode via native HIA."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from document_hia import *
from span_dual import GROUP_START,CODE,aged,h,mapping
def output(x):return h((x.astype('f8')/float(Q)).astype('f4'))
def inverse(goal,closed):
    # Find the least Q31 argument mapping to >= goal (or > goal).
    lo=np.full(len(goal),Q//8,dtype='i8');hi=np.full_like(lo,int(float(BOX)*Q)+1)
    for k in range(32):
        mid=(lo+hi)//2
        amp=output(mid)
        found=amp>=goal if closed else amp>goal
        hi=np.where(found,mid,hi);lo=np.where(found,lo,mid+1)
    assert np.array_equal(hi,lo)
    return hi
def preimages(mats):
    tiles,_,_=mapping(mats);records=np.asarray(CODE,dtype='i8')
    banks=[];first=[];used=set()
    for n,(left,right)in enumerate(tiles):
        lo=inverse(left,True);hi=inverse(right,False)-1
        assert np.all(lo<=hi)and np.all(lo[1:]>hi[:-1])
        assert np.array_equal(output(lo),left)and np.array_equal(output(hi),right)
        assert np.all(output(lo-1)<left)and np.all(output(hi+1)>right)
        codes=aged(records,n)
        if n>16:codes=codes[GROUP_START]
        logical=codes@np.array([1,32,1024,32768],dtype='i8')
        raw=np.column_stack([lo,hi,logical]).astype('<u8')
        banks.append(raw.tobytes())
        used.update(int(x)for x in logical)
        first.append((lo[0],hi[-1],n+1))
    table=np.asarray(first[::-1],dtype='<u8')
    assert np.all(table[1:,0]>table[:-1,1]) and len(used)==214305
    return table.tobytes(),banks
def engine(root,dep):
    p={};f={}
    for name in ('dual','route','seek','recode'):
        p[name]=build((ROOT/(name+'.hepta')).read_text(),name,dep,root)
        so=root/(name+'.so')
        if name!='recode':f[name]=function(so,name)
        else:
            fun=getattr(C.CDLL(str(so.resolve())),name)
            fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64;f[name]=fun
    return p,f
class Native:
    def __init__(self,mats,f):
        self.weights=encode(mats);self.f=f
        self.clock,self.bands=preimages(mats)
        self.microsteps=0;self.reads=0;self.reset()
    def motion(self,rows):
        if not rows:return
        body=struct.pack('<%dQ'%len(rows),*rows)
        scratch=(C.c_uint64*2)(*self.state)
        if self.f['dual'](body,len(body),self.weights,len(self.weights),scratch,16):raise ArithmeticError('dynamics')
        self.microsteps+=len(rows);self.state=tuple(scratch)
    def reset(self):
        self.state=(Q//2,Q//2);self.motion([0]*30)
    def lookup(self,bank,address):
        dst=C.c_uint64();src=C.c_uint64(address)
        if self.f['seek'](C.byref(src),8,bank,len(bank),C.byref(dst),8):raise ArithmeticError('uncertified')
        return dst.value
    def coded(self):
        self.reads+=1;b=self.state[0]
        age=self.lookup(self.clock,b)
        return 0 if age==0 else self.lookup(self.bands[age-1],b)
    def recode(self,word,command,value,denied):
        src=(C.c_uint64*4)(word,command,value,int(denied));dst=(C.c_uint64*5)()
        if self.f['recode'](src,32,dst,40):raise ValueError('rejected')
        return tuple(dst[:4]),dst[4]
    def read(self):return self.recode(self.coded(),0,0,False)[0]
    def operate(self,gap,side=None,value=0,denied=False):
        if type(gap)is not int or gap<0 or type(denied)is not bool or (side is not None and(type(side)is not int or side not in [0,1]))or type(value)is not int or not 0<=value<=16:raise ValueError('input')
        prior=self.state
        try:
            self.motion([1]*min(gap,49))
            payload,at=self.recode(self.coded(),0 if side is None else side+1,value,denied)
            if at!=1:
                self.motion([0]*30+([2,at]if at else []))
                if self.read()!=payload:raise ArithmeticError('state')
            return payload
        except BaseException:
            self.state=prior;raise
