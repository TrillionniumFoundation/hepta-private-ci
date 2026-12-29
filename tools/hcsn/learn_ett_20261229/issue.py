"""Prequential CPU issue. No observation after the current origin is parsed before seal."""
import os
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from collections import deque
from datetime import datetime, timedelta
from hashlib import sha1,sha256
import argparse
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import time

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_ett_20261229'
sys.path.insert(0,str(HERE.parent/'learn_delay_20261229'))
from delay import PARENT,cache_model,check,sha,np

PROTOCOL='22b06e8af5bbfe170870e62d21287f71aab9dc0ad6a02830b08d7933482762b8'
META='5335d9d086d16783ee09e6b85cd0bd76eab7fb31247d1c9f0ece6298d20e15b9'
FIELDS=('HUFL','HULL','MUFL','MULL','LUFL','LULL','OT')
LEADS=(1,6,24)
N=669
WINDOW=672
STRIDE=25
EXPERTS=('last','mean24','day','week','fourweek','level','own','shared','ar','var','leader','fast')
CONTROLS=('equal','frozen','opposed','misroute','analytic','reset')
METHODS=EXPERTS+CONTROLS+('physical',)
S=(2,3,7)
RANGE=(1/16,15/16)
# Keep all ten original dimensional estimates and the scaling data alongside the 19 issued methods.
RECORD=S+(len(METHODS)+12,)
HEADER=struct.Struct('<II32s32s')


def streams(root):
    check(sha((OUT/'PLAN.md').read_bytes())==PROTOCOL,'protocol')
    source=(OUT/'SOURCES.json').read_bytes()
    check(sha(source)==META,'source list')
    pair=[]
    for i,v in enumerate(json.loads(source)['entries'],1):
        check(v['path']==f'ETT-small/ETTh{i}.csv','dataset order')
        raw=(root/f'ETTh{i}.csv').read_bytes()
        check(len(raw)==v['size'] and sha(raw)==v['sha256'],'data bytes')
        check(sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==v['sha'],'git object')
        rows=raw.splitlines()
        check(len(rows)==17421 and rows[0].decode('utf-8-sig').split(',')==['date',*FIELDS],'shape')
        pair.append(rows[1:])
    return pair


def scan_time(s):
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return datetime.strptime(s,'%Y/%m/%d %H:%M')


class Reader:
    def __init__(self,rows):
        self._rows=rows
        self._last=[None,None]
        self.sealed=0
        self._position=0
        self._window=deque(maxlen=WINDOW)
        self._digest=sha256()
        self.history=sha256()
        self.log=sha256()
        self.trace=[]
        self._read(WINDOW)

    def _read(self,count):
        check(self._position+count<=WINDOW+self.sealed*STRIDE,'unsealed read')
        after=[]
        for j in range(self._position,self._position+count):
            new=[]
            for s in range(2):
                raw=self._rows[s][j]
                line=raw.decode('ascii').split(',')
                check(len(line)==8,'field count')
                stamp=scan_time(line[0])
                if self._last[s] is not None:
                    check(stamp==self._last[s]+timedelta(hours=1),'calendar at row '+str(j))
                self._last[s]=stamp
                new.append([float(u) for u in line[1:]])
                self._digest.update(raw+b'\n')
            a=np.asarray(new,dtype='<f8')
            check(a.shape==(2,7) and np.isfinite(a).all(),'observed')
            self._window.append(a)
            self._position+=1
            after.append(a)
        return np.stack(after,axis=1)

    def prefix(self,tick):
        check(self.sealed==tick and self._position==WINDOW+STRIDE*tick and 0<=tick<N,'step')
        return np.stack(self._window,axis=1)

    def record(self,tick,values,path):
        check(self.sealed==tick and self._position==WINDOW+STRIDE*tick and 0<=tick<N,'wrong order')
        check(values.shape==RECORD and np.isfinite(values).all() and values.dtype==np.dtype('<f8'),'payload')
        p=values[...,12:]
        check((p>=RANGE[0]).all() and (p<=RANGE[1]).all(),'interval')
        frame=HEADER.pack(tick,self._position,self._digest.digest(),self.history.digest())+values.tobytes()
        checksum=sha256(frame).digest()
        with path.open('ab') as output:
            check(output.tell()==tick*(len(frame)+32),'offset')
            check(output.write(frame+checksum)==len(frame)+32,'write')
            output.flush()
            os.fsync(output.fileno())
        self.history.update(checksum)
        self.log.update(frame+checksum)
        self.trace.append(checksum.hex())
        self.sealed+=1
        return self._read(STRIDE if tick+1<N else max(LEADS))[:,np.asarray(LEADS)-1]

    def receipt(self):
        check(self.sealed==N and self._position==WINDOW+STRIDE*(N-1)+max(LEADS),'complete')
        return dict(stream=self.log.hexdigest(),chain=self.history.hexdigest(),seals=self.trace,
                    parsed=self._position,unused=17420-self._position,prefix=self._digest.hexdigest())


