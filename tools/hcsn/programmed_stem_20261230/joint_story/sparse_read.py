"""Canonical sparse integer weights and deterministic interpolation. No random optimization."""
import struct,hashlib
import numpy as np
from radix import check,digest
ROW=np.dtype([('order','u1'),('history','<u8'),('column','u1'),('value','<u4')])
check(ROW.itemsize==14,'entry size')
MAGIC=b'COL1'

def weights(keys,n,y):
    # Do not insert a leading zero byte at incomplete windows.
    check(keys.shape==(8,len(y)) and y.shape==n.shape and 0<=int(y.min()) and y.max()<256,'training')
    entries=[]
    for depth in range(9):
        mask=n>=depth
        key=keys[depth-1,mask] if depth else np.zeros(mask.sum(),'<u8')
        r=np.zeros(len(key),ROW)
        r['order']=depth
        r['history']=key
        r['column']=y[mask]
        indices=np.lexsort((r['column'],r['history']))
        r=r[indices]
        starts=np.r_[0,np.where((np.diff(r['history'])!=0)|(np.diff(r['column'])!=0))[0]+1]
        block=r[starts]
        block['value']=np.diff(np.r_[starts,len(r)])
        check(int(block['value'].sum())==mask.sum(),'updates')
        entries.append(block)
    return MAGIC+np.concatenate(entries).tobytes()

def restore(raw,pin):
    check(raw[:4]==MAGIC and digest(raw)==pin and (len(raw)-4)%14==0,'checkpoint')
    data=np.frombuffer(raw,dtype=ROW,offset=4)
    check(data['order'].max()==8 and data['value'].min()>=1,'coefficients')
    return [data[data['order']==d] for d in range(9)]

def base(x,y,a):
    m=np.full((256,256),a,'f8')
    np.add.at(m,(x,y),1.)
    return m/m.sum(axis=1,keepdims=True)

class Sparse:
    def __init__(self,blocks,a):
        self.zero=np.full(256,a)
        self.zero[blocks[0]['column']]+=blocks[0]['value']
        self.zero/=self.zero.sum()
        self.rows=[]
        for block in blocks[1:]:
            keys,j,number=np.unique(block['history'],return_index=True,return_counts=True)
            check(len(keys)>0 and len(keys)==len(j),'empty')
            den=np.add.reduceat(block['value'].astype('f8'),j)+number
            self.rows.append((keys,j,number,den,block['column'],block['value']))

    def predict(self,keys,n,orders=(8,)):
        # Pay for an active sparse row once per occurrence. Batch size is bounded by caller.
        p=np.broadcast_to(self.zero,(len(n),256)).copy()
        last=np.zeros(len(n),'u1')
        if 0 in orders:yield 0,p,last
        for i,(allkeys,start,length,den,col,val) in enumerate(self.rows,1):
            key=keys[i-1]
            ids=np.minimum(np.searchsorted(allkeys,key),len(allkeys)-1)
            good=np.flatnonzero((n>=i)&(allkeys[ids]==key))
            ids=ids[good]
            if len(ids):
                L=length[ids]
                gather=np.repeat(good,L)
                offsets=np.repeat(start[ids]-np.cumsum(L)+L,L)+np.arange(len(gather))
                p[good]*=L[:,None]
                p[gather,col[offsets]]+=val[offsets]
                p[good]/=den[ids,None]
                last[good]=i
            if i in orders:yield i,p,last

class Summary:
    def __init__(self):
        self.h=hashlib.sha256()
        self.parts=[]
    def add(self,p,y):
        p=(1-1e-6)*p+1e-6/256
        check(p.min()>0 and abs(p.sum(axis=1)-1.).max()<1e-12,'law')
        self.h.update(np.ascontiguousarray(p,'<f8').tobytes())
        py=p[np.arange(len(y)),y]
        self.parts.append(np.stack(((p*p).sum(axis=1)+1-2*py,-np.log(py),p.argmax(1)==y),axis=1))
    def finish(self,mask=None):
        out=np.vstack(self.parts)
        if mask is not None:out=out[mask]
        if not len(out):return dict(count=0)
        b,n,a=out.mean(axis=0)
        r=dict(count=len(out),brier=float(b),nll=float(n),accuracy=float(a))
        if mask is None:r['distribution']=self.h.hexdigest()
        return r
