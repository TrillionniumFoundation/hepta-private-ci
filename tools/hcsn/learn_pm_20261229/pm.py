"""Release PM observations only after the preceding forecast set is written and synced."""
from collections import Counter,deque
from datetime import datetime,timedelta
from hashlib import sha1,sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_pm_20261229'
BIKE=HERE.parent/'learn_bike_20261229'
sys.path.insert(0,str(BIKE))
from bike import (ETT,ISSUER,NATIVE,PARENT,check,np,sha,cache_model,clamp,transform,
                  HEADER,HIA,Q,SCALE,centered,row,basic,WINDOW,STRIDE,LEADS,
                  EXPERTS,prob,blend,solution,hints)
PLAN='81344b259e4b39d8a97c3b3dbb977c8ce9cff72759cf04fb402652c2a804e6cb'
SOURCES='bce3cbd49b7d309e8b3cfc7f993eb3582d402a86ead22c30302d8814adb09d6e'
BIKE_SHA='db3dc0cea8ed40e063abf6bef2d01fbfea7c6089d1062331af707df0cd8d221b'
FIELDS=('pm2.5','DEWP','TEMP','PRES','Iws','Is','Ir')
HEADER_ROW=['No','year','month','day','hour',*FIELDS[:4],'cbwd',*FIELDS[4:]]
MISSING={'','na','n/a','nan','null','none'}
N=1726
END=WINDOW+STRIDE*(N-1)+max(LEADS)
METHODS=EXPERTS+('equal','frozen','misroute','opposite','hedge','analytic','native',
                'old','hourly','combined','surrogate','hidden','plain','reset','reset_same','physical')
BRANCHES=('surrogate','reset','physical')
OFFSET=71
RECORD=(3,OFFSET+len(METHODS))


def source(root):
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN and sha((OUT/'SOURCES.json').read_bytes())==SOURCES,'plan')
    check(sha((BIKE/'bike.py').read_bytes())==BIKE_SHA and sha((ETT/'qhia.py').read_bytes())==NATIVE
          and sha((ETT/'issue.py').read_bytes())==ISSUER,'dependencies')
    mirrors=json.loads((OUT/'SOURCES.json').read_bytes())['mirrors']
    files=[]
    for name,e in zip(('source_a.csv','source_b.csv'),mirrors,strict=True):
        payload=(root/name).read_bytes()
        check(len(payload)==e['bytes'] and sha(payload)==e['sha256'],'content')
        check(sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload).hexdigest()==e['sha'],'blob')
        files.append(payload)
    check(files[0]==files[1],'mirrors')
    rows=files[0].splitlines()
    check(len(rows)==43825 and rows[0].decode('utf-8-sig').split(',')==HEADER_ROW,'layout')
    return rows[1:]


class Reader:
    def __init__(self,rows):
        self.rows=rows
        self.window=deque(maxlen=WINDOW)
        self.step=0
        self.count=0
        self.previous=None
        self.last=np.zeros(7)
        self.valid=np.zeros(7,dtype=bool)
        self.missing=np.zeros(7,dtype='i8')
        self.default=np.zeros_like(self.missing)
        self.run=np.zeros_like(self.missing)
        self.longest=np.zeros_like(self.missing)
        self.prefix=sha256()
        self.chain=sha256()
        self.seals=[]
        self.read(WINDOW)

    def read(self,n):
        check(0<n and self.count+n<=min(END,WINDOW+STRIDE*self.step),'future read')
        result=[]
        observed=[]
        for j in range(self.count,self.count+n):
            raw=self.rows[j]
            fields=raw.decode('ascii').split(',')
            check(len(fields)==13 and int(fields[0])==j+1,'sequence')
            stamp=datetime(*map(int,fields[1:5]))
            check(self.previous is None or stamp==self.previous+timedelta(hours=1),'hour')
            self.previous=stamp
            words=[v.strip() for v in fields[5:9]+fields[10:]]
            known=np.array([v.lower() not in MISSING for v in words])
            for i,word in enumerate(words):
                if known[i]:self.last[i]=float(word)
            check(np.isfinite(self.last).all(),'finite')
            self.missing+=~known
            self.valid|=known
            self.default+=~self.valid
            self.run=(self.run+1)*(~known)
            self.longest=np.maximum(self.longest,self.run)
            self.prefix.update(raw+b'\n')
            self.window.append(self.last.copy())
            self.count+=1
            # A masked placeholder is never scored or used to update label statistics.
            result.append(self.last[0] if known[0] else 0.)
            observed.append(known[0])
        return np.array(result,dtype='<f8'),np.array(observed,dtype=bool)

    def visible(self,j):
        check(0<=j<N and j==self.step and self.count==WINDOW+j*STRIDE,'position')
        return np.stack(self.window)

    def settle(self,j,p,path):
        check(0<=j<N and j==self.step and self.count==WINDOW+j*STRIDE,'seal')
        check(p.dtype==np.dtype('<f8') and p.shape==RECORD and np.isfinite(p).all(),'payload')
        check(np.array_equal(p[:,OFFSET:],clamp(p[:,OFFSET:])),'range')
        body=HEADER.pack(j,self.count,self.prefix.digest(),self.chain.digest())+p.tobytes()
        stamp=sha256(body).digest()
        with path.open('ab') as f:
            check(f.tell()==j*(len(body)+32),'stream offset')
            check(f.write(body+stamp)==len(body)+32,'frame')
            f.flush()
            os.fsync(f.fileno())
        self.chain.update(stamp)
        self.seals.append(stamp.hex())
        self.step+=1
        y,mask=self.read(STRIDE if self.step<N else max(LEADS))
        i=np.array(LEADS)-1
        return y[i],mask[i]

    def receipt(self,path):
        check(self.count==END and self.step==N,'finish')
        return dict(count=self.count,remain=43824-self.count,missing=self.missing.tolist(),
                    default=self.default.tolist(),longest=self.longest.tolist(),
                    chain=self.chain.hexdigest(),prefix=self.prefix.hexdigest(),
                    bytes=path.stat().st_size,stream=sha(path.read_bytes()),seals=self.seals)