def transform(x,mu,sd):
    z=(x-mu)/sd
    return .5+.5*z/(1+np.abs(z))


def inverse(x,mu,sd):
    v=2*x-1
    return mu+sd*v/(1-abs(v))


def clamp(x):
    return np.clip(x,*RANGE)


def regress(z,h):
    lags=np.array([0,1,2,3,23,24,167,168])
    origins=np.arange(168,WINDOW-h)
    a=z[:,origins[:,None]-lags]
    y=z[:,origins+h]
    last=z[:,WINDOW-1-lags]
    def solve(x,y):
        xt=x.swapaxes(-1,-2)
        return np.linalg.solve(xt@x+12*np.eye(x.shape[-1]),xt@y)
    # Multivariate rows concatenate all seven variables for each lag.
    joint=a.reshape(2,len(origins),-1)
    w=solve(joint,y)
    multi=(last.reshape(2,1,-1)@w)[:,0]
    one=a.transpose(0,3,1,2)
    b=solve(one,y.transpose(0,2,1)[:,:,:,None])
    own=(last.transpose(0,2,1)[:,:,None,:]@b)[:,:,0,0]
    return own,multi


def similarity(x,z,h):
    lag=np.arange(h,WINDOW-11)
    time=WINDOW-1-lag
    history=z[:,time[:,None]+np.arange(-11,1)]
    d=np.mean((z[:,None,-12:]-history)**2,axis=2)
    target=x[:,time+h]+np.exp(-h/4)*(x[:,None,-1]-x[:,time])
    def vote(distance):
        p=(distance+1/32)**-3
        return np.sum(target*(p/np.sum(p,axis=1,keepdims=True)),axis=1)
    return vote(d),vote(np.mean(d,axis=2,keepdims=True))


def base(x):
    check(x.shape==(2,WINDOW,7) and np.isfinite(x).all(),'input')
    mu=x.mean(axis=1)
    sd=np.sqrt(x.var(axis=1)+1e-8)
    z=(x-mu[:,None])/sd[:,None]
    end=WINDOW-1
    short=x[:,-24:].mean(axis=1)
    estimates=[]
    for h in LEADS:
        week=x[:,end+h-168*np.arange(1,5)].mean(axis=1)
        own,joint=similarity(x,z,h)
        ar,var=regress(z,h)
        estimates.append(np.stack([x[:,end],short,x[:,end+h-24],x[:,end+h-168],week,week+short-mu,
                                   own,joint,mu+sd*ar,mu+sd*var],axis=-1))
    raw=np.stack(estimates,axis=1)
    mean=np.broadcast_to(mu[:,None],S)
    scale=np.broadcast_to(sd[:,None],S)
    check(raw.shape==S+(10,) and np.isfinite(raw).all(),'forecast')
    return mean,scale,raw


def prob(score):
    u=np.exp(score-np.max(score,axis=-1,keepdims=True))
    return u/u.sum(axis=-1,keepdims=True)


def blend(p,w):
    return np.sum(p*w,axis=-1)


class Bank:
    def __init__(self):
        self.past=deque(maxlen=28)
        self.loss=np.zeros(S+(12,))
        self.fixed=None
        self.next=0
        self.pending=None

    def predict(self,tick,experts):
        check(self.next==tick and self.pending is None,'premature')
        if self.past:
            recent=np.stack(self.past).mean(axis=0)
            leader=np.take_along_axis(experts,np.argmin(recent,axis=-1,keepdims=True),axis=-1)[...,0]
            fast=blend(experts,prob(-32.*recent))
        else:
            leader=fast=experts.mean(axis=-1)
        all_p=np.concatenate([experts,leader[...,None],fast[...,None]],axis=-1)
        w=prob(-.5*self.loss)
        if tick==64:self.fixed=w.copy()
        post=np.stack([all_p.mean(axis=-1),blend(all_p,w if tick<64 else self.fixed),
                       blend(all_p,prob(.5*self.loss)),blend(all_p,np.roll(w,3,axis=-1)),blend(all_p,w)],axis=-1)
        self.pending=all_p.copy()
        return all_p,w,post

    def learn(self,tick,outcome):
        check(self.pending is not None and tick==self.next and outcome.shape==S,'mismatched outcome')
        loss=(outcome[...,None]-self.pending)**2
        self.loss+=loss
        self.past.append(loss[...,:10])
        self.next+=1
        self.pending=None

