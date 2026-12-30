"""Minimal offline semantic gate. Prediction consumes frozen numeric parameters and one anonymous observation."""
from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType
import base64,sys,struct,hashlib
import numpy as np
D=Path(__file__).resolve().parent
LAT=D.parent/'field_latency'
if hashlib.sha256((LAT/'flow.py').read_bytes()).hexdigest()!='814d086c122e11c691fcb6a1f2bd796cdb69ddb1423b945c583d15436d4083c0':
    raise ValueError('unexpected dynamics')
sys.path.insert(0,str(LAT))
from flow import visible,run,T
Q=1<<20
UNIT=Q*Q
DEAD=UNIT//2048
CAP=64*Q
HEADER=struct.Struct('<8sHHHH')
FAMILY=('parent','old','static','flat','uniform','extent','relative','states','right','merged_right','continuous')
DIMS=(76,76,100,148,100,100,100,92,100,100,100)
DIM=dict(zip(FAMILY,DIMS))
BASE=struct.Struct('<H76i')
MAGIC=b'HCFCF01\0'
def valid_address(a):
    i,j=a%16,a//16
    return 0<=a<2048 and (i&7) in (0,1,3,7) and (j&3)!=1 and ((j>>2)&3)!=1
def integers(z,upper):
    return all(type(i)==int and 0<=i<upper for i in z)
def observation(o):
    if type(o) not in (list,tuple) or len(o)!=5:raise ValueError('five observations required')
    a,h,t,s,g=o
    if type(a)!=int or not valid_address(a) or type(h)!=int or not 0<=h<32768:raise ValueError('bad address')
    if not(2<=len(t)<=4 and integers(t,1<<20)):raise ValueError('coarse event')
    if len(s)!=len(g) or not 0<len(g)<=8 or not integers(s,256) or not integers(g,9):raise ValueError('cue domain')
    if not all(g) or g[-1]!=1 or not all((m&15) and (m>>4)&~(m&15)==0 and (m&15)<(1<<len(t)) for m in s):
        raise ValueError('cue encoding')
    return a,h,tuple(t),tuple(s),tuple(g)
def quant(v):return np.rint(Q*v).astype(np.int64)
def changed(v):
    return np.maximum(0,v-DEAD)-np.maximum(0,-v-DEAD)
def readonly(a):
    b=np.array(a,dtype='<i4')
    return np.frombuffer(b.tobytes(),dtype='<i4').reshape(b.shape)
def check(w,dim):
    if len(w)!=dim or not any(w) or sum(abs(int(x)) for x in w)>CAP:raise ValueError('weight row')
@dataclass(frozen=True)
class Model:
    mode:str
    signs:int
    basis:np.ndarray
    old:object
    patches:tuple
    def binary(self):
        k=FAMILY.index(self.mode)
        header=HEADER.pack(MAGIC,k,DIMS[k],len(self.old),len(self.patches))
        old=b''.join(BASE.pack(a,*w) for a,w in sorted(self.old.items()))
        row=struct.Struct('<H%di'%DIMS[k])
        return (header+self.signs.to_bytes(256,'little')+np.asarray(self.basis,'<i4').tobytes()+old+
                b''.join(row.pack(a,*w) for a,w in self.patches))
    def extend(self,changes):
        return parse(Model(self.mode,self.signs,self.basis,self.old,self.patches+tuple(changes)).binary())
    def prefix(self,n):
        if type(n)!=int or n<0 or n>len(self.patches):raise ValueError('version')
        return Model(self.mode,self.signs,self.basis,self.old,self.patches[:n])
    def coarse(self,h,t):
        # Exact finite response table, computed once with HIA Q24 on the 28 legal binary histories.
        code=np.zeros(20,np.int64)
        for j,m in enumerate(t):code+=((m>>np.arange(20))&1)<<j
        block=self.basis[(1<<len(t))-4+code]
        return np.concatenate(([Q],(2*((h>>np.arange(15))&1)-1)*Q,block.T.ravel()))
    def origin(self,a,x):
        return (2*((self.signs>>a)&1)-1)*UNIT+(int(self.old[a]@x[:76]) if a in self.old else 0)
    def score(self,item,split=False):
        a,h,t,s,g=observation(item)
        x=self.coarse(h,t)
        val=self.origin(a,x)
        window=[w for r,w in self.patches if a==r]
        if not window:return val
        y=augment(x,s,g,self.mode,split)
        delta=changed(np.asarray(window,dtype=np.int64)@y)
        return val+int(delta.sum())
    def accept(self,item):
        if item is None:return False
        y=self.score(item)
        return bool(y>0 or (y==0 and ((self.signs>>item[0])&1)))
