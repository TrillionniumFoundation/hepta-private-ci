"""Full-state spectral consumer for three pinned versions. No claim of F32 bit identity."""
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np
from scipy.fft import dct, idct

from ..renewal_evidence_20261228.program import AMPLITUDE, CONTRAST
from ..renewal_evidence_20261228.runtime import FAMILIES, linear, scan
from ..renewal_evidence_20261228.spectral import columns
from ..projection40_20261228.encoder import Q, heads
from ..internal_edit_20261228.infer import ALPHABET, levels

RESEARCH = Path(__file__).resolve().parents[3]/"research"
PINS = {r["size"]:r for r in map(json.loads,
        (RESEARCH/"hcsn_internal_edit_20261228/build.jsonl").read_text().splitlines())}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def installed(root, size, parent):
    """Read the four installed rows. No target table is read."""
    pin = PINS[size]
    payload = (root/"body.json").read_bytes()
    need(sha256(payload).hexdigest()==pin["manifest"] and parent==pin["parent"],"drive pins")
    m = json.loads(payload)
    need(m["parent"]==parent and m["preset"]==size and len(m["vocabulary"])==733,
         "parent, size or vocabulary")
    f = np.load(root/"factors.npy",allow_pickle=False)
    need(f.dtype==np.float32 and f.shape==(4,m["width"]) and np.isfinite(f).all()
         and digest(f)==m["factors_sha256"]==pin["factors"],"drive factor")
    return m,f


