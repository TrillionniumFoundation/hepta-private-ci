"""Single-token compiled path. The index addresses physical drive rows only."""
from hashlib import sha256
import json
import math
from time import perf_counter as now
import numpy as np

from ..standalone_20261228.hcsn import renewal
from ..multihop_20261229.facts import START,USED,check,codes
from ..multihop_20261229.physical import destination,CLOCK,POSITIVE,GAIN
from .extract import F,columns,stable,sha


def pack(positive):
    b=np.packbits(positive,axis=-1,bitorder='little')
    return np.ascontiguousarray(np.pad(b,((0,0),(0,8-b.shape[1])))).view('<u8')[:,0]


def addresses(q):
    check(len(q)>0,'nonempty queries')
    x=np.zeros((len(q),USED),F)
    pairs=np.zeros((len(q),5),dtype='<u8')
    for i,(s,rel) in enumerate(q):
        check(type(s) is int and 0<s<2**32 and 1<=len(rel)<=4 and
              all(type(p) is int and 0<p<65536 for p in rel),'bounded Q/P inputs')
        pairs[i,0]=s
        pairs[i,1:1+len(rel)]=rel
    x[:,0]=np.sqrt(512.)
    x[:,1:65]=codes(pairs[:,1:].ravel(),16).reshape(len(q),64)
    x[:,START:START+32]=codes(pairs[:,0],32)
    return x


def decode(h,q):
    a=h[:,START+32:].reshape(len(q),4,32)
    good=np.isfinite(a).all(2)&(np.max(abs(abs(a)-1),axis=2)<=.03)
    vals=pack(a.reshape(-1,32)>0).reshape(len(q),4)
    n=np.cumprod(good&(vals!=0),axis=1).sum(1)
    return [tuple(map(int,row[:min(len(r),k)])) for row,k,(_,r) in zip(vals,n,q,strict=True)]


def get_cache(path):
    with np.load(path,allow_pickle=False) as data:
        info=json.loads(data['metadata'].tobytes())
        x=data['weights']
        check(sha(x.data)==info['weights_sha256'],'temporary payload')
        return info,x,data['heads'],data['bias']


