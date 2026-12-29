"""Forecast the next recorded observations. Numerical release follows a synchronized frame."""
from collections import Counter, deque
from datetime import datetime,timedelta
from hashlib import sha1,sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import struct
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_bike_20261229'
ETT=HERE.parent/'learn_ett_20261229'
sys.path.insert(0,str(ETT))
from issue import (check,sha,np,cache_model,PARENT,clamp,transform,base,WINDOW,STRIDE,LEADS,
                   EXPERTS,prob,blend,HEADER)
from qhia import HIA,row,Q,centered,S as SCALE
PLAN='8f91420bf980e348d3bf9b34959cefc685510e7d8b20689f377f988dbecb019b'
SOURCES='fe8c70f4c3db94a4bdd9825606999750f9d1dc6aba513c4b2e87025f6bc98e82'
ISSUER='03921f0cb780bd624209993a61648a2aa1c31a16a69100f6b84b8065e644e896'
NATIVE='7cce0d4b26272627ed360e261d59a284d29431acce17f4df7f76bce5901c5bf1'
FIELDS=('temp','atemp','hum','windspeed','casual','registered','cnt')
S=(3,7)
N=668
METHODS=EXPERTS+('equal','frozen','misroute','opposite','hedge','analytic','native',
                'instant','smooth','hidden','direct','reset','reset_same','physical')
# Two scaling values, ten untransformed estimates, full-precision masses,
# reset and recurrent features, then the issued forecasts.
OFFSET=2+10+12+8+8
RECORD=S+(OFFSET+len(METHODS),)


def source(root):
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN,'plan')
    check(sha((OUT/'SOURCES.json').read_bytes())==SOURCES,'metadata')
    check(sha((ETT/'issue.py').read_bytes())==ISSUER and sha((ETT/'qhia.py').read_bytes())==NATIVE,'dependencies')
    pins=json.loads((OUT/'SOURCES.json').read_bytes())['mirrors']
    payload=[]
    for path,meta in zip(('hour.csv','lf.csv'),pins,strict=True):
        pin=next(e for e in meta['entries'] if e['path'].endswith('hour.csv'))
        raw=(root/path).read_bytes()
        check(len(raw)==pin['size'] and sha(raw)==pin['sha256'],'mirror')
        check(sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==pin['sha'],'object identity')
        payload.append(raw)
    check(payload[0].replace(b'\r',b'')==payload[1].replace(b'\r',b''),'mirror consistency')
    rows=payload[0].splitlines()
    fields=rows[0].decode('utf-8-sig').split(',')
    check(len(rows)==17380 and len(fields)==17 and fields[-7:]==list(FIELDS) and
          fields[:2]==['instant','dteday'] and fields[5]=='hr','layout')
    return rows[1:]


def date(value,hour):
    for style in ('%Y-%m-%d','%m/%d/%Y','%Y/%m/%d'):
        try:
            return datetime.strptime(value,style).replace(hour=int(hour))
        except ValueError:
            pass
    raise ValueError('calendar')


