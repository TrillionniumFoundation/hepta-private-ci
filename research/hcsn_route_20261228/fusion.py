"""A single simultaneous width-D first-layer projection. No dataset labels or model writes."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
import numpy as np

from tools.hcsn.standalone_20261228 import hcsn as original
from research.hcsn_intent_check_20261228 import field_check as bank
from research.hcsn_motion_20261228 import motion as v1
from research.hcsn_motion2_20261228 import motion2 as v2
from research.hcsn_motion_20261228.kernel import boundary,compute29,Q

require = v2.require
digest = v2.digest
SIZES = v2.DIMS
LEX = '48539ae538f449a3148e0e87f0bf499ddb2dee37a776b8b35eb9b238a2e4d53a'
Q24 = 1<<24
VERSION = 1
REPO = Path(original.__file__).resolve().parents[3]
BANK_PATH = REPO/'tools/hcsn/intent77_20261228'
HISTORY = REPO/'research/hcsn_intent77_20261228'
BANK_DIGEST = '39bb90c22f492cebbeb1739e70aad29f3c3566f96fd6e8f7e035d5f4987ff33c'
EPS = 1.e-6
MODES = [(773,75),(848,13),(861,24)]
SHAPES = [77,6,6]


def paired_rows(n,offset):
    idx = np.arange(n)
    return (offset+16*(idx//4)+2*(idx%4))[:,None]+[0,1]


ROWS = tuple(paired_rows(n,o).ravel() for n,o in zip(SHAPES,[0,320,352]))
PROTECTED = np.concatenate(ROWS)


def memory_reader(d,exclude=True):
    ix = np.arange(d)
    valid = np.ones(d,dtype=bool)
    if exclude:
        valid[PROTECTED] = False
    gain = np.zeros((4,d),dtype='<f4')
    counts = []
    for lane in range(4):
        for j,weight in enumerate([.9,.1]):
            live = valid&((ix//2)%4==lane)&((ix%16)//8==j)
            pairs = int(live[::2].sum())
            require(np.array_equal(live[::2],live[1::2]) and pairs>0,'paired memory lanes')
            counts.append(pairs)
            gain[lane,live] = (1-2*(ix[live]%2))*weight/(2*original.CONTRAST*pairs)
    return gain,counts


def memory_codes(score):
    distance = abs(score[:,:,None]-original.levels())
    chosen = distance.argmin(axis=2)
    top2 = np.partition(distance,1,axis=2)
    return chosen.astype('u1'),float(np.min(top2[:,:,1]-top2[:,:,0]))


def read_parent(size,models,drives):
    model = original.Model(models,drives,size,'base')
    d = SIZES[size]
    drive = model.tensor('blocks.0.drive.weight')
    time = model.tensor('blocks.0.time.weight')
    path = drives/size
    _,body,factor = original.PINS[size]
    book = json.loads(original.pinned(path/'body.json',body))
    original.pinned(path/'factors.npy',factor)
    plus = np.load(path/'factors.npy',allow_pickle=False)
    require(plus.shape==(4,d) and digest(plus)==book['factors_sha256'],'parent factors')
    lanes = np.arange(d//2)%4
    drive[::2] += plus[lanes]
    drive[1::2] -= plus[lanes]
    pins = json.loads(original.pinned(HISTORY/'installed.json',BANK_DIGEST))[size]
    require(digest(drive)==pins['drive']['parent_tensor']==book['edited'][0]['post'] and
            digest(time)==pins['time']['parent_tensor'],'first block')
    bias = [model.tensor('blocks.0.'+k+'.bias') for k in ('drive','time')]
    return [drive,time],bias,pins


def conditional_levels(d,weights,bias,x):
    norm = original.normalize(x.astype('<f4'))
    a,b = [norm@w.T+offset for w,offset in zip(weights,bias)]
    memory = memory_reader(d,False)[0]
    return memory_codes(boundary(a,b)@memory.T)[0]


def routed_rows(legacy,subset,matrices,scale):
    # Install an orthogonal output subspace per role, all within one dense matrix.
    d = len(legacy)
    block = np.empty_like(legacy)
    for idx,data,u in zip(ROWS,subset,matrices[:3]):
        w = data.astype(float)
        block[idx] = (2*(w@u))@u.T
    live = np.flatnonzero(~np.isin(np.arange(d),PROTECTED))
    u = matrices[-1]
    for j in range(0,len(live),256):
        keep = live[j:j+256]
        block[keep] = (scale*(legacy[keep].astype(float)@u))@u.T
    return block


class Shared:
    def __init__(self,size,models,drives,patch):
        self.size = size
        d = self.d = SIZES[size]
        require(len(np.unique(PROTECTED))==178 and (PROTECTED%16<8).all(),'dedicated fast lanes')
        raw,self.bias,pins = read_parent(size,models,drives)
        self.bank = bank.Field.read(BANK_PATH)
        self.gain,counts = memory_reader(d)
        self.telemetry = dict(width=d,live_memory=d-178,lane_counts=counts,affine={})
        self.matrices = [v2.basis(d,j,n) for j,n in MODES]
        old = np.column_stack((v2.basis(d,4,4),v2.basis(d,40,733)))
        self.memory = (np.sqrt(d)/8)*(old[:,:4].sum(axis=1)[None,:]+np.sqrt(12)*old[:,4:].T)
        self.matrices.append(old)
        self.old_codes = conditional_levels(d,raw,self.bias,self.memory)
        require(digest(self.old_codes)==LEX,'original memory receipts')
        m1 = v1.edit(patch,size)[1]
        m2 = v2.edit(patch,size)[1]
        self.weights = []
        self.naive = []
        renorm = 2*np.sqrt((1+EPS)/(1+4*EPS))
        for j,k in enumerate(('drive','time')):
            data = np.fromfile(patch/size/(k+'.f32'),'<f4').reshape(154,d)
            require(digest(data)==pins[k]['after'],'bank source')
            require(np.all(self.bias[j][PROTECTED]==v2.bias(k)),'equal clock bias')
            copy = raw[j].copy()
            copy[ROWS[0]] = data
            require(digest(copy)==pins[k]['post_tensor'],'bank installation')
            copy[ROWS[1]],copy[ROWS[2]] = m1[k],m2[k]
            self.naive.append(copy)
            w = routed_rows(raw[j],[data,m1[k],m2[k]],self.matrices,renorm)
            self.weights.append(w)
            self.telemetry['affine'][k] = dict(sha256=digest(w),elements=int(w.size),
                changed=int(np.count_nonzero(w!=raw[j])),bias=digest(self.bias[j]))
        self.weights = tuple(self.weights)
        self.identity = sha256(b'ROUTE-DCT-01'+b''.join(bytes.fromhex(digest(x)) for x in
                                [*self.weights,*self.bias,self.gain,*ROWS])).hexdigest()
        self.telemetry['digest'] = self.identity
        self.telemetry['old_codes'] = digest(self.old_codes)
        for x in [*self.weights,*self.bias,self.gain,self.memory,*self.matrices,*self.naive,self.old_codes]:
            x.setflags(write=False)
        self.calls = 0

    def compile(self,bank_mask,v1_code,v2_code,ids):
        inputs = [bank.expanded(bank_mask),v1.feature(v1_code),v2.feature(v2_code)]
        require(np.all((ids>=0)&(ids<733)) and ids.ndim==1,'memory address')
        h = self.memory[ids].copy()
        for x,u in zip(inputs,self.matrices[:3]):
            require(x.shape==(len(ids),u.shape[1]),'simultaneous batch')
            h += (.5*np.sqrt(self.d/u.shape[1])*x)@u.T
        require(np.max(abs(np.mean(h*h,axis=1)-1.))<1.e-10,'orthogonal norm')
        # x/8 <= sqrt(2560)/8 < 8. The owner can carry every input in its Q24 contract.
        fixed = np.rint(h*(Q24//8)).astype('<i8')
        require(np.max(abs(fixed))<=8*Q24,'Q24 input')
        return fixed

    def affine(self,fixed,naive=False):
        require(fixed.ndim==2 and fixed.shape[1]==self.d and fixed.dtype=='<i8' and
                len(fixed)>0 and np.all((fixed>=-8*Q24)&(fixed<=8*Q24)),'carrier')
        x = original.normalize(fixed.astype('<f4')*np.float32(8./Q24))
        weights = self.naive if naive else self.weights
        self.calls += 1
        return tuple(x@w.T+b for w,b in zip(weights,self.bias))

    def unpack(self,pair,control=False):
        outputs = []
        for idx,n in zip(ROWS,SHAPES):
            outputs.append(tuple(np.ascontiguousarray(a[:,idx].reshape(-1,n,2)) for a in pair))
        scores = boundary(*pair)@self.gain.T
        codes,margin = memory_codes(scores)
        return outputs,codes,margin


def snap(pair,role):
    d,t = pair
    if role:
        return (v1 if role==1 else v2).snap(d,t)
    a = np.rint(d.astype(float)*40)/40
    b = np.rint((t.astype(float)+2.5)/2)*2-2.5
    require(np.all(a[:,:,0]==-a[:,:,1]) and np.all(b[:,:,0]==b[:,:,1]) and
            abs(a-d).max()<=1.e-4 and abs(b-t).max()<=1.e-4 and np.max(abs(a))<=1 and
            np.all(np.isin(b,[-2.5,-.5,1.5])),'bank grid')
    return (a+0.).astype('<f4'),b.astype('<f4')