class Credit:
    def __init__(self):
        self.recent=[deque(maxlen=28) for _ in LEADS]
        self.k=np.stack([np.eye(12) for _ in LEADS])
        self.fixed=[None]*3
        self.valid=np.zeros(3,'i8')
        self.previous=np.zeros(3)
        self.stats=Counter(exhaustive=0)
        self.next=0
        self.pending=None

    def forecast(self,j,p):
        check(j==self.next and self.pending is None and p.shape==(3,10),'causal')
        x=np.empty((3,12))
        x[:,:10]=p
        w=np.empty_like(x)
        after=np.empty((3,6))
        for i in range(3):
            h=self.recent[i]
            if h:
                a=np.mean(np.stack(h),axis=0)
                x[i,10]=p[i,a.argmin()]
                x[i,11]=blend(p[i],prob(-32*a))
            else:x[i,10:]=p[i].mean()
            v=solution(self.k[i],self.stats)
            w[i]=v
            if self.valid[i]==64 and self.fixed[i] is None:self.fixed[i]=v.copy()
            frozen=self.fixed[i] if self.valid[i]>=64 else v
            anti=np.maximum(1/6-v,0.)
            hedge=prob(-.5*(np.diagonal(self.k[i])-1.))
            after[i]=[x[i].mean(),x[i]@frozen,x[i]@np.roll(v,3),x[i]@(anti/anti.sum()),x[i]@hedge,x[i]@v]
        self.pending=x
        return x,w,after

    def learn(self,j,y,b,mask):
        check(j==self.next and self.pending is not None and mask.shape==(3,),'settle')
        self.previous.fill(0.)
        for i in np.flatnonzero(mask):
            e=self.pending[i]-y[i]
            self.k[i]+=np.outer(e,e)
            self.recent[i].append(e[:10]**2)
            self.valid[i]+=1
            self.previous[i]=y[i]-b[i]
        self.pending=None
        self.next+=1


def cov(a,b):
    return a[...,None]*b[...,None,:]


def cap(x):
    return x/np.maximum(1.,4*abs(x).sum(axis=-1,keepdims=True))


class Increment:
    def __init__(self):
        self.cross=np.zeros((3,16,8))
        self.f=np.stack([4*np.eye(8) for _ in LEADS])
        self.d=np.zeros((3,8))
        self.top=np.full(3,1/256.)
        self.bottom=np.full(3,1/128.)

    def estimate(self,A,u):
        P=np.linalg.solve(A,self.cross)
        ct=self.cross.transpose(0,2,1)
        g=self.f-ct@P
        rhs=self.d[...,None]-ct@u[...,None]
        gamma=cap(np.linalg.solve(g,rhs)[...,0])
        alpha=np.clip(self.top/self.bottom,0.,1.)
        return P,gamma,alpha

    def close(self,m,f,residual,y_minus_M,delta,mask):
        self.cross[mask]+=cov(m[mask],f[mask])
        self.f[mask]+=cov(f[mask],f[mask])
        self.d[mask]+=f[mask]*residual[mask,None]
        self.top[mask]+=delta[mask]*y_minus_M[mask]
        self.bottom[mask]+=delta[mask]**2


