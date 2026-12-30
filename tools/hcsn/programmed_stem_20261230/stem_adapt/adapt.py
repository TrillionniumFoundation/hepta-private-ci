"""Fixed control law with an HCSN bit-program and a second gated arithmetic projection."""
import base64,hashlib,json,math,sys,zlib
from pathlib import Path
from dataclasses import dataclass
from itertools import combinations
import numpy as np
HERE=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def check():
    if not __debug__:raise RuntimeError('enable assertions')
    for f,h in json.loads((HERE/'LOCK.json').read_bytes()).items():
        assert sha((HERE/f).read_bytes())==h
check()
sys.path.insert(0,str(HERE.parent/'stem_capacity'))
from editor import Cell,recovered
from bank import events,physical,CODES
N=20
M=128
TRIPLES=tuple(sum(1<<i for i in row) for row in combinations(range(7),3))
D,L=1024,24
K=8+len(TRIPLES)
PAIR=tuple(3<<i for i in range(6))+(5,)
MASKS=np.arange(M)
HOLD=np.array([j.bit_count() in (3,4,5) for j in range(M)])
def trigger_family(stage,pos):
    tested=(1<<max(stage-8,0))-1
    return tuple(g for g in TRIPLES if (g&tested)==pos)
def encode(v,b):
    if not -(1<<(b-1))<=int(v)<1<<(b-1):raise ValueError('signed field overflow')
    return int(v)% (1<<b)
def signed(v,b):
    return v-(1<<b) if v>>(b-1) else v

