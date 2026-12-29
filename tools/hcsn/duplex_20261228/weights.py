"""Real shared first layer and physical inside patches, one streamed checkpoint."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from carrier import (D,SIZE,require,dig,metadata,replace,original,boundary,memory_codes,memory_reader,LEX)
from tools.hcsn.renewal_evidence_20261228.runtime import Reader
from tools.hcsn.retain_20261228.field import ENC,EMPTY,Q,merge

LIVE=np.arange(384,432)
LANE=np.arange(48)//2%4
SIGNS=(1-2*(np.arange(48)%2))[:,None]
BASE='bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae'
FIRST='90f4ce7cf15a84a7feb99c2c49090ba0fdf50dbcc486c86248890293c942cdf9'
D0,T0='blocks.0.drive.weight','blocks.0.time.weight'


def symbols(codes):
    # Independent bipolar unpack, negative 0 / neutral 2 / positive 6 in level indices.
    c=codes.reshape(-1,3,4)
    blank=(c==2).all(axis=2)
    legal=blank|((c==0)|(c==6)).all(axis=2)
    values=np.where(blank,16,(c==6)@np.array([1,2,4,8]))
    return np.where(legal,values,-1)


class Model(Reader):
    def __init__(self,args):
        super().__init__(args.models/SIZE)
        self.args=args
        require(self.identity==BASE,'manifest')
        self.registry=metadata(args.interior)
        self.current=None

    def weight(self,k):
        if k in (D0,T0) and self.current is not None:
            self.used.add(k)
            return self.current.w if k==D0 else self.current.t
        if k==D0:
            w=np.load(self.args.installed/SIZE/'drive_00.npy',allow_pickle=False)
            require(w.shape==(D,D) and w.dtype=='<f4' and dig(w)==FIRST,'first layer')
            self.used.add(k)
        else:
            w=super().weight(k)
        if k in self.registry['patches']:
            replace(w,self.registry['patches'][k],self.args.patch/(k+'.f32'))
        return w

    def full_hash(self):
        acc=sha256()
        self.used.clear()
        for k in self.tensors:
            acc.update(self.weight(k).data)
        require(len(self.used)==208,'full weights')
        if self.current is None:
            require(acc.hexdigest()==self.registry['edited'],'parent hash')
        return acc.hexdigest()


class Bank:
    def __init__(self,m,c,core):
        require(m.current is None,'started from wrong revision')
        self.core=core
        self.w,self.b=m.pair('blocks.0.drive')
        self.t,self.tb=m.pair('blocks.0.time')
        self.keys=k=c[:,885:965].copy()
        self.keys40=np.rint(.4*Q/32*k.T).astype('<i8',order='C')
        self.state=np.zeros((3,4,D),dtype='<i8')
        self.origin=self.w[LIVE].astype(float)
        self.initial_t=self.t[LIVE].astype(float)
        self.base=self.origin-(self.origin@k)@k.T
        self.t[LIVE]=self.initial_t+(4./32-self.initial_t@k)@k.T
        self.w[LIVE]=self.base
        self.t.setflags(write=False)
        self.gain=memory_reader(D,False)[0]
        self.undo=[None]*3
        self.version=0
        self.counter=[0]*3
        self.projected=original.normalize((32*k.T).astype('<f4'))
        self.c=c
        m.current=self

    def physical(self,inputs,legacy=False):
        idx=slice(None) if legacy else slice(384,432)
        out=boundary(inputs@self.w[idx].T+self.b[idx],inputs@self.t[idx].T+self.tb[idx])
        if legacy:
            return memory_codes(out@self.gain.T)
        y=out.reshape(-1,3,2,4,2)
        diff=y[:,:,:,:,0]-y[:,:,:,:,1]
        score=(.9*diff[:,:,0]+.1*diff[:,:,1])/(2*original.CONTRAST)
        codes,gap=memory_codes(score.reshape(-1,4))
        return symbols(codes),gap

    def read(self,keys):
        return self.physical(self.projected[keys])

    def expanded(self,who,stage):
        j=slice(16*who,16*(who+1))
        return (self.base[j]+SIGNS[j]*stage[LANE[j]].astype(float)/Q).astype('<f4')

    def write(self,who,key,action,value,rev):
        require(type(who)==int and 0<=who<3 and type(key)==int and 0<=key<80,'selector')
        require(type(rev)==int and rev==self.version,'revision')
        require((action=='put' and type(value)==int and 0<=value<16) or
                (action in ('delete','undo') and value is None),'action')
        prior=int(self.read([key])[0][0,who])
        require(0<=prior<=16,'corrupt source')
        if action=='undo':
            item=self.undo[who]
            require(item is not None and key==item[0],'undo')
            new=item[1]
        else:
            new=value if action=='put' else EMPTY
        require(new!=prior,'no transition')
        candidate=self.state[who].copy()
        self.core(self.keys40[key],ENC[new]-ENC[prior],candidate)
        idx=slice(384+16*who,400+16*who)
        backup=self.w[idx].copy()
        self.w[idx]=self.expanded(who,candidate)
        try:
            require(self.read([key])[0][0,who]==new,'readback')
        except Exception:
            self.w[idx]=backup
            raise
        self.state[who]=candidate
        self.undo[who]=None if action=='undo' else (key,prior)
        self.version+=1
        self.counter[who]+=1
        return self.version,self.counter[who],prior,new

    def bind(self):
        return dict(weight=dig(self.w),time=dig(self.t),integers=dig(self.state),
                    rows=dig(self.w[LIVE]),revision=self.version)

    def save(self,folder):
        raw=b''.join(a.tobytes() for a in (self.state,self.w[LIVE],self.t[LIVE]))
        p=folder/f'{self.version}.bin'
        with p.open('xb') as fp:
            fp.write(raw)
        require(p.read_bytes()==raw,'snapshot mismatch')
        return dict(bytes=len(raw),sha256=sha256(raw).hexdigest(),**self.bind())

    def restore_readonly(self,p,row):
        raw=p.read_bytes()
        require(len(raw)==row['bytes'] and sha256(raw).hexdigest()==row['sha256'],'snapshot')
        stage=np.frombuffer(raw,dtype='<i8',count=12*D).reshape(3,4,D)
        matrix=np.frombuffer(raw,dtype='<f4',offset=12*D*8).reshape(2,48,D)
        check=np.vstack([self.expanded(i,stage[i]) for i in range(3)])
        require(dig(matrix[0])==dig(check)==row['rows'] and dig(stage)==row['integers']
                and dig(matrix[1])==dig(self.t[LIVE]),'snapshot algebra')
        self.state[:]=stage
        self.w[LIVE]=matrix[0]
        self.version=row['revision']
        self.undo=[None]*3
        self.core=None
        require(all(row[k]==v for k,v in self.bind().items()),'snapshot binding')

    def statistics(self):
        delta=self.w[LIVE].astype(float)-self.origin
        clock=self.t[LIVE].astype(float)-self.initial_t
        source=self.state.reshape(12,D)
        solved=np.vstack([self.expanded(i,self.state[i]) for i in range(3)])
        require(dig(self.w[LIVE])==dig(solved),'bank reconstruction')
        unchanged=np.r_[0:773,773:848]
        return dict(drive_changed=int(np.count_nonzero(delta)),time_changed=int(np.count_nonzero(clock)),
                    direct_projection=max(float(abs(z@self.c[:,unchanged]).max()) for z in (delta,clock)),
                    drive_difference=float(abs(delta).max()),time_difference=float(abs(clock).max()))