class Corrections:
    def __init__(self):
        self.A=np.stack([4*np.eye(16) for _ in LEADS])
        self.v=np.zeros((3,16))
        self.older=np.zeros((3,2,4))
        self.hour=np.zeros((2,4))
        self.branches=[Increment() for _ in BRANCHES]
        self.next=0
        self.pending=None

    def start(self,t,r,hours,b):
        check(t==self.next and self.pending is None,'pending correction')
        rates=np.array([.5,.125])[:,None]
        self.older+=rates*(r[:,None]-self.older)
        for frame in hours:self.hour+=rates*(frame-self.hour)
        m=np.concatenate([self.older.reshape(3,8),np.tile(self.hour.reshape(1,8),(3,1))],axis=-1)
        cheap=np.empty((3,3))
        for j,s in enumerate([slice(0,8),slice(8,16),slice(None)]):
            u=np.linalg.solve(self.A[:,s,s],self.v[:,s,None])[...,0]
            beta=cap(u)
            cheap[:,j]=b+blend(beta,m[:,s])
        estimates=[branch.estimate(self.A,u) for branch in self.branches]
        surrogate=np.tile(np.r_[self.hour[0]-self.hour[1],abs(hours[-1]-self.hour[1])],(3,1))
        self.pending=(m,cheap,estimates,surrogate,b)
        return m,cheap,estimates,beta

    def predictions(self,reset,physical):
        check(self.pending is not None and len(self.pending)==5,'pending')
        m,cheap,est,extra,b=self.pending
        features=[extra,reset,physical]
        alpha=np.empty((3,3))
        delta=np.empty((3,3))
        for j,(f,(P,g,a)) in enumerate(zip(features,est,strict=True)):
            delta[:,j]=blend(g,f-(m[:,None,:]@P)[:,0])
            alpha[:,j]=a
        self.pending=(m,cheap[:,2],features,b,delta,alpha)
        return extra,alpha,delta,cheap[:,2:3]+delta*alpha

    def close(self,t,y,mask):
        check(self.next==t and self.pending is not None and len(self.pending)==6,'prediction')
        m,M,features,b,delta,_=self.pending
        r=y-b
        for j,op in enumerate(self.branches):
            op.close(m,features[j],r,y-M,delta[:,j],mask)
        self.A[mask]+=cov(m[mask],m[mask])
        self.v[mask]+=m[mask]*r[mask,None]
        self.next+=1
        self.pending=None



def row_block(q,U,D,m,estimates,beta):
    core=q.astype(float)/Q@U.T/32.
    rows=np.empty((3,3,1025),dtype='<f4')
    rows[0,:,:-1]=core
    rows[0,:,-1]=.5+blend(beta,m)
    for i,(P,g,a) in enumerate(estimates[1:],1):
        applied=a[:,None]*g
        rows[i,:,:-1]=core+(applied@D.T)/4
        remainder=beta-(P@applied[...,None])[...,0]
        rows[i,:,-1]=.5+blend(remainder,m)
    return rows


