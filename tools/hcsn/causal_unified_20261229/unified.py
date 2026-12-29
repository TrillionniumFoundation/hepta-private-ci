"""One shared state, checked sparse readout changes, bounded offline resume."""
from contextlib import ExitStack
from pathlib import Path
import argparse,hashlib,json,os,struct,sys,tempfile

for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

ROOT=Path(__file__).resolve().parent
for folder in ['cell','stem','budget','safetensors']:
    sys.path.insert(0,str(ROOT.parent/('causal_'+folder+'_20261229')))
from bridge import Frame,BINDINGS,FAMILIES,verify_sources,SEAL
from infer import inputs,verified_model
from stem import Q,HEADS,check,digest
from program import pick
from shadow import next_prediction,channels
from native import Native
import port,reader,route
from solver import locality

SIZES=('0.1B','0.5B','1B')
FIELDS=dict(zip(SIZES,(
    'ad0ece1c55351ec332eb993cf9df917ec982b7ccac7a9495e4eaeeb47ac9ede8',
    '9cb85fdb3ec21ee2f1716a28b48cf6573e81d095ccf69c4403a0dfd28fed41d2',
    'ce79cae53b8fb3f6ccb1ee74943b4a703254e38c812f3ba755c30ebccda5a5ea'),strict=True))
MAGIC=b'HCSNUFI1'
HEADER=struct.Struct('<8s32sQ32s8q')
LIMIT=2**53-1


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded(path,n):
    with path.open('rb') as f:
        b=f.read(n+1)
        check(len(b)<=n,'oversize file')
    return b


def validate(values):
    check(type(values) is list and 1<=len(values)<=128 and all(
        type(row) is list and len(row)==32 and
        all(type(a) in (float,int) and -1<=a<=1 for a in row) for row in values),'numeric events')
    a=np.array(values,dtype='<f8')
    def legal(x):
        check(np.isin(x[:,16:20],(0,1)).all() and (x[:,4:8]>=0).all()
              and (x[:,12:16]>=0).all() and (x[:,24:]>=0).all()
              and ((x[:,4:8]>0)|(x[:,:4]==0)).all(),'confidence/cost/flags')
    legal(a)
    x=a.astype('<f4')
    legal(x)
    return x


def save(path,b):
    # Publish a complete mode-0600 file at a new name only.
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            check(f.write(b)==len(b),'short write')
            f.flush()
            os.fsync(f.fileno())
            os.link(tmp,path)
        finally:
            tmp.unlink()
    return sha(b)


