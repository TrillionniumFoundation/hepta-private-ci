"""Pack seven 10-bit relation values and a row identity into 27 base-11 digits."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_draft as d
from predictor_native import MANIFEST,check

def unpack77(raw):
    x=raw.reshape(1017,7,11)
    check(np.all(np.logical_or((x==0).all(2),(abs(x)==1).all(2))),'symbols')
    check(not np.any((x==1).sum(2)%2),'parity')
    y=(x[:,:,:10]==1).astype(np.int64)@np.array([2**k for k in range(10)])
    check(np.array_equal(y==0,(x==0).all(2)),'null')
    check(np.all((y<=1017)|(y==1023)),'range')
    return y

def emit77(y):
    b=((y[:,:,None]>>np.arange(10))&1)
    x=2*np.concatenate((b,b.sum(2,keepdims=True)%2),2)-1
    x[y==0]=0
    return x.reshape(1017,77).astype(np.int8)

def checks():
    p=np.arange(1,25)
    return np.array([np.ones_like(p),p%11,p//11])

def encode(y):
    check(y.shape==(1017,7) and y.dtype==np.int64 and np.all((y>=0)&((y<=1017)|(y==1023))),'input')
    z=np.c_[np.arange(1,1018),y]
    a=((z[:,:,None]//[1,11,121])%11).reshape(1017,24)
    return np.c_[a,(a@checks().T)%11]

def audit():
    h=np.c_[checks(),-np.eye(3,dtype=np.int64)]
    e=np.arange(1,11)[:,None]
    syndromes=[(x*e)%11 for x in h.T]
    one=sum(int(np.all(s==0,1).sum()) for s in syndromes)
    two=sum(int(np.all((a[:,None,:]+b[None,:,:])%11==0,-1).sum()) for a,b in combinations(syndromes,2))
    check(one==two==0,'d<3')
    return dict(single=270,pairs=35100,miss=one+two)

def program():
    names=['addr']+['v'+str(i) for i in range(27)]
    def branch(label,params,b,ok,nxt,args):
        return dict(id=label,params=[d._typed(x) for x in params],ops=b.ops,
                    term={'op':'branch','cond':ok,'then':dict(target=nxt,args=args),
                          'else':dict(target='bad',args=[])})
    b=d._Builder('a')
    good=b.all(b.range_ok('addr',1017),b.emit('compare.ge','addr',b.k(1)),
               *[b.range_ok(x,10) for x in names[1:]])
    first=branch('entry',names,b,good,'decode',names)
    b=d._Builder('r')
    def linear(xs,weights):
        a=b.k(0)
        for x,c in zip(xs,weights,strict=True):
            if c:
                a=b.add(a,x if c==1 else b.emit('int.mul.checked',x,b.k(int(c))))
        return a
    xs=['x'+str(i) for i in range(27)]
    flags=[b.eq('expected',linear(xs[:3],[1,11,121]))]
    out=[]
    for i in range(3,24,3):
        v=linear(xs[i:i+3],[1,11,121])
        out.append(v)
        flags.append(b.either(b.range_ok(v,1017),b.eq(v,b.k(1023))))
    for i in range(3):
        weights=[[1,j%11,j//11][i] for j in range(1,25)]
        rem=b.emit('int.rem.checked',linear(xs[:24],weights),b.k(11))
        flags.append(b.eq(rem,xs[24+i]))
    second=branch('decode',['expected']+xs,b,b.all(*flags),'done',out)
    ys=['y'+str(i) for i in range(7)]
    last=dict(id='done',params=[d._typed(x) for x in ys],ops=[],term=dict(op='ret',values=ys))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    return dict(schema='hepta.hia.program.v9',module='kb',exports=['read'],
        functions=[dict(name='read',params=[d._typed(x) for x in names],returns=['i64']*7,
                        entry='entry',effects=['trap'],blocks=[first,second,last,bad])])

def load_vm(root):
    raw=(root/'hia-vm-sources.sha256').read_bytes()
    check(sha256(raw).hexdigest()==MANIFEST,'manifest')
    for line in raw.decode().splitlines():
        want,name=line.split('  ')
        check(sha256((root/name).read_bytes()).hexdigest()==want,'source')
    from hepta import hia_program as vm
    check(Path(vm.__file__).resolve()==root.resolve()/'hepta/hia_program.py','vm')
    blob=json.dumps(program(),sort_keys=True,separators=(',',':')).encode()
    p=vm.verify_program(blob)
    check(p.canonical_bytes==blob,'canonical')
    log=dict(graph=p.sha256,steps=0,reads=0,reject=0)
    def read(address,row,reject=False):
        try:
            r=vm.execute_program(p,'read',[address,*row],max_steps=700)
        except Exception as exc:
            check(reject and getattr(exc,'code',None)=='bounds',repr(exc))
            log['reject']+=1
            return None
        check(not reject and r['program_sha256']==p.sha256 and r['word_bits']==64 and r['status']=='returned','execution')
        log['reads']+=1
        log['steps']+=r['steps']
        return r['values']
    return read,log

def controls(read,a):
    v=a[0].tolist()
    read(2,v,True)
    read(0,v,True)
    for j in range(27):
        for k in [-1,11,(v[j]+1)%11]:
            bad=v.copy()
            bad[j]=k
            read(1,bad,True)
        bad=v.copy()
        for col in [j,(j+1)%27]:
            bad[col]=(bad[col]+1)%11
        read(1,bad,True)
    # A well-formed vector with a relation sentinel in the forbidden gap.
    v[3:6]=[1018//(11**i)%11 for i in range(3)]
    v[24:]=(checks()@v[:24]%11).tolist()
    read(1,v,True)