class Stream:
    def __init__(self,rows):
        self.rows=rows
        self.history=deque(maxlen=WINDOW)
        self.previous=None
        self.count=0
        self.step=0
        self.input=sha256()
        self.chain=sha256()
        self.seals=[]
        self.gaps=Counter()
        self.read(WINDOW)

    def read(self,n):
        check(self.count+n<=WINDOW+self.step*STRIDE and self.count+n<=17371,'unsealed')
        new=[]
        for k in range(self.count,self.count+n):
            data=self.rows[k]
            words=data.decode('ascii').split(',')
            check(len(words)==17 and int(words[0])==k+1,'order')
            t=date(words[1],words[5])
            if self.previous is not None:
                diff=(t-self.previous).total_seconds()/3600
                check(diff>=1 and diff.is_integer(),'clock')
                if diff>1:
                    self.gaps[int(diff)-1]+=1
            self.previous=t
            numeric=np.array([float(v) for v in words[2:]],dtype='<f8')
            check(np.isfinite(numeric).all(),'finite row')
            self.input.update(data+b'\n')
            new.append(numeric[-7:])
            self.history.append(numeric[-7:])
            self.count+=1
        return np.stack(new)

    def window(self,t):
        check(self.step==t and 0<=t<N and self.count==WINDOW+t*STRIDE,'clock')
        return np.stack(self.history)

    def settle(self,t,a,path):
        check(self.step==t and 0<=t<N and self.count==WINDOW+t*STRIDE,'stale')
        check(a.shape==RECORD and np.isfinite(a).all() and a.dtype==np.dtype('<f8'),'payload')
        check(np.array_equal(clamp(a[...,OFFSET:]),a[...,OFFSET:]),'range')
        raw=HEADER.pack(t,self.count,self.input.digest(),self.chain.digest())+a.tobytes()
        seal=sha256(raw).digest()
        with path.open('ab') as f:
            check(f.tell()==t*(len(raw)+32),'offset')
            check(f.write(raw+seal)==len(raw)+32,'frame')
            f.flush()
            os.fsync(f.fileno())
        self.seals.append(seal.hex())
        self.chain.update(seal)
        self.step+=1
        return self.read(STRIDE if self.step<N else max(LEADS))[np.asarray(LEADS)-1]

    def receipt(self,path):
        check(self.step==N and self.count==17371,'complete')
        return dict(count=self.count,remain=17379-self.count,gaps=dict(self.gaps),
                    occurrences=sum(self.gaps.values()),skipped=sum(k*v for k,v in self.gaps.items()),
                    prefix=self.input.hexdigest(),chain=self.chain.hexdigest(),seals=self.seals,
                    bytes=path.stat().st_size,stream=sha(path.read_bytes()))


def basic(x):
    check(x.shape==(WINDOW,7),'shape')
    # Reuse both identical lanes of the frozen ETT kernel. No second source is consulted.
    mu,sd,raw=base(np.stack([x,x]))
    for v in (mu,sd,raw):
        check(np.array_equal(v[0],v[1]),'single series')
    raw[0,2,:,2]=x[-25]
    return mu[0],sd[0],raw[0]


def solution(k,stats=None):
    n=len(k)
    ones=np.ones(n)
    def solve(active):
        ids=np.asarray(sorted(active))
        z=np.zeros(n)
        z[ids]=np.linalg.solve(k[np.ix_(ids,ids)],ones[ids])
        return z
    def certify(z):
        z=np.maximum(0.,z)
        if z.sum()<=0:return None
        w=z/z.sum()
        r=k@w
        rho=w@r
        err=max(float(rho-r.min()),float(abs(r[w>0]-rho).max()),abs(1-w.sum()))
        if err>1e-9:return None
        if stats is not None:
            stats['kkt_peak']=max(stats['kkt_peak'],float(err))
            stats['zeros']+=int(np.sum(w==0))
        return w
    active=set(range(n))
    seen=set()
    while active and tuple(sorted(active)) not in seen:
        seen.add(tuple(sorted(active)))
        z=solve(active)
        if z.min()< -1e-13:
            active.remove(int(z.argmin()))
            continue
        w=certify(z)
        if w is not None:
            if stats is not None:stats['most_subsets']=max(stats['most_subsets'],len(seen))
            return w
        i=int(np.argmin(k@z))
        active.add(i)
    if stats is not None:stats['exhaustive']+=1
    for mask in range(1,1<<n):
        z=solve({i for i in range(n) if (mask>>i)&1})
        if z.min()>=-1e-13:
            w=certify(z)
            if w is not None:return w
    raise ValueError('no KKT solution')


def simplex(k,stats=None):
    return np.stack([solution(a,stats) for a in k.reshape(-1,12,12)]).reshape(S+(12,))