class Session:
    def __init__(self,stack,size,*,ci=False,opposition=False,local=False,hia=False,spectral=False):
        check(size in SIZES,'size')
        verify_sources(size)
        self.size=size
        raw=(port.HERE/'results'/size/'learn.safetensors').read_bytes()
        self.model,self.rows=port.load(size,raw)
        self.readout=verified_model(size,'ci') if ci else self.model
        self.body=self.model
        if spectral:
            sys.path.insert(0,str(ROOT.parent/'causal_dct_20261229'))
            from spectral import Spectral
            self.body=Spectral(size)
            check(digest(self.body.head)==digest(self.model.head),'spectral parent')
        self.opp=opposition
        work=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.kernel=Native(work) if hia else None
        self.router=route.Control(work) if hia else None
        self.engine=port.Native() if hia and opposition else None
        self.field=None
        if local:
            b=work/'local.bin'
            reader.export(size,'local1_160',b)
            self.field=stack.enter_context(reader.Reader(b,FIELDS[size],model=self.model))
            check(self.field.mode=='local' and self.field.count==160,'only the synthetic local field')
        self.configuration=dict(schema=2,profile="dct64" if spectral else "dense",routing="per-candidate-v1",release=SEAL,size=size,head=digest(self.readout.head),
                ci=ci,opposition=sha(raw) if opposition else None,local=FIELDS[size] if local else None,
                bindings=sorted(BINDINGS),step_batch=1,rounding='nearest-away-Q24')
        self.binding=sha(json.dumps(self.configuration,sort_keys=True).encode())
        self.state=None
        self.tail=np.empty((0,32),'<f4')
        self.previous=np.zeros(8,dtype=np.int64)
        self.steps=0
        self.chain=bytes.fromhex(self.binding)

    def pack(self):
        check(0<self.steps<=LIMIT,'empty state')
        return (HEADER.pack(MAGIC,bytes.fromhex(self.binding),self.steps,self.chain,*self.previous)
            +self.state.astype('<u4').tobytes()+self.tail.tobytes())

    def reopen(self,path,expected):
        check(self.steps==0,'fresh session required')
        count=self.model.d*self.model.layers*2
        n=HEADER.size+count*4
        b=bounded(path,n+4*128)
        check(sha(b)==expected and len(b)>=n,'checkpoint receipt')
        magic,version,steps,chain,*prev=HEADER.unpack_from(b)
        check(magic==MAGIC and version.hex()==self.binding and 0<steps<=LIMIT
              and len(b)==n+min(steps,4)*128 and max(map(abs,prev))<=8*Q,'context binding')
        cells=np.frombuffer(b,dtype='<u4',count=count,offset=HEADER.size)
        check(cells.max()<=Q,'state range')
        tail=validate(np.frombuffer(b,dtype='<f4',offset=n).reshape(-1,32).tolist())
        self.state=cells.astype(np.int64).reshape(self.model.layers,2,1,self.model.d)
        self.tail=tail
        self.previous=np.array(prev,dtype=np.int64)
        self.steps,self.chain=steps,chain

    def advance(self,values):
        x=validate([values])
        check(self.steps<LIMIT,'steps exhausted')
        tail=np.concatenate([self.tail,x])[-4:]
        h,state=self.body.run(x[None],state=self.state,native=self.kernel)
        parent=self.model.predict(h)[0,0]
        y=self.readout.predict(h)[0,0].copy()
        bonus=0.
        if self.opp:
            bonus=float(port.oppose(x[:,0],x[:,8],self.engine).astype('f')[0]*self.rows[24,-1])
            y[6,0]+=np.float32(bonus)
        extra=np.zeros(8,'f')
        if self.field is not None and len(tail)==4:
            extra=locality(self.field.records,tail[None])[0]
            y[5:]+=extra.reshape(2,4)
        changed=np.flatnonzero((y!=parent).ravel()).tolist()
        allowed=({8} if self.configuration['ci'] else set())|({24} if self.opp else set())
        if np.any(extra):allowed.update(range(20,28))
        check(set(changed)<=allowed and np.isfinite(y).all(),'change escaped binding')
        raw=y.astype('d')*Q
        check(np.max(abs(raw))<=8*Q,'score range')
        q=np.copysign(np.floor(abs(raw)+.5),raw).astype(np.int64)
        projection=channels(q[None],self.previous)[0]
        delayed=next_prediction(q)
        check(max(abs(delayed))<=8*Q,'feedback range')
        proposal=int(pick(y[5],x[0,16:20].astype(bool)))
        chain=hashlib.sha256(self.chain+x.tobytes()).digest()
        key=(self.binding,self.steps+1,chain.hex(),digest(state),digest(q))
        frame=Frame.capture(q,key)
        for family,role in BINDINGS:
            check(frame.read(family,role,key)==tuple(q[HEADS.index(family)]),'role')
        decision=route.dispatch(self.router,key,q,x[0])
        self.state,self.tail,self.previous=state,tail,delayed
        self.steps,self.chain=self.steps+1,chain
        return dict(step=self.steps,binding=key,slot_q24=dict(zip(FAMILIES,frame.heads,strict=True)),
            scores={k:y[i].tolist() for i,k in enumerate(HEADS)},raw_proposal=proposal,proposal=decision["candidate"],decision=decision,
            committed_action=None,projection=projection,changed_rows=changed,
            learn_bonus=bonus,local_delta=extra.tolist())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--input',type=Path)
    for flag in ['ci','opposition','local','hia','spectral']:
        p.add_argument('--'+flag,action='store_true')
    p.add_argument('--resume',type=Path)
    p.add_argument('--expected')
    p.add_argument('--save',type=Path)
    a=p.parse_args()
    if bool(a.resume)!=bool(a.expected):p.error('--resume and --expected must be supplied together')
    values=json.loads(bounded(a.input,1<<20)) if a.input else inputs(None)[0].tolist()
    validate(values)
    with ExitStack() as stack:
        s=Session(stack,a.size,ci=a.ci,opposition=a.opposition,local=a.local,hia=a.hia,spectral=a.spectral)
        if a.resume:s.reopen(a.resume,a.expected)
        rows=[s.advance(row) for row in values]
        payload=s.pack()
        if a.save:save(a.save,payload)
        print(json.dumps(dict(frames=rows,configuration=s.configuration,checkpoint_sha256=sha(payload),
            checkpoint_bytes=len(payload),authority='DENY_ALL',executed_actions=0,
            hia=s.kernel.report if s.kernel else None,
            hia_routes=s.router.routes if s.router else 0,
            opposition_artifact=s.engine.h if s.engine else None),allow_nan=False))


if __name__=='__main__':main()

