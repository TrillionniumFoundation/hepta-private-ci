"""Export on the public data machine, aggregate centered ridge inputs on a separate reader."""
import hashlib, importlib.util, itertools, json, math, sys
from pathlib import Path
import numpy as np

def need(ok,name):
    if not ok: raise ValueError(name)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def load(p,pin):
    need(digest(p.read_bytes())==pin,p.name)
    spec=importlib.util.spec_from_file_location(p.stem,p)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[p.stem]=mod
    spec.loader.exec_module(mod)
    return mod

def setup(qrfile,qwirefile):
    qr=load(qrfile,'a57f6dfbc3ab9e6a74a10dbd9d17912e7efb910b56ff8ab34f23b163f355e3f8')
    codec=load(qwirefile,'95bdae93bc5572ef10056db4806a496543ec0583844548a3a4c26abc52d89aec')
    return qr,codec

def encode(qrfile,qwirefile,features,check,signal,header,out):
    qr,codec=setup(qrfile,qwirefile)
    api=load(check,'4db7c20091e639f28250e8af5bb13e9ecbcb09fe3a694138e832150876b1f0de')
    m=load(features,'c0e67ea8604c64c87096b5cb6f0e2aebcacb4e02faec6f38d00b139842bd425f')
    head=header.read_bytes()
    need(digest(head)=='4725d2798d83a485edd5fbf7eddc8c67ec1503ab7de9f5423877c55fae05b4bb','normalizer')
    with np.load(signal,allow_pickle=False) as z:
        x,y,g,k=[z[key].astype('<f4' if key=='x' else '<i8')for key in ('x','y','g','k')]
    need([digest(t.tobytes())for t in (x,y,g,k)]==api.PROJECTION,'input panel')
    coord='F144-v1/affine/DSADS-0-18/'+digest(head)+'/ridge'
    out.mkdir()
    rows=[]
    for person in (2,3,4):
        ids=np.flatnonzero(g==person)
        h=np.c_[m.design(m.normalize(x[ids],head),'F'),np.ones(len(ids))]
        target=np.eye(19)[y[ids]]-1./19
        part=qr.leaf(h,target,ids,coord)
        for mode in ('full','compact'):
            raw=codec.encode(part,centered=mode=='compact')
            other=codec.decode(raw,qr)
            need(part.row_ids==other.row_ids and part.coordinate_id==other.coordinate_id,'identity')
            need(part.r.tobytes()==other.r.tobytes() and part.residual_squared==other.residual_squared,'QR')
            width=19 if mode=='full' else 18
            need(part.rhs[:,:width].tobytes()==other.rhs[:,:width].tobytes(),'identity of retained columns')
            name=mode+str(person)+'.bin'
            with (out/name).open('xb') as f:f.write(raw)
            rows.append(dict(name=name,body=len(raw),sha=digest(raw),rows=len(ids),
                  tail_delta=float(abs(other.rhs[:,-1]-part.rhs[:,-1]).max())))
    return dict(files=rows,numpy=np.__version__)

def reduce(qrfile,qwirefile,header,folder,kind):
    qr,codec=setup(qrfile,qwirefile)
    head=header.read_bytes()
    need(digest(head)=='4725d2798d83a485edd5fbf7eddc8c67ec1503ab7de9f5423877c55fae05b4bb','normalizer')
    coord='F144-v1/affine/DSADS-0-18/'+digest(head)+'/ridge'
    group=str(kind)
    need(group in ('full','compact'),'mode')
    raw=[(folder/(group+str(p)+'.bin')).read_bytes()for p in (2,3,4)]
    parts=[codec.decode(r,qr) for r in raw]
    for person,p in zip((2,3,4),parts):
        ids=tuple(i for i in range(9120) if (i//60)%8==person-1)
        need(p.row_ids==ids and p.coordinate_id==coord,'schema')
    records=[]
    for order in itertools.permutations(range(3)):
        a,b,c=[parts[i] for i in order]
        for j,root in enumerate((qr.merge(qr.merge(a,b),c),qr.merge(a,qr.merge(b,c)))):
            n=len(root.row_ids)
            need(n==3420,'participant rows')
            bias=root.r[:,-1]
            gram=root.r[:,:-1]
            mu=bias@gram/n
            sd=np.sqrt(np.square(gram-bias[:,None]*mu).sum(0)/n)
            sd[sd<1e-6]=1.
            reg=qr.leaf(np.c_[np.diag(sd*math.sqrt(n/100)),np.zeros(144)],np.zeros((144,19)),
                        range(9120,9264),coord)
            prior=np.zeros((19,145))
            prior[:,-1]=1./19
            w,info=qr.recover(qr.merge(root,reg),prior=prior)
            packet=head+w.T.astype('<f4').tobytes()
            if not records:
                with (folder/(group+'-fit.bin')).open('xb') as f:f.write(packet)
            records.append(dict(order=[i+2 for i in order],right=j,sha=digest(packet),
                      rank=info['rank'],loss=info['squared_objective']))
    return dict(inputs=[digest(r)for r in raw],bytes=sum(map(len,raw)),mode=group,records=records,
                numpy=np.__version__,python=sys.version.split()[0])

if __name__=='__main__':
    fn={'encode':encode,'reduce':reduce}[sys.argv[1]]
    print(json.dumps(fn(*map(Path,sys.argv[2:])),sort_keys=True,allow_nan=False))
