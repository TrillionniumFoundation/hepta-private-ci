"""Compact physical columns for a 24-page one-hop cold-start HCSN bank."""
from hashlib import sha256
import math
from pathlib import Path
import numpy as np
from ..multihop_20261229.facts import D,L,START,USED,check,number,codes
from ..multihop_20261229.physical import GAIN,NORMAL,destination,block,Resident
from ..standalone_20261228.hcsn import renewal

F='<f4'
ROOT=Path(__file__).resolve().parents[3]
PARENT='d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'
WIDTH=D-1
CAP=L*WIDTH
MASK=(1<<29)-1
GAIN0=np.float32(GAIN*math.sqrt(608/D+1e-6))
DEST=destination(0)
FIELDS=np.dtype([('slot','<u2'),('subject','<u4'),('relation','<u2'),('value','<u4')])
REF_BYTES=L*32*4
FORMAT=b'HCSN-L24-1\n'
CLOCK=np.float32(24)
T=np.array([[[-24.,24.]]],F)
RESPONSE=renewal(T,np.full_like(T,CLOCK))[0][0,0]
LOW,HIGH=RESPONSE
AMP=np.float32(2*math.sqrt(L)/(float(HIGH)-float(LOW)))
FACTOR=np.float32(L**-.5)
check(AMP==np.float32(6.474559307098389),'unverified cold-start arithmetic')


def sha(raw):
    return sha256(raw).hexdigest()


def tag(space,entity):
    check(type(space) is int and 1<=space<=7,'namespace outside 1..7')
    check(type(entity) is int and 1<=entity<=MASK,'entity outside 29-bit range')
    return space<<29|entity


def pack(bits):
    raw=np.packbits(bits,axis=1,bitorder='little')
    buf=np.zeros((len(raw),8),dtype='u1')
    buf[:,:raw.shape[1]]=raw
    return buf.view('<u8')[:,0]


def signed_columns(ids,writer=None):
    # Same sign-emission contract as object.hepta. An optional native writer is
    # supplied when validating the research panel on a host with HIA.
    bits=codes(ids,32)
    native=bits*NORMAL
    check(np.all(np.where(bits>0,1090987246,3238470894)==native.view('<u4')),'native signs')
    if writer is not None:
        raw=writer.emit([int(x) for x in ids])
        check(raw.tobytes()==native.tobytes(),'native HIA mismatch')
        native=raw
    return np.sign(native)*AMP


def clocks(offset=0.,seed=None):
    check(type(offset) in (float,int) and -4<=offset<=4,'drift outside [-4,4]')
    if seed is None:
        c=np.full((L,D),CLOCK+np.float32(offset),F)
    else:
        check(offset==0 and type(seed) is int and 0<=seed<2**32,'invalid drift seed')
        c=CLOCK+np.random.default_rng(seed).uniform(-4,4,(L,D)).astype(F)
    check(np.all((c>=20)&(c<=28)) and np.all((.05+.95/(1+np.exp(-c)))==1),
          'clock not saturated')
    return c


def validate(rows):
    check(rows.dtype==FIELDS and rows.ndim==1 and len(rows)<=CAP,'row shape')
    i,s,r,v=[rows[k] for k in FIELDS.names]
    check(np.all(i<CAP) and np.all(i[1:]>i[:-1]),'slot order')
    check(np.all(s>>29) and np.all((s>>29)==(v>>29)) and np.all(s&MASK) and
          np.all(v&MASK) and np.all(r>0),'invalid fact or cross-namespace value')
    check(len(np.unique(s.astype('<u8')|(r.astype('<u8')<<32)))==len(rows),'duplicate key')


def rows_from(keys,objects):
    check(len(keys)==len(objects)<=CAP,'capacity or length')
    rows=np.empty(len(keys),FIELDS)
    for i,((s,r),v) in enumerate(zip(keys,objects,strict=True)):
        check(type(s) is type(r) is type(v) is int and 0<s<2**32 and 0<v<2**32 and
              0<r<65536,'invalid signed field')
        rows[i]=(i,s,r,v)
    validate(rows)
    return rows


