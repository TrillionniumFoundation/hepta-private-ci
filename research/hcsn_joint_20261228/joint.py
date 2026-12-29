"""Joint packed full-width channels. Mutable state contains Q40 rows and one undo per source."""
from pathlib import Path
import json
import numpy as np
from research.hcsn_route_20261228.fusion import (
    Shared,PROTECTED,ROWS,original,require,digest,Q24,bank,v1,v2,read_parent,memory_codes,REPO)
from research.hcsn_motion_20261228.kernel import boundary
from tools.hcsn.retain_20261228.field import Accumulator,ENC,EMPTY,Q,symbols,merge

LIVE = np.arange(384,432)
INACTIVE = np.r_[PROTECTED,LIVE]
FPIN = 'b9c135c37865f4089fd5915b4e677d871b7910d72b87004faaae20624f7abbbb'
LANES = (np.arange(16)//2)%4
SIGNS = (1-2*(np.arange(16)%2)).astype('<f4')


class WideOuter(Accumulator):
    def __init__(self,destination):
        original.pinned(REPO/'tools/hcsn/retain_20261228/accumulate.hepta',FPIN)
        super().__init__(destination)

    def __call__(self,key,diff,field):
        d = len(key)
        require(d in (1024,2048,2560),'width')
        for x,shape,limit in [(key,(d,),1<<31),(diff,(4,),2),(field,(4,d),1<<40)]:
            require(x.dtype=='<i8' and x.shape==shape and x.flags.c_contiguous and
                    np.all((x>=-limit)&(x<=limit)) and x.nbytes<=1<<20,'outer input')
        require(field.flags.writeable and not np.shares_memory(key,field)
                and not np.shares_memory(diff,field),'outer layout')
        expected = field+diff[:,None]*key
        status = self.fn(key.ctypes.data,key.nbytes,diff.ctypes.data,diff.nbytes,
                         field.ctypes.data,field.nbytes)
        require(status==0 and np.array_equal(field,expected),'native Q40')
        self.calls += 1


def setup_gain(d):
    j = np.arange(d)
    mask = ~np.isin(j,INACTIVE)
    gains = np.zeros((4,d),dtype='<f4')
    for lane in range(4):
        for speed,scale in enumerate((.9,.1)):
            ok = mask&((j//2)%4==lane)&((j%16)//8==speed)
            require(np.array_equal(ok[::2],ok[1::2]) and ok.any(),'orphan row')
            gains[lane,ok] = (1-2*(j[ok]%2))*scale/(original.CONTRAST*int(ok.sum()))
    return gains


def encode_control(x):
    require(x.ndim==2 and x.shape[1]==32 and np.isfinite(x).all() and
            np.all(abs(x)<=1) and np.max(abs(np.sum(x.astype(float)**2,axis=1)-16))<1.e-5,
            'original event features')
    return np.rint(x.astype(float)*Q24).astype('<i8')


class Joint:
    def __init__(self,size,models,drives,patch,core):
        self.core = core
        self.source = s = Shared(size,models,drives,patch)
        self.size = size
        self.d = d = s.d
        s.naive = ()
        self.unit = np.sqrt(d/6.)
        self.keys = v2.basis(d,885,80)
        self.ctrl = v2.basis(d,965,32)
        self.keys40 = np.ascontiguousarray(np.rint((.4*Q/self.unit)*self.keys.T),dtype='<i8')
        require(997<=d and not set(LIVE)&set(PROTECTED),'layout')
        self.gain = setup_gain(d)
        self.legacy = s.old_codes
        self.w,self.t = [np.multiply(a,np.float32(np.sqrt(1.5))) for a in s.weights]
        s.weights = ()
        self.bias = s.bias
        self.w[LIVE] = 0.
        # The constant BANKING coordinate has value sqrt(d/6) / sqrt(75) before normalization.
        self.t[LIVE] = (4*np.sqrt(75)/self.unit)*s.matrices[0][:,0]
        self.t.setflags(write=False)
        self.rows = np.zeros((3,4,d),dtype='<i8')
        self.history = [None]*3
        self.generation = 0
        self.versions = [0]*3
        self.inverse = np.arange(80)
        self.record = dict(width=d,base_drive=digest(self.w),time=digest(self.t),readout=digest(self.gain),
                           q40_bytes=self.rows.nbytes,control_basis=digest(self.ctrl),keys=digest(self.keys40))
        self.error_bound = np.sqrt((d+3*256)/4.)*(32/self.unit)+.5
        require(self.error_bound<127,'control residual width')
        self.max_error = 0

    def synthesize(self,bank_mask,old_motion,new_motion,ids,keys,xq):
        n = len(ids)
        require(keys.shape==(n,) and np.all((keys>=0)&(keys<80)) and ids.shape==(n,) and
                np.all((ids>=0)&(ids<733)),'addresses')
        require(xq.shape==(n,32) and xq.dtype=='<i8' and np.all((xq>=-Q24)&(xq<=Q24)),'event shape')
        stages = [bank.expanded(bank_mask),v1.feature(old_motion),v2.feature(new_motion)]
        m = self.source.memory[ids]*(2/np.sqrt(6.))
        for x,u in zip(stages,self.source.matrices[:3]):
            m += (self.unit/np.sqrt(u.shape[1])*x)@u.T
        m += self.unit*self.keys.T[keys]
        m += (self.unit/(4*Q24)*xq)@self.ctrl.T
        require(np.max(abs(np.mean(m*m,axis=1)-1.))<2.e-7,'normalized components')
        scaled = m*(Q24//8)
        # Low bit of the first 256 words carries an explicit signed quantization residual.
        fixed = np.rint(scaled).astype('<i8')
        fixed[:,:256] = 2*np.rint(scaled[:,:256]/2).astype('<i8')
        residual = xq-self.decode_projection(fixed)
        peak = int(np.max(abs(residual)))
        require(peak<=self.error_bound+1.e-6,'quantization certificate')
        self.max_error = max(self.max_error,peak)
        bits = np.unpackbits(residual.astype('i1').view('u1'),axis=1,bitorder='little')
        fixed[:,:256] |= bits
        return fixed

    def decode_projection(self,base):
        return np.rint((32/self.unit)*(base@self.ctrl)).astype('<i8')

    def decode(self,packet):
        require(packet.ndim==2 and packet.shape[1]==self.d and packet.dtype=='<i8' and
                np.all((packet>=-8*Q24)&(packet<=8*Q24)),'envelope')
        delta = np.packbits((packet[:,:256]&1).astype('u1'),axis=1,bitorder='little').view('i1')
        base = packet.copy()
        base[:,:256] &= -2
        xq = self.decode_projection(base)+delta
        require(np.all(abs(delta.astype(int))<=self.error_bound+1.e-6) and
                np.all((xq>=-Q24)&(xq<=Q24)) and
                np.max(abs(np.sum((xq.astype(float)/Q24)**2,axis=1)-16))<1.e-5,'control recovery')
        return original.normalize(base.astype('<f4')*np.float32(8/Q24)),xq

    def affine(self,x):
        return x@self.w.T+self.bias[0],x@self.t.T+self.bias[1]

    def dynamic(self,response):
        pairs = response.reshape(-1,3,2,4,2)
        gap = pairs[:,:,:,:,0]-pairs[:,:,:,:,1]
        out = (.9*gap[:,:,0]+.1*gap[:,:,1])/(2*original.CONTRAST)
        codes,margin = memory_codes(out.reshape(-1,4))
        v = symbols(original.VALUES[codes]).reshape(-1,3)
        return v,margin

    def unpack(self,pair):
        tasks = [tuple(np.ascontiguousarray(x[:,idx].reshape(len(x),-1,2)) for x in pair) for idx in ROWS]
        response = boundary(*pair)
        memory,margin = memory_codes(response@self.gain.T)
        live,gap = self.dynamic(response[:,LIVE])
        return tasks,memory,live,margin,gap

    def single_read(self,key):
        # A direct physical query using just the two known nonzero input modes for the 48 address rows.
        x = (self.unit*(self.keys[:,key]+self.source.matrices[0][:,0]/np.sqrt(75))).astype('<f4')
        base = x/np.float32(np.sqrt(1.+1.e-6))
        y = boundary((self.w[LIVE]@base+self.bias[0][LIVE])[None],
                     (self.t[LIVE]@base+self.bias[1][LIVE])[None])
        return self.dynamic(y)[0][0]

    def write(self,source,key,op,value,expected):
        require(type(source) is int and 0<=source<3 and type(key) is int and 0<=key<80,'selector')
        require(type(expected) is int and expected==self.generation,'revision')
        require((op=='put' and type(value) is int and 0<=value<16) or
                (op in ('delete','undo') and value is None),'action')
        old = int(self.single_read(key)[source])
        if op=='undo':
            item = self.history[source]
            require(item is not None and item[0]==key,'undo')
            new = item[1]
        else:
            new = EMPTY if op=='delete' else value
        require(new!=old,'unchanged')
        stage = self.rows[source].copy()
        self.core(self.keys40[key],ENC[new]-ENC[old],stage)
        wi = slice(384+16*source,400+16*source)
        before = self.w[wi].copy()
        self.w[wi] = (stage[LANES].astype(float)/Q).astype('<f4')*SIGNS[:,None]
        # Canonicalize signed zero so delete+restore reproduces exact old bytes.
        self.w[wi][self.w[wi]==0.] = 0.
        try:
            require(int(self.single_read(key)[source])==new,'read after write')
        except Exception:
            self.w[wi] = before
            raise
        self.rows[source] = stage
        self.history[source] = None if op=='undo' else (key,old)
        self.generation += 1
        self.versions[source] += 1
        return self.generation,self.versions[source],old,new