@dataclass(frozen=True)
class Program:
    weights:tuple=(0,)*7
    gain:int=0
    members:int=0
    stage:int=0
    done:bool=False
    def pack(self):
        if len(self.weights)!=7 or not 0<=self.members<128 or not 0<=self.stage<=14:raise ValueError('fields')
        word=sum(encode(x,15)<<(15*j) for j,x in enumerate(self.weights))
        word|=encode(self.gain,5)<<105
        word|=self.members<<110
        word|=self.stage<<117
        word|=int(self.done)<<121
        return np.array([int((word>>j)&1) for j in range(M)],np.int8)
    @staticmethod
    def read(bits):
        word=int.from_bytes(np.packbits(bits,bitorder='little').tobytes(),'little')
        if word>>122:raise ValueError('invalid reserved state')
        state=Program(tuple(signed((word>>(15*j))&32767,15) for j in range(7)),
                    signed((word>>105)&31,5),(word>>110)&127,(word>>117)&15,bool(word>>121))
        if not np.array_equal(bits,state.pack()):raise ValueError('state')
        return state
    def trigger(self):
        if not self.gain:return 0
        if self.done:return self.members
        v=trigger_family(self.stage,self.members)
        if not v:raise ValueError('contradictory membership')
        return v[0]
    def design(self):
        # Turn stored coefficients into the input to the calibrated source inverse.
        a=np.zeros(K)
        a[:7]=np.array(self.weights)*129/127
        a[7]=-2*sum(self.weights)/127
        if self.gain:a[8+TRIPLES.index(self.trigger())]=self.gain*129/128
        return a
    def next_mask(self):
        if self.done:return None
        if self.stage<7:return PAIR[self.stage]
        if self.stage==7:return 127
        return 127^(1<<(self.stage-8))
    def certain(self):
        if self.done:return np.ones(M,bool)
        if self.stage<8:
            short=np.array([j.bit_count()<=2 for j in range(M)])
            if self.stage==7:return short
            feasible=MASKS<(1<<(self.stage+1))
            balance=np.array([(-1)**i for i in range(7)])
            return short&feasible&(((CODES+1)@balance)==0)
        possible=np.asarray(trigger_family(self.stage,self.members))
        match=(MASKS[:,None]&possible[None,:])==possible
        return np.all(match,axis=1)|~np.any(match,axis=1)
    def revise(self,mask,estimate,reply):
        if self.done or self.next_mask()!=mask:raise ValueError('stale or out of sequence')
        if type(reply)!=int:raise ValueError('integer response required')
        error=reply-estimate
        s=self.stage
        w=list(self.weights)
        g=self.gain
        p=self.members
        done=False
        if s<6:
            # The right endpoint of this edge has not appeared in earlier equations.
            w[s+1]+=error
        elif s==6:
            # The alternating path mode leaves all old path sums invariant.
            if error%2:raise ValueError('nonintegral cycle')
            w=[v+(error//2)*(-1)**i for i,v in enumerate(w)]
            if max(map(abs,w))>4096:raise ValueError('coefficient range')
        elif s==7:
            if abs(error)>8:raise ValueError('interaction range')
            g=error
            done=(g==0)
        else:
            observed=error+(g if (mask&self.trigger())==self.trigger() else 0)
            if observed not in (0,g):raise ValueError('inconsistent complement')
            if observed==0:p|=1<<(s-8)
            possibilities=trigger_family(s+1,p)
            if not possibilities:raise ValueError('no consistent triple')
            if len(possibilities)==1:
                done=True
                p=possibilities[0]
        after=Program(tuple(w),g,p,s+1,done)
        after.pack()
        return after

def readout_layout(fp=np.float32):
    k=N*K
    A=np.zeros((k,27),dtype=fp)
    A[np.arange(k),np.arange(k)//K]=.8*math.sqrt(1/D+1e-6)
    P=np.zeros((K,7))
    P[:7]=np.eye(7)
    for i,t in enumerate(TRIPLES):P[i+8]=[(t>>r)&1 for r in range(7)]
    H=np.zeros_like(A)
    H[:,20:27]=np.tile(P,(N,1))*math.log(128)*math.sqrt(7/D+1e-6)
    h=np.tile(np.r_[np.zeros(8),np.full(len(TRIPLES),-2*math.log(128))],N).astype(fp)
    time=np.full(k,math.log(.30/.65),fp)
    return A,H,h,time,fp(1/math.sqrt(L))

class Response:
    def __init__(self):
        self.layout=readout_layout()
        self.x,self.q=events(N)
        B,G,s=physical(self.layout,D,self.x,self.q)
        self.scale=s
        self.f32=np.repeat(B[:,None,:],1,axis=1)*G[None,:,:]
        self.f64=(physical(readout_layout(np.float64),D,self.x,self.q,np.float64))
        # Condition the inverse on the actual axes; these values contain no answers.
        U=B[:,::K]
        assert np.array_equal(B,np.repeat(U,K,axis=1))
        self.A=np.linalg.inv(U.astype(float))/float(s)
    def weights(self,programs):
        return (self.A@np.stack([p.design() for p in programs])).astype('<f4')
    def raw(self,W):
        return self.scale*(self.f32@W.ravel())
    def physical_single(self,W,i,j):
        b,g,s=physical(self.layout,D,self.x[i:i+1],self.q[j:j+1])
        return float(s*((b[0]*g[0])@W.ravel()))
    def reference(self,W):
        b,g,s=self.f64
        return np.stack([s*((row*g)@W.astype(float).ravel()) for row in b])

class Learner:
    """No training data, teacher, target matrix or table of answers in the update path."""
    def __init__(self):
        self.mem=Cell(2560)
        # Erase the prior parity code through the existing column-verified protocol.
        for i in range(N):
            for j in range(M):self.mem.write(i,j,-1)
        self.mem._edits.clear()
        self.res=Response()
        self.W=self.res.weights(self.programs())
        self._ops=[]
        self._counter=0
    def bits(self):
        v=recovered(self.mem._axes,self.mem._W)
        if not np.isfinite(v).all() or abs(v).min()<=.9:raise ValueError('ambiguous program readback')
        return (v>0).astype(np.int8)
    def programs(self):return tuple(Program.read(b) for b in self.bits())
    def current(self,i):
        if type(i)!=int or not 0<=i<N:raise ValueError('bad source')
        return Program.read(self.bits()[i])
    def next_probe(self,i):return self.current(i).next_mask()
    def read(self,i,mask,provisional=False):
        if type(mask)!=int or not 0<=mask<M:raise ValueError('bad query')
        if not self.current(i).certain()[mask] and not provisional:return None
        return round(self.res.physical_single(self.W,i,mask))
    def fingerprint(self):return sha(self.mem._W.tobytes()+self.W.tobytes())
    def observe(self,i,mask,reply):
        if type(mask)!=int or not 0<=mask<M:raise ValueError('query')
        state=self.current(i)
        estimate=round(self.res.physical_single(self.W,i,mask))
        revised=state.revise(mask,estimate,reply)
        before=state.pack()
        after=revised.pack()
        receipts=[]
        try:
            for j in np.flatnonzero(before!=after):
                ticket=self.mem.write(i,int(j),int(after[j])*2-1)
                if ticket is None:raise RuntimeError('write did not take effect')
                receipts.append(ticket)
            got=self.programs()
            if got[i]!=revised:raise RuntimeError('read after write')
            fresh=self.res.weights(got)
            if round(self.res.physical_single(fresh,i,mask))!=reply:
                raise ArithmeticError('reply failed round-trip')
        except Exception:
            for ticket in reversed(receipts):self.mem.undo(ticket)
            raise
        nchanged=int(np.count_nonzero(self.W!=fresh))
        self.W=fresh
        self._counter+=1
        self._ops.append((self._counter,receipts))
        return self._counter,reply-estimate,len(receipts),nchanged
    def undo(self,ticket):
        if not self._ops or type(ticket)!=int or ticket!=self._ops[-1][0]:raise ValueError('not latest')
        for r in reversed(self._ops.pop()[1]):self.mem.undo(r)
        self.W=self.res.weights(self.programs())
    def export(self):
        buf=self.mem._W.tobytes()
        return dict(bit_weights_z=base64.b64encode(zlib.compress(buf,9)).decode(),
                    program_sha256=sha(buf),combined=self.fingerprint())
    @classmethod
    def restore(cls,entry):
        obj=cls()
        raw=zlib.decompress(base64.b64decode(entry['bit_weights_z'],validate=True))
        assert sha(raw)==entry['program_sha256'] and len(raw)==N*M*4
        obj.mem._W[:]=np.frombuffer(raw,'<f4').reshape(N,M)
        obj.W=obj.res.weights(obj.programs())
        assert obj.fingerprint()==entry['combined']
        return obj
