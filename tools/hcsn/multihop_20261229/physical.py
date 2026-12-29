"""A task-specific direct edit. Every hop uses the repository's renewal and residual."""
from hashlib import sha256
import math
import numpy as np
from .facts import D,L,HOPS,PAGES,START,USED,codes,check,encode,decode
from ..standalone_20261228.hcsn import Model
from ..stem_host_20261228.model import Stem

CLOCK=np.float32(.68259096)
GAIN=24
POSITIVE=1.16
NORMAL=np.float32(2*math.sqrt(L)/POSITIVE)


def block(i,suffix):
    return f'blocks.{i}.{suffix}'


def destination(stage):
    return slice(START+32*(stage+1),START+32*(stage+2))


class Resident(Model):
    """Only the immutable tensor layout and the original forward are inherited."""
    def __init__(self,root):
        src=Stem(root)
        self.width,self.layers=src.width,src.layers
        check((self.width,self.layers)==(D,L),'profile')
        self.edited=src.edited
        self.used=set()
        self.modified=set()
        self.tensors={name:src.tensor(name).copy() for name in src.tensors}
        self.parent=self.digest()
        check(self.parent==src.expected,'parent')
        self.output_columns=None

    def tensor(self,name):
        self.used.add(name)
        if name in self.edited:
            self.modified.add(name)
        return self.tensors[name]

    def digest(self):
        m=sha256()
        for a in self.tensors.values():
            m.update(a.data)
        return m.hexdigest()

    def configure(self,keys):
        check(len(keys)==len(set(keys)) and 0<len(keys)<=PAGES*D,'keys')
        self.output_columns=len(keys)
        tag=codes([s for s,r in keys],32)
        rel=codes([r for s,r in keys],16)
        programmed=changed=before_nonzero=after_nonzero=0
        for i in range(L):
            group,page=divmod(i,PAGES)
            at=page*D
            n=max(0,min(D,len(keys)-at))
            base=START+group*32
            rid=1+group*16
            norm=math.sqrt((512+64+32*(group+1))/D+1e-6)
            for op in ('drive','gate','time','out'):
                w=self.tensors[block(i,op+'.weight')]
                b=self.tensors[block(i,op+'.bias')]
                target=w if op=='out' else w[:,:USED]
                old=target.copy()
                before=b.copy()
                target.fill(0)
                b.fill(0)
                if op=='drive':
                    w[:n,base:base+32]=np.float32(GAIN*norm)*tag[at:at+n]
                    w[:n,rid:rid+16]=np.float32(GAIN*norm)*rel[at:at+n]
                    b[:n]=-(48-1)*GAIN
                    b[n:]=-GAIN
                if op=='time':
                    b.fill(CLOCK)
                programmed+=target.size+b.size
                changed+=int(np.count_nonzero(target!=old)+np.count_nonzero(before!=b))
                before_nonzero+=int(np.count_nonzero(old)+np.count_nonzero(before))
                after_nonzero+=int(np.count_nonzero(target)+np.count_nonzero(b))
        return dict(parent=self.parent,scalars=sum(x.size for x in self.tensors.values()),
                    programmed=programmed,changed_before_values=changed,
                    old_region_nonzero=before_nonzero,new_region_nonzero=after_nonzero,
                    active_value_slots=len(keys)*32*4,
                    unused_columns=D-USED, full_tensors=len(self.tensors))

    def overwrite(self,indices,targets,writer=None):
        # Per edit, only the 32 output coefficients for the same key in four stages change.
        check(len(indices)==len(targets) and len(set(indices))==len(indices),'assignment')
        check(all(0<=i<self.output_columns for i in indices),'index')
        check(all(0<=u<2**32 for u in targets),'object id')
        ids=np.array(indices,dtype=int)
        bits=codes(targets,32)*NORMAL
        bits[np.array(targets)==0]=0
        if writer is not None:
            actual=writer.emit(targets)
            check(actual.tobytes()==bits.tobytes(),'HIA mismatch')
            bits=actual
        result=[]
        writes=diff=0
        for i in range(L):
            g,p=divmod(i,PAGES)
            chosen=ids//D==p
            cols=ids[chosen]%D
            if not len(cols):continue
            w=self.tensors[block(i,'out.weight')][destination(g)]
            old=w[:,cols].copy()
            new=bits[chosen].T.copy()
            result.append((i,cols,old,new))
            diff+=int(np.count_nonzero(new!=old))
            writes+=old.size
        for i,cols,old,new in result:
            self.tensors[block(i,'out.weight')][destination(i//PAGES)][:,cols]=new
        return result,dict(assignments=len(indices),field_writes=writes,changed=diff)

    def undo(self,log):
        for i,cols,old,new in log:
            w=self.tensors[block(i,'out.weight')][destination(i//PAGES)]
            check(w[:,cols].tobytes()==new.tobytes(),'stale inverse')
        for i,cols,old,new in reversed(log):
            self.tensors[block(i,'out.weight')][destination(i//PAGES)][:,cols]=old

    def evaluate(self,queries,batch=256):
        # No queries are memoized. Only their start and ordered relations are supplied.
        outputs=[]
        summaries=[sha256() for _ in range(3)]
        for j in range(0,len(queries),batch):
            window=queries[j:j+batch]
            x=np.zeros((len(window),1,32),dtype='<f4')
            h,heads,state=self.forward(x,address=encode(window))
            for digest,a in zip(summaries,[h,np.concatenate(list(heads.values()),axis=-1),state]):
                digest.update(np.ascontiguousarray(a).data)
            outputs.extend(decode(h,window))
        return outputs,[d.hexdigest() for d in summaries]