def issue(repo,weights,inputs,private):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes,encode
    model=cache_model(weights)
    check(model.expected==PARENT and model.layers==24 and model.width==1024,'parent')
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    D=dct_modes(1024,np.arange(32,40)).T
    parent=np.append(model.tensor('heads.PRED.weight')[0],model.tensor('heads.PRED.bias')[0]).astype('<f4')
    last=np.broadcast_to(parent,(3,3,1025))
    reader=Reader(source(inputs))
    private.mkdir(exist_ok=False,parents=True)
    path=private/'sealed.bin'
    state=None
    credit=Credit()
    controller=Corrections()
    start=row([1.]*12)[0]
    lanes=[start]*3
    changed=np.zeros(3,'i8')
    unchanged=np.zeros(3,'i8')
    zero=np.zeros((3,3),'i8')
    full=zero.copy()
    clipped=np.zeros((3,len(METHODS)),'i8')
    written=0
    physical_gap=native_gap=0.
    digests={k:sha256() for k in ('masses','native','rows','physical','inputs','states','heads','memory',
                                  'targets','masks','corrections')}
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        patch=Path(tmp)/'row.f32'
        for j in range(N):
            history=reader.visible(j)
            center,scale,forecasts=basic(history)
            mu=center[:,0]
            sd=scale[:,0]
            raw=forecasts[:,0]
            g=transform(raw,mu[:,None],sd[:,None])
            x,w,post=credit.forecast(j,clamp(g))
            h=np.empty(3,dtype='<i8')
            for i in range(3):
                target=row(np.maximum(w[i],2.**-80))[0]
                lanes[i]=api.move(lanes[i],target)
                h[i]=api.read(lanes[i],centered(x[i]))
            q=np.array(lanes,dtype='<u8')
            b=.5+h.astype(float)/SCALE
            native_gap=max(native_gap,float(np.max(abs(post[:,-1]-b))))
            hourly=(2*transform(history[-25:],center[0],scale[0])-1)[:,[0,1,2,4]]
            r=hints(x,b,credit.previous)
            m,cheap,estimates,beta=controller.start(j,r,hourly,b)
            desired=row_block(q,U,D,m,estimates,beta)
            with patch.open('wb') as f:
                check(f.write(desired.tobytes())==desired.nbytes,'materialized')
                f.flush()
                os.fsync(f.fileno())
            rows=np.fromfile(patch,dtype='<f4').reshape(3,3,1025)
            check(rows.tobytes()==desired.tobytes(),'readback')
            written+=rows.nbytes
            edits=(rows.view('<u4')!=last.view('<u4')).sum(axis=-1)
            changed+=edits.sum(axis=-1)
            unchanged+=(edits==0).sum(axis=-1)
            last=rows
            frame=np.zeros((3,25,16),dtype='<f4')
            frame[:,:,:4]=hourly
            frame[:,-1,4:]=2*x-1
            batch=encode(frame)
            hidden,heads,state=model.forward(batch,state)
            check(model.last_digest==PARENT and len(model.used)==208 and state.shape==(24,2,3,1024),'physical')
            reset,rheads,_=model.forward(batch[:,-1:].copy(),None)
            check(model.last_digest==PARENT and len(model.used)==208,'reset')
            acts=np.stack([hidden[:,-1],reset[:,-1]])
            features=acts.astype(float)@D/4.
            extra,alpha,delta,nominal=controller.predictions(features[1],features[0])
            zero+=(alpha==0)
            full+=(alpha==1)
            def score(s,k):
                return np.sum(acts[s]*rows[k,:,:-1],axis=-1,dtype='<f4')+rows[k,:,-1]
            output=np.stack([score(0,0),score(1,1),score(1,2),score(0,2)],axis=-1)
            physical_gap=max(physical_gap,float(np.max(abs(output[:,3]-nominal[:,2]))))
            pred=np.column_stack([g,x[:,10:],post,b,cheap,nominal[:,[0,2]],output])
            clipped+=(pred!=clamp(pred)).astype('i8')
            record=np.column_stack([mu,sd,raw,w,m,features[1],features[0],extra,alpha,delta,
                                    cheap[:,2],clamp(pred)]).astype('<f8')
            observed,mask=reader.settle(j,record,path)
            y=transform(observed,mu,sd)
            controller.close(j,y,mask)
            credit.learn(j,y,b,mask)
            for k,v in [('masses',q),('native',h),('rows',rows),('physical',output),('inputs',batch),
                        ('states',state),('memory',acts),('targets',observed),('masks',mask),
                        ('corrections',np.column_stack([m,alpha,delta]))]:
                digests[k].update(v.tobytes())
            for group in (heads,rheads):digests['heads'].update(np.concatenate(list(group.values()),axis=2).tobytes())
            if j%100==0 or j+1==N:print('sealed',j+1,file=sys.stderr,flush=True)
        stats=dict(api.stats)
        api.stats.clear()
        for k,p in enumerate(lanes):lanes[k]=api.move(p,start)
        check(lanes==[start]*3 and credit.next==controller.next==N,'complete')
        return dict(plan=PLAN,sources=SOURCES,issuer=sha(Path(__file__).read_bytes()),receipt=reader.receipt(path),
                    model=model.receipt(),steps=N,full_passes=2*N,frames=N*3*26,issued=3*N,valid=credit.valid.tolist(),
                    skipped=(N-credit.valid).tolist(),fields=FIELDS,leads=LEADS,methods=METHODS,
                    materialized_bytes=written,changed_scalars=changed.tolist(),unchanged_rows=unchanged.tolist(),
                    row_order=['plain','reset','physical'],branch_order=BRANCHES,alpha_zero=zero.tolist(),
                    alpha_one=full.tolist(),clipped=clipped.tolist(),kkt=dict(credit.stats),
                    max_native_gap=native_gap,max_raw_hidden_gap=physical_gap,
                    digest={k:v.hexdigest() for k,v in digests.items()},
                    native=dict(read=api.rinfo,write=api.winfo,update=stats,restore=dict(api.stats),restored=3),
                    production=False,online=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','weights','inputs','private'):cli.add_argument(key,type=Path)
    a=cli.parse_args()
    print(json.dumps(issue(a.repo,a.weights,a.inputs,a.private),sort_keys=True,indent=2,allow_nan=False))