class Kernel:
    def __init__(self,meta,rows):
        self.d=meta['width']
        self.l=meta['layers']
        self.n=meta['keys']
        self.rows=rows
        self.layers=meta['per_layer']
        check(rows.shape==(4*self.n,82) and rows.dtype==np.dtype(F),'active fields')
        self.cols=[columns(g) for g in range(4)]
        self.scale=np.float32(self.l**-.5)
        self.saturated,self.state=stable()
        self.signatures=[]
        self.permutation=[]
        self.locations=np.empty((self.l,2),dtype=np.int32)
        j0=0
        for j,g,n,*_,digest in self.layers:
            block=rows[j0:j0+n]
            self.locations[j]=j0,j0+n
            check(sha(block.tobytes())==digest,'wrong physical slice')
            expected=np.float32(GAIN*math.sqrt((608+32*g)/self.d+1e-6))
            weight=np.float32(2*math.sqrt(self.l)/POSITIVE)
            check(np.all(abs(block[:,:48])==expected) and np.all(block[:,48]==-47*GAIN) and
                  np.all(block[:,49]==CLOCK) and np.all(abs(block[:,50:])==weight),'unsupported edit')
            j0+=n
        check(j0==len(rows),'slice coverage')
        for g in range(4):
            segment=rows[g*self.n:(g+1)*self.n]
            sig=pack(segment[:,:48]>0)
            order=np.argsort(sig)
            sorted_sig=sig[order]
            check(np.all(sorted_sig[1:]>sorted_sig[:-1]) and np.all(sorted_sig>>32) and
                  np.all(sorted_sig&0xffffffff),'nonunique or reserved key')
            self.signatures.append(sorted_sig)
            self.permutation.append(order.astype(np.int32)+g*self.n)
        check(self.signatures[0].size==self.n and all(np.array_equal(self.signatures[0],s)
              for s in self.signatures[1:]),'stages address different keys')
        self.rows.flags.writeable=False
        self.index_bytes=sum(v.nbytes for v in self.signatures+self.permutation)+self.locations.nbytes

    def run(self,q,trace=False):
        # Sign codes are built from the live hidden coordinates. No value IDs or
        # table of object IDs are stored. Read the physical numerical row on a hit.
        h=addresses(q)
        hits=[]
        for g in range(4):
            x=h[:,self.cols[g]].T
            sig=pack(x.T>0)
            keys=self.signatures[g]
            at=keys.searchsorted(sig)
            ok=np.flatnonzero(keys[np.minimum(at,self.n-1)]==sig)
            which=self.permutation[g][at[ok]]
            if len(ok):
                w=self.rows[which]
                rms=np.sqrt(np.sum(h[ok]**2,axis=1,keepdims=True)/self.d+1e-6)
                z=x.T[ok]/rms
                drive=(z*w[:,:48]).sum(axis=1)+w[:,48]
                value,state=renewal(drive[:,None,None],w[:,49,None,None])
                check(np.all(drive>20) and np.all(value==self.saturated[1]) and
                      np.all(state[:,:,0]==self.state[:,1,None]),'candidate outside calibration')
                h[ok,destination(g)]+=self.scale*((value[:,0]*.5)*w[:,50:])
            if trace:
                hits.append((ok,which))
        if trace:
            return h,hits
        return decode(h,q)

    def scan(self,q,perturb=None,strict=True):
        # Independent exhaustive path. Every stored row participates even on a miss.
        h=addresses(q)
        stamps=sha256()
        counts=[]
        work=0.
        extremes=[]
        for j,g,n,*_ in self.layers:
            i0,i1=self.locations[j]
            f=self.rows[i0:i1]
            pos=0
            max_low=-np.inf
            min_high=np.inf
            max_value=0.
            for i in range(0,len(q),256):
                section=h[i:i+256]
                state=np.broadcast_to(self.state[:,0,None,None],(2,len(section),self.d)).copy()
                if n:
                    t=now()
                    rms=np.sqrt((section**2).sum(axis=1,keepdims=True)/self.d+1e-6)
                    z=section[:,self.cols[g]]/rms
                    drive=z@f[:,:48].T+f[:,48]
                    clock=f[:,49]
                    if perturb is not None:
                        clock=clock+np.float32(perturb)
                    v,terminal=renewal(drive[:,None],clock[None,None])
                    section[:,destination(g)]+=self.scale*((v[:,0]*.5)@f[:,50:])
                    work+=now()-t
                    state[:,:,:n]=terminal
                    active=drive>0
                    pos+=int(active.sum())
                    if np.any(active):
                        min_high=min(min_high,float(drive[active].min()))
                    if not np.all(active):
                        max_low=max(max_low,float(drive[~active].max()))
                        max_value=max(max_value,float(abs(v[:,0][~active]).max()))
                    if strict:
                        check(np.array_equal(v[:,0],self.saturated[active.astype(np.int8)]),
                              'non-saturated response')
                        check(min_high>20 and max_low<-20,'drive gap')
                stamps.update(state.data)
            counts.append(pos)
            extremes.append([max_low if np.isfinite(max_low) else None,
                             min_high if np.isfinite(min_high) else None,max_value])
        return h,dict(active_per_layer=counts,layer_extremes=extremes,seconds=work,
                      state=stamps.hexdigest())

    def structured_check(self,q,heads,bias,expected):
        h,hits=self.run(q,trace=True)
        scan,metrics=self.scan(q)
        check(scan.tobytes()==h.tobytes(),'indexed hidden mismatch')
        full=np.pad(h,((0,0),(0,self.d-USED)))
        hd=sha256()
        for w,b in zip(heads,bias,strict=True):
            hd.update((full@w.T+b).data)
        metrics['heads']=hd.hexdigest()
        metrics['hidden']=sha(full.data)
        metrics['matches']={k:metrics[k]==expected[k] for k in ('heads','hidden','state')}
        check(metrics['matches']['hidden'] and metrics['matches']['state'],'physical mismatch')
        routed=[]
        for j,g,n,*_ in self.layers:
            _,idx=hits[g]
            a,b=self.locations[j]
            routed.append(int(np.count_nonzero((idx>=a)&(idx<b))))
        check(routed==metrics['active_per_layer'],'wrong layer selection')
        metrics['max_readout_bit_error']=float(np.max(np.abs(abs(h[:,START+32:])-
                                                          (h[:,START+32:]!=0))))
        metrics['value_rows_visited']=sum(routed)
        return metrics