class Bank:
    def __init__(self):
        self.past=deque(maxlen=28)
        self.k=np.broadcast_to(np.eye(12),S+(12,12)).copy()
        self.fixed=None
        self.stats=Counter(exhaustive=0)
        self.next=0
        self.pending=None
        self.previous=np.zeros(S)

    def forecast(self,t,p):
        check(t==self.next and self.pending is None,'unsettled')
        if self.past:
            loss=np.mean(np.stack(self.past),axis=0)
            leader=np.take_along_axis(p,loss.argmin(axis=-1,keepdims=True),axis=-1)[...,0]
            fast=blend(p,prob(-32*loss))
        else:leader=fast=p.mean(axis=-1)
        x=np.concatenate((p,leader[...,None],fast[...,None]),axis=-1)
        w=simplex(self.k,self.stats)
        if t==64:self.fixed=w.copy()
        other=np.maximum(2/12-w,0.)
        other=other/other.sum(axis=-1,keepdims=True)
        hedge=prob(-.5*(np.diagonal(self.k,axis1=-2,axis2=-1)-1))
        after=np.stack([x.mean(axis=-1),blend(x,w if t<64 else self.fixed),
                        blend(x,np.roll(w,3,axis=-1)),blend(x,other),blend(x,hedge),blend(x,w)],axis=-1)
        self.pending=x
        return x,w,after

    def learn(self,t,y,b):
        check(self.next==t and self.pending is not None and y.shape==b.shape==S,'update')
        e=self.pending-y[...,None]
        self.k+=e[...,None]*e[...,None,:]
        self.past.append(e[...,:10]**2)
        self.previous=y-b
        self.next+=1
        self.pending=None


class Readout:
    def __init__(self,n):
        self.v=np.zeros(S+(n,))
        self.g=np.broadcast_to(4*np.eye(n),S+(n,n)).copy()
        self.clipped=0

    def get(self):
        a=np.linalg.solve(self.g,self.v[...,None])[...,0]
        size=np.sum(abs(a),axis=-1,keepdims=True)
        self.clipped+=int(np.sum(size>.25))
        return a/np.maximum(4*size,1.)

    def learn(self,f,d):
        self.g+=f[...,None]*f[...,None,:]
        self.v+=f*d[...,None]


def hints(x,b,old):
    return np.clip(2*np.stack((x[...,0]-.5,x[...,3]-b,x[...,7]-b,old),axis=-1),-1.,1.)