def issue(repo,weights,root,private):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import encode
    m=cache_model(weights)
    check(m.expected==PARENT and m.width==1024 and m.layers==24,'model')
    data=Reader(streams(root))
    private.mkdir(parents=True,exist_ok=False)
    archive=private/'sealed.bin'
    events=Bank()
    state=None
    u=m.tensor('input_projection.weight')[:,:12].astype(float)
    check(np.max(abs(u.T@u-16*np.eye(12)))<1e-5 and not np.any(m.tensor('input_projection.bias')),'basis')
    parent=np.append(m.tensor('heads.PRED.weight')[0],m.tensor('heads.PRED.bias')[0]).astype('<f4')
    last=np.broadcast_to(parent,(42,1025))
    digests={k:sha256() for k in ('patch','scores','inputs','states','heads','memory','physical','targets')}
    written=changed=unchanged=0
    peak=0.
    clip_count=np.zeros(S+(len(METHODS),),dtype=np.int64)
    begin=time.monotonic()
    with TemporaryDirectory() as tmp:
        row_path=Path(tmp)/'row.f32'
        for j in range(N):
            x=data.prefix(j)
            mean,scale,raw=base(x)
            g=transform(raw,mean[...,None],scale[...,None])
            p,w,post=events.predict(j,clamp(g))
            feature=np.zeros((42,16),dtype='<f4')
            feature[:,:12]=(2*p-1).reshape(42,12)
            inputs=encode(np.concatenate([feature,feature],axis=0))[:,None]
            artifact=np.empty((42,1025),dtype='<f4')
            artifact[:,:-1]=(w.reshape(42,12)@u.T)/32.
            artifact[:,-1]=.5
            with row_path.open('wb') as f:
                f.write(artifact.tobytes())
                f.flush()
                os.fsync(f.fileno())
            rows=np.fromfile(row_path,dtype='<f4').reshape(42,1025)
            check(rows.tobytes()==artifact.tobytes(),'wrong row')
            written+=rows.nbytes
            delta=(rows.view('<u4')!=last.view('<u4')).sum(axis=1)
            changed+=int(delta.sum())
            unchanged+=int((delta==0).sum())
            last=rows
            if state is not None:
                state[:,:,42:,:]=.5
            hidden,heads,state=m.forward(inputs,state)
            check(m.last_digest==PARENT and len(m.used)==208 and state.shape==(24,2,84,1024),'model trace')
            acts=hidden[:,0].reshape(2,42,1024)
            out=np.sum(acts*rows[None,:,:-1],axis=2,dtype='<f4')+rows[None,:,-1]
            check(j or np.array_equal(out[0],out[1]),'reset initial')
            observed=out[::-1].T.reshape(S+(2,)).astype(float)
            peak=max(peak,float(np.max(abs(observed[...,1]-post[...,4]))))
            before=np.concatenate([g,p[...,10:],post,observed],axis=-1)
            clip_count+=(clamp(before)!=before).astype(np.int64)
            record=np.concatenate([mean[...,None],scale[...,None],raw,clamp(before)],axis=-1).astype('<f8')
            # The next source values are fetched only after record() writes and fsyncs the frame.
            y=data.record(j,record,archive)
            events.learn(j,transform(y,mean,scale))
            for k,v in [('patch',rows),('scores',w),('inputs',inputs),('states',state[:,:,:42]),
                        ('heads',np.concatenate(list(heads.values()),axis=2)),('memory',acts[0]),
                        ('physical',out),('targets',y)]:
                digests[k].update(v.tobytes())
            if j%50==0 or j==N-1:
                print(f'completed {j+1} in {time.monotonic()-begin:.2f}s',file=sys.stderr,flush=True)
    receipt=data.receipt()
    check(events.next==N and events.pending is None and sha(archive.read_bytes())==receipt['stream'],'finished')
    return dict(plan=PROTOCOL,source=META,implementation=sha(Path(__file__).read_bytes()),
                methods=METHODS,leads=LEADS,fields=FIELDS,model=m.receipt(),steps=N,
                issued=42*N,record_bytes=archive.stat().st_size,receipt=receipt,
                clipped=clip_count.tolist(),digest={k:v.hexdigest() for k,v in digests.items()},
                changed_scalars=changed,unchanged_rows=unchanged,row_bytes=written,
                peak_raw_physical_minus_analytic=peak,online=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ['repo','weights','inputs','private']:
        cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(issue(args.repo,args.weights,args.inputs,args.private),sort_keys=True,indent=2,allow_nan=False))