def prepare(size, model, root=None):
    """Materialize the first updated drive from physical parent plus four rows."""
    need(size in PINS and model.identity==PINS[size]["parent"] and model.size==size,"wrong base")
    f = None
    drive = model.weight("blocks.0.drive.weight")
    if root is not None:
        m,f = installed(root/size,size,model.identity)
        rec = m["edited"][0]
        need(rec["block"]=="blocks.0.drive.weight" and digest(drive)==rec["pre"],"first drive")
        rows = np.arange(model.cfg.width)
        drive = drive+f[(rows//2)%4]*(1-2*(rows%2)).astype("<f4")[:,None]
        need(digest(drive)==rec["post"],"physical edit")
    return Engine(model,drive,f)


def permutations(d,j):
    k = np.arange(d)
    inbound = np.stack([k-31*j-3, d-1-k+11*j, k-23*j-9])%d
    outbound = np.stack([k+17*j+1, k+29*j+5, k+37*j+7])%d
    return inbound.astype(np.int32).ravel(),(outbound+np.arange(3)[:,None]*d).astype(np.int32).ravel()


def permuted(x, indices):
    d = x.shape[-1]
    shape = x.shape[:-1]+(3,d)
    source = np.take(x,indices[0],axis=-1).reshape(shape)
    synthesized = idct(source,type=2,norm="ortho",workers=1)
    planes = synthesized.reshape(x.shape[:-1]+(3*d,))
    return np.take(planes,indices[1],axis=-1).reshape(shape)


def dct_modes(d,keys):
    need(type(keys) is np.ndarray and keys.ndim==1 and keys.dtype.kind in "iu"
         and keys.size>0 and int(keys.min())>=0 and int(keys.max())<d-40,"invalid mode")
    r = np.arange(d,dtype=np.int64)[None,:]
    k = (keys.astype(np.int64)+40)[:,None]
    a = np.cos((math.pi/d)*(r+.5)*k)*math.sqrt(2./d)
    a[((2*r+1)*k)%(2*d)==d] = 0.
    return (a*(math.sqrt(12*d)/8)).astype("<f4")


class Engine:
    """Retain low-width physical interfaces, spectral structure and recurrent states."""
    def __init__(self,model,drive,fields):
        self.parent = model.identity
        self.cfg = cfg = model.cfg
        d = cfg.width
        self.fields = fields
        self.profile = "event-physical+signed-spectrum-v1"
        self.identity = sha256((self.profile+self.parent+digest(drive)).encode()).hexdigest()
        self.embedding = model.pair("input_projection")
        need(not self.embedding[1].any(),"nonzero input bias")
        self.readouts = {k:model.pair("heads."+k) for k in FAMILIES}
        a = self.embedding[0].astype(float)
        self.folded = {}
        self.bias = {}
        for name in ("drive","time","gate"):
            key = "blocks.0."+name
            w = drive if name=="drive" else model.weight(key+".weight")
            self.folded[name] = w.astype(float)@a
            self.bias[name] = model.weight(key+".bias")
        self._constants()

    def _constants(self):
        cfg = self.cfg
        d = cfg.width
        k = np.arange(d)
        self.sign = (1-2*(k%2)).astype("<f4")
        self.lanes = ((k//2)%4).astype(np.int32)
        self.orders = tuple(permutations(d,j) for j in range(cfg.layers))
        c = columns(d)
        self.forward_map = (c[:,:8].T*(4/math.sqrt(d))).astype("<f4")
        factor = math.sqrt(d)/8/(math.sqrt(cfg.layers)*(d//16)*CONTRAST)
        self.carry = (c[:,32:40]*factor).astype("<f4")
        self.read = (np.eye(4)[:,self.lanes]*self.sign*np.where(k%16<8,.9,.1)
                     /(2*CONTRAST*(d//16))).astype("<f4")
        self.port40 = tuple((v/Q).astype("<f4") for v in heads([1.]*4))
        self.feature_projection = (c.T*(8/math.sqrt(d))).astype("<f4")

    def fields_only_bytes(self):
        def size(v):
            if isinstance(v,np.ndarray):
                return v.nbytes
            if isinstance(v,dict):
                return sum(map(size,v.values()))
            if isinstance(v,tuple):
                return sum(map(size,v))
            return 0
        return size(vars(self))

    def folded_first(self,x,rms):
        q = x.astype(float)
        return tuple((linear(q,self.folded[k],0.)/rms+self.bias[k]).astype("<f4")
                     for k in ("drive","time","gate"))

    def affines(self,z,j):
        planes = permuted(z,self.orders[j])
        p = linear(z,self.forward_map,0.)
        drive = .02*planes[...,0,:]+AMPLITUDE*self.sign*np.take(p,self.lanes,axis=-1)
        if j==0 and self.fields is not None:
            drive += self.sign*np.take(linear(z,self.fields,0.),self.lanes,axis=-1)
        clock = .02*planes[...,1,:]+4*np.take(p,self.lanes+4,axis=-1)+self.bias["time"]
        return drive,clock,.025*planes[...,2,:]

    def out(self,mixed):
        v = mixed.reshape(*mixed.shape[:-1],self.cfg.width//16,8,2)
        channels = (v[...,0]-v[...,1]).sum(axis=-2)
        return .001*dct(mixed,type=2,norm="ortho",workers=1)+linear(channels,self.carry,0.)

    def input_hidden(self,x,keys):
        need(x.ndim==3 and x.dtype==np.float32 and x.shape[-1]==32 and min(x.shape)>0
             and (abs(x)<=1).all(),"invalid event tensor")
        h = linear(x,*self.embedding)
        if keys is not None:
            modes = dct_modes(self.cfg.width,keys)
            need(x.shape[:2]==(len(modes),1),"single tick per address")
            h += modes[:,None]
        return h

    def projected(self,h):
        f = linear(h,self.feature_projection,0.)
        y = linear(f,*self.port40)
        return {k:y[...,4*i:4*i+4] for i,k in enumerate(FAMILIES)}

    def forward(self,x,states=None,keys=None):
        if states is not None:
            need(len(states)==self.cfg.layers,"wrong layer count")
        h = self.input_hidden(x,keys)
        end = []
        for j in range(self.cfg.layers):
            rms = np.sqrt(np.mean(h*h,axis=-1,keepdims=True)+self.cfg.rms_eps)
            if j==0 and keys is None:
                drive,clock,gate = self.folded_first(x,rms)
            else:
                drive,clock,gate = self.affines(h/rms,j)
            z,state = scan(drive,clock,None if states is None else states[j])
            end.append(state)
            h += self.cfg.effective_residual_scale*self.out(z/(1+np.exp(-gate)))
        y = {k:linear(h,*self.readouts[k]) for k in FAMILIES}
        need(all(np.isfinite(v).all() for v in [h,*y.values()]),"nonfinite")
        return h,y,end

    def probe(self,keys):
        x = np.zeros((len(keys),1,32),dtype="<f4")
        x[:,:,4:8] = 1
        h = self.input_hidden(x,keys)
        z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+self.cfg.rms_eps)
        d,t,_ = self.affines(z,0)
        y = scan(d,t)[0][:,0]@self.read.T
        need(np.isfinite(y).all(),"address response")
        return y,ALPHABET[np.argmin(abs(y[:,:,None]-levels()),axis=2)],self.read