def issue(repo,weights,inputs,private):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes,encode
    m=cache_model(weights)
    check(m.expected==PARENT and m.width==1024 and m.layers==24,'model')
    U=m.tensor('input_projection.weight')[:,4:16].astype(float)
    D=dct_modes(1024,np.arange(32,40)).T
    check(np.max(abs(D.T@D-np.eye(8)))<1e-10 and np.max(abs(D.T@U))<1e-5,'directions')
    prior=np.append(m.tensor('heads.PRED.weight')[0],m.tensor('heads.PRED.bias')[0]).astype('<f4')
    last=np.broadcast_to(prior,(3,21,1025))
    model_state=None
    data=Stream(source(inputs))
    private.mkdir(exist_ok=False,parents=True)
    path=private/'sealed.bin'
    book=Bank()
    readers={k:Readout(n) for k,n in [('instant',4),('smooth',8),('reset',8),('physical',8)]}
    first=row([1]*12)[0]
    lanes=[first]*21
    memory=np.zeros(S+(2,4))
    coefs=np.array([.5,.125])[:,None]
    digest={k:sha256() for k in ('masses','native','inputs','states','heads','memory','readout',
                                 'rows','physical','targets')}
    changed=np.zeros(3,dtype=np.int64)
    unchanged=np.zeros(3,dtype=np.int64)
    clipped=np.zeros(S+(len(METHODS),),dtype=np.int64)
    written=0
    largest=mass_peak=0.
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        rowpath=Path(tmp)/'live.f32'
        for t in range(N):
            history=data.window(t)
            mu,sd,raw=basic(history)
            g=transform(raw,mu[...,None],sd[...,None])
            x,w,after=book.forecast(t,clamp(g))
            h=np.empty(21,'<i8')
            for k,(candidate,values) in enumerate(zip(w.reshape(21,12),x.reshape(21,12),strict=True)):
                mass=row(np.maximum(candidate,2.**-80))[0]
                lanes[k]=api.move(lanes[k],mass)
                h[k]=api.read(lanes[k],centered(values))
            q=np.asarray(lanes,dtype='<u8')
            b=.5+h.reshape(S).astype(float)/SCALE
            mass_peak=max(mass_peak,float(np.max(abs(b-after[...,-1]))))
            r=hints(x,b,book.previous)
            memory+=coefs*(r[...,None,:]-memory)
            features={'instant':r,'smooth':memory.reshape(S+(8,))}
            beta={key:read.get() for key,read in readers.items()}
            patch=np.empty((3,21,1025),dtype='<f4')
            baseline=(q.astype(float)/Q@U.T)/32.
            patch[0,:,:-1]=baseline
            patch[1,:,:-1]=baseline+(beta['reset'].reshape(21,8)@D.T)/4.
            patch[2,:,:-1]=baseline+(beta['physical'].reshape(21,8)@D.T)/4.
            patch[:,:,-1]=.5
            with rowpath.open('wb') as f:
                check(f.write(patch.tobytes())==patch.nbytes,'write')
                f.flush()
                os.fsync(f.fileno())
            rows=np.fromfile(rowpath,dtype='<f4').reshape(3,21,1025)
            check(rows.tobytes()==patch.tobytes(),'readback')
            written+=rows.nbytes
            edits=(rows.view('<u4')!=last.view('<u4')).sum(axis=-1)
            unchanged+=(edits==0).sum(axis=-1)
            changed+=edits.sum(axis=-1)
            last=rows
            frame=np.concatenate((r,2*x-1),axis=-1).reshape(21,16).astype('<f4')
            batch=encode(np.tile(frame,(2,1)))[:,None]
            if model_state is not None:model_state[:,:,21:]=.5
            hidden,heads,model_state=m.forward(batch,model_state)
            check(m.last_digest==PARENT and len(m.used)==208 and model_state.shape==(24,2,42,1024),'backbone')
            acts=hidden[:,0].reshape(2,21,1024)
            f=((acts.astype(float)@D)/4.).reshape((2,*S,8))
            features['physical'],features['reset']=f[0],f[1]
            corrected=np.stack([b+blend(features[k],beta[k]) for k in ('instant','smooth','physical')],axis=-1)
            def read(s,j):
                return np.sum(acts[s]*rows[j,:,:-1],axis=-1,dtype='<f4')+rows[j,:,-1]
            phys=np.stack((read(0,0),read(1,1),read(1,2),read(0,2)),axis=-1).reshape(S+(4,))
            check(t or np.all(phys==phys[...,:1]),'identity at start')
            largest=max(largest,float(np.max(abs(phys[...,-1]-corrected[...,-1]))))
            pred=np.concatenate([g,x[...,10:],after,b[...,None],corrected,phys],axis=-1)
            clipped+=(clamp(pred)!=pred).astype(np.int64)
            sealed=np.concatenate([mu[...,None],sd[...,None],raw,w,f[1],f[0],clamp(pred)],axis=-1).astype('<f8')
            y=data.settle(t,sealed,path)
            actual=transform(y,mu,sd)
            for key,reader in readers.items():reader.learn(features[key],actual-b)
            book.learn(t,actual,b)
            for key,item in [('masses',q),('native',h),('inputs',batch),('states',model_state[:,:,:21]),
                             ('heads',np.concatenate(list(heads.values()),axis=2)),('memory',acts),
                             ('readout',np.concatenate(list(beta.values()),axis=-1)),('rows',rows),
                             ('physical',phys),('targets',y)]:
                digest[key].update(item.tobytes())
            if t%100==0 or t+1==N:print('sealed',t+1,file=sys.stderr,flush=True)
        stats=dict(api.stats)
        api.stats.clear()
        for k,p in enumerate(lanes):lanes[k]=api.move(p,first)
        check(lanes==[first]*21 and book.next==N and book.pending is None,'restore')
        return dict(plan=PLAN,sources=SOURCES,issuer=sha(Path(__file__).read_bytes()),methods=METHODS,fields=FIELDS,
                    leads=LEADS,steps=N,issued=N*21,model=m.receipt(),receipt=data.receipt(path),
                    row_order=['direct','reset','physical'],row_bytes=written,changed_scalars=changed.tolist(),
                    unchanged_rows=unchanged.tolist(),max_raw_hidden_gap=largest,max_native_gap=mass_peak,
                    digest={k:v.hexdigest() for k,v in digest.items()},clipped=clipped.tolist(),
                    readout_shrinks={k:v.clipped for k,v in readers.items()},kkt=dict(book.stats),
                    native=dict(read=api.rinfo,write=api.winfo,update=stats,restore=dict(api.stats),restored=21),
                    production=False,online=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private'):
        cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(issue(args.repo,args.weights,args.inputs,args.private),
                     indent=2,sort_keys=True,allow_nan=False))