def parse(data):
    if type(data)!=bytes or len(data)<608:raise ValueError('extent')
    mark,i,d,n,k=HEADER.unpack_from(data)
    if mark!=MAGIC or i>=len(FAMILY) or d!=DIMS[i] or n>576 or k>576*8 or (i==0 and k):raise ValueError('format')
    record=struct.Struct('<H%di'%d)
    if len(data)!=608+n*BASE.size+k*record.size:raise ValueError('length')
    signs=int.from_bytes(data[16:272],'little')
    basis=np.frombuffer(data,dtype='<i4',count=84,offset=272).reshape(28,3)
    if abs(basis.astype(np.int64)).max()>int(Q*2.5):raise ValueError('state range')
    rows={}
    j=608
    prior=-1
    for a,*w in BASE.iter_unpack(data[j:j+n*BASE.size]):
        if not valid_address(a) or a<=prior:raise ValueError('base ordering')
        check(w,76)
        rows[a]=readonly(w)
        prior=a
    patches=[]
    last=-1
    count=0
    for a,*w in record.iter_unpack(data[j+n*BASE.size:]):
        if not valid_address(a) or a<last:raise ValueError('patch ordering')
        count=count+1 if a==last else 1
        if count>8:raise ValueError('patch limit')
        check(w,d)
        patches.append((a,readonly(w)))
        last=a
    return Model(FAMILY[i],signs,basis,MappingProxyType(rows),tuple(patches))
@lru_cache(maxsize=384)
def outputs(symbols,gaps,split):
    # Subdivide each piece at 1/4 only for the stability test. Keep the original lexical input unchanged.
    n=len(gaps)
    total=sum(gaps)
    v=np.array([[(1 if u>>j&1 else -1) for j in range(8)] for u in symbols])
    r=np.array(gaps)
    position=(2*np.arange(n)+1-n)/n
    flat=np.zeros((8,9))
    flat[:n,:8]=v
    flat[:n,8]=r/8
    static=np.concatenate([v.mean(0),position@v/n,r@v/(8*n)])
    values=dict(parent=np.zeros(0),old=np.zeros(0),static=static,flat=flat.ravel())
    joint=lambda b,u,z:np.concatenate([4*(b-.375),2*(.75-u),4*(z-.375)])
    for key,steps in [('uniform',[T]*n),('extent',[T*total/n]*n),('relative',[T*(m*n/total) for m in gaps]),
                      ('continuous',[T*m for m in gaps])]:
        b,u,z,right=visible(run(symbols,steps,(.25,.75) if split else (1.,)))
        values[key]=joint(b,u,z)
        if key=='continuous':
            values['right']=joint(b,u,right)
            values['states']=values[key][:16]
            drive=[]
            for m,x in zip(symbols,gaps):
                if drive and drive[-1][0]==m:drive[-1][1]+=x
                else:drive.append([m,x])
            b,u,_,right=visible(run([m for m,x in drive],[T*x for m,x in drive]))
            values['merged_right']=joint(b,u,right)
    return {k:readonly(quant(y)) for k,y in values.items()}
def augment(x,s,g,mode,split=False):
    full=np.concatenate((x,outputs(s,g,split)[mode])).astype(np.int64)
    if len(full)!=DIM[mode] or np.abs(full).max()>2.5*Q:raise ValueError('feature bound')
    return full
def load(path=None):
    if path is None:path=D/'FUSED.base64'
    return parse(base64.b64decode(Path(path).read_bytes().strip(),validate=True))
def allow(item,model=None):
    return (load() if model is None else model).accept(item)