class Bank:
    """Readout uses only F32 fields, sorted sign codes, and a physical row permutation."""
    def __init__(self,rows,writer=None):
        validate(rows)
        self.x=np.zeros((L,D,82),F)
        self.x[:,:,48]=-GAIN
        self.x[:,:,49]=CLOCK
        i=rows['slot']
        page=i//WIDTH
        at=i%WIDTH
        self.x[page,at,:32]=GAIN0*codes(rows['subject'],32)
        self.x[page,at,32:48]=GAIN0*codes(rows['relation'],16)
        self.x[page,at,48]=-47*GAIN
        self.x[page,at,50:]=signed_columns(rows['value'],writer)
        self.x[:,WIDTH,50:]=-self.x[:,:WIDTH,50:].sum(1,dtype=np.float64).astype(F)
        self._seal()

    def _seal(self):
        w=self.x
        live=w[:,:WIDTH,48]==-47*GAIN
        p,c=np.nonzero(live)
        data=w[p,c]
        check(np.all(abs(data[:,:48])==GAIN0) and np.all(abs(data[:,50:])==AMP) and
              np.all(w[:,:,49]==CLOCK) and np.all(w[:,WIDTH,48]==-GAIN) and
              not np.any(w[:,WIDTH,:48]),'wrong row shape')
        dead=w[:,:WIDTH][~live]
        check(not np.any(dead[:,:48]) and not np.any(dead[:,50:]) and
              np.all(dead[:,48]==-GAIN),'nonempty inactive row')
        total=w[:,:WIDTH,50:].sum(1,dtype=np.float64)
        check(np.array_equal(w[:,WIDTH,50:],(-total).astype(F)),'reference mismatch')
        residual=total+w[:,WIDTH,50:]
        self.base=(residual*(.5*float(LOW)*float(FACTOR))).astype(F)
        self.prefix=np.cumsum(self.base,axis=0,dtype=F)
        check(np.max(abs(self.prefix))<.0002,'untrusted cancellation residual')
        sig=pack(data[:,:48]>0)
        order=np.argsort(sig)
        self.sig=sig[order]
        self.loc=(p[order]*D+c[order]).astype('<i4')
        check(np.all(self.sig[1:]>self.sig[:-1]) and np.all(self.sig>>32) and
              np.all(self.sig&MASK) and np.all((self.sig&0xffffffff)>>29),'bad address')
        check(np.all((pack(data[:,50:]>0)>>29)==((sig&0xffffffff)>>29)),
              'object namespace mismatch')
        self.x.flags.writeable=False
        for item in (self.sig,self.loc,self.base,self.prefix):
            item.flags.writeable=False
        self.digest=sha(self.x.data)

    def rows(self):
        p,c=np.nonzero(self.x[:,:WIDTH,48]==-47*GAIN)
        items=self.x[p,c]
        rows=np.empty(len(p),dtype=FIELDS)
        rows['slot']=p*WIDTH+c
        rows['subject']=pack(items[:,:32]>0)
        rows['relation']=pack(items[:,32:48]>0)
        rows['value']=pack(items[:,50:]>0)
        validate(rows)
        return rows

    def frame(self):
        return FORMAT+self.x[:,WIDTH,50:].tobytes()+self.rows().tobytes()

    @classmethod
    def restore(cls,raw,digest):
        n=len(FORMAT)+REF_BYTES
        check(type(raw) is bytes and raw.startswith(FORMAT) and
              n<=len(raw)<=n+CAP*FIELDS.itemsize and (len(raw)-n)%FIELDS.itemsize==0,'snapshot')
        rows=np.frombuffer(raw[n:],dtype=FIELDS)
        bank=cls(rows)
        check(bank.x[:,WIDTH,50:].tobytes()==raw[len(FORMAT):n] and
              bank.digest==digest,'physical snapshot mismatch')
        return bank

    def patch(self,rows):
        """Stage changes in a new resident active bank. Return only after all checks."""
        validate(rows)
        before=self.rows()
        prior={int(x['slot']):tuple(map(int,x.tolist()[1:])) for x in before}
        post={int(x['slot']):tuple(map(int,x.tolist()[1:])) for x in rows}
        changed=sorted(i for i in prior.keys()|post.keys() if prior.get(i)!=post.get(i))
        check(changed,'empty transaction')
        keys=[i for i in changed if i not in prior or i not in post or prior[i][:2]!=post[i][:2]]
        fresh=self.__class__.__new__(self.__class__)
        w=fresh.x=self.x.copy()
        touched=sorted({i//WIDTH for i in changed})
        for i in keys:
            p,c=divmod(i,WIDTH)
            w[p,c,:48]=0
            w[p,c,48]=-GAIN
            if i in post:
                s,r,_=post[i]
                w[p,c,:32]=codes([s],32)[0]*GAIN0
                w[p,c,32:48]=codes([r],16)[0]*GAIN0
                w[p,c,48]=-47*GAIN
        live=[i for i in changed if i in post]
        idx=np.array(changed,dtype=int)
        w[idx//WIDTH,idx%WIDTH,50:]=0
        if live:
            k=np.array(live,dtype=int)
            w[k//WIDTH,k%WIDTH,50:]=signed_columns([post[i][2] for i in live])
        w[touched,WIDTH,50:]=-w[touched,:WIDTH,50:].sum(1,dtype=np.float64).astype(F)
        fresh._seal()
        check(fresh.rows().tobytes()==rows.tobytes(),'update verification')
        return fresh,dict(slots=len(changed),pages=len(touched),drive_fields=len(keys)*49,
                          output_fields=32*(len(changed)+len(touched)),
                          changed_fields=int(np.count_nonzero(self.x!=fresh.x)))

    def rollout(self,queries,offset=0.,seed=None):
        clock=clocks(offset,seed)
        check(type(queries) is list and len(queries)>0,'query batch')
        n=len(queries)
        starts=np.empty(n,dtype='<u8')
        rel=np.zeros((n,4),dtype='<u8')
        for i,(q,r) in enumerate(queries):
            check(type(q) is int and 0<q<2**32 and q>>29 and q&MASK and
                  type(r) in (list,tuple) and 1<=len(r)<=4 and
                  all(type(t) is int and 0<t<65536 for t in r),'query range')
            starts[i]=q
            rel[i,:len(r)]=r
        paths=[[] for _ in queries]
        alive=np.arange(n)
        raw=codes(starts,32)
        stats=[]
        for hop in range(4):
            if not len(alive):
                break
            x=np.concatenate([raw,codes(rel[alive,hop],16)],axis=1)
            sig=pack(x>0)
            if len(self.sig):
                rank=np.minimum(self.sig.searchsorted(sig),len(self.sig)-1)
                take=np.flatnonzero(self.sig[rank]==sig)
                places=self.loc[rank[take]]
            else:
                take=places=np.empty(0,dtype=int)
            p,c=places//D,places%D
            w=self.x[p,c]
            value=np.empty((0,32),F)
            if len(take):
                z=x[take]
                prior=self.prefix[np.maximum(p-1,0)].copy()
                prior[p==0]=0
                rms=np.sqrt((560+(z*z).sum(1)+(prior*prior).sum(1))/D+1.e-6)
                drive=(z/rms[:,None]*w[:,:48]).sum(1)+w[:,48]
                check(np.min(drive)>20,'match outside saturated range')
                response,_=renewal(drive[:,None,None],clock[p,c,None,None])
                check(np.all(response==HIGH),'positive response changed')
                # Composite low response of the 24 physical pages, then replace
                # exactly one low response by the evaluated matching response.
                value=self.prefix[-1]+FACTOR*((response[:,0]-LOW)*.5*w[:,50:])
                check(np.isfinite(value).all() and np.max(abs(abs(value)-1))<=.03,'uncertain output')
            ids=pack(value>0)
            active=alive[take]
            check(np.all((ids>>29)==(starts[active]>>29)) and np.all(ids&MASK),'namespace spill')
            for i,u in zip(active,ids,strict=True):
                paths[int(i)].append(int(u))
            stats.append(dict(hop=hop+1,attempts=len(alive),hits=len(ids),
                              max_bit_error=float(abs(abs(value)-1).max()) if len(ids) else 0.))
            if hop<3:
                keep=rel[active,hop+1]!=0
                raw=value[keep]
                alive=active[keep]
        return list(map(tuple,paths)),stats

    def physical(self,kit=ROOT,offset=0.,seed=None):
        model=Resident(kit)
        check(model.parent==PARENT,'parent')
        drift=clocks(offset,seed)
        for j in range(L):
            page=self.x[j]
            for op in ('drive','time','gate','out'):
                w=model.tensors[block(j,op+'.weight')]
                b=model.tensors[block(j,op+'.bias')]
                if op=='out':
                    w.fill(0)
                    w[DEST]=page[:,50:].T
                else:
                    w[:,:USED]=0
                b.fill(0)
                if op=='drive':
                    w[:,START:START+32]=page[:,:32]
                    w[:,1:17]=page[:,32:48]
                    b[:]=page[:,48]
                elif op=='time':
                    b[:]=drift[j]
        return model
