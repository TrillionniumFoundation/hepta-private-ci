"""Direct event-to-operation weights. The controller has no access to a story, ID or equation."""
from pathlib import Path
import sys,hashlib
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from stem_capacity import bank
OPS=('stop','add','diff','mul','div')
N=11
W,L=2048,30

def rule(i,j,variant='broad'):
    k=j%8
    selected,unknown,late,compare=[bool(j&x) for x in (8,16,32,64)]
    if variant=='guard':
        if selected and (i in (3,4,5,6,9,10) or (i==0 and k in (0,6))):
            return 'stop'
        if k==1 and compare and i in (2,3,8):
            return 'stop'
        if k==1 and compare and selected and late:return 'stop'
        if i==4 and k==4:return 'stop'
    if i==9:return 'div'
    if i in (4,5,6):
        if k==1:return 'stop'
        if k==5 or i==5:return 'div'
        if k in [0,6] and i==4:return 'mul'
        return 'stop'
    if k==5:return 'div'
    if k==1:
        if i in (2,8) and compare and late:return 'stop'
        if i==3 and not selected:return 'stop'
        return 'diff'
    if k==2:
        if i in (1,7):return 'diff'
        if i in (2,8):return 'add'
        return 'stop'
    if k==6 and i not in (2,7,8):return 'add'
    if i==7:return 'diff'
    if i==1:
        if k==3 or unknown and late:return 'diff'
        if k==4:return 'add'
    if i==2 and k in (3,4):return 'diff'
    if i==8 and k in (3,4):return 'diff'
    return 'stop'
def target(variant):
    return np.asarray([[[1 if op==rule(i,j,variant) else -1 for j in range(128)]
         for i in range(N)] for op in OPS],dtype=float)
def compiled(variant):
    a,v=bank.compiler(W,L,N,'local')
    return np.stack([bank.assign(a,t,v) for t in target(variant)])
def sha(w):return hashlib.sha256(w.tobytes()).hexdigest()
class Head:
    def __init__(self,w,reset=False):
        self.image=w.copy()
        self.image.flags.writeable=False
        assert w.shape==(len(OPS),N,128) and w.dtype==np.float32
        self.reset=reset;self.layout=bank.compile_layout(W,L,N);self.x,self.q=bank.events(N)
        self.calls=0
    def read(self,i,j):
        assert 0<=i<N and 0<=j<128
        b,g,s=bank.physical(self.layout,W,self.x[[i]],self.q[[j]],reset=self.reset)
        self.calls+=1
        z=s*((self.image.reshape(len(OPS),-1))@(b[0]*g[0]))
        margin=float(min(abs(z)))
        if not np.isfinite(z).all() or (z>0).sum()!=1 or margin<.90:return 'stop',margin
        return OPS[int(z.argmax())],margin
