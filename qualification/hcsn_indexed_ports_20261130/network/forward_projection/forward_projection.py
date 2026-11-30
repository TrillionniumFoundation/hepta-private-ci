"""Train all four affine maps sequentially using prospective firing targets or published forward projection."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time
from zipfile import ZipFile
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.special import expit,ndtr

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent));sys.path.insert(0,str(root.parent.parent/'lamperti/mosi'))
from native_credit import NativeReceiver
try:
    from mosi_ridge import features
except ImportError:
    from ridge import features

SEEDS=(38071,38113,38287)
ARMS=('price_rate','price_FP','brownian_rate','tanh_rate','frozen_price','linear','price_BP')
WIDTH=48


def prepare(task,path,stage):
    if task=='har':
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!='c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031':
            raise ValueError('unexpected official UCI HAR archive')
        with ZipFile(io.BytesIO(raw)) as outer:
            packed=outer.read('UCI HAR Dataset.zip')
        with ZipFile(io.BytesIO(packed)) as source:
            def panel(part):
                def file(key):
                    return np.loadtxt(io.BytesIO(source.read(f'UCI HAR Dataset/{part}/{key}_{part}.txt')))
                return file('X'),file('y').astype(int)-1,file('subject').astype(int)
            x,y,group=panel('train');val=np.isin(group,np.unique(group)[-4:])
            train=(x[~val],y[~val],group[~val]);other=panel('test') if stage=='test' else (x[val],y[val],group[val])
    else:
        with np.load(path) as src:
            x=features(src)['all'];p=src['partition'];gr=src['videos'];yt=src['y']
            tr=p==0;ho=p==(2 if stage=='test' else 1)
            train=(x[tr],yt[tr].astype('f8'),gr[tr]);other=(x[ho],yt[ho].astype('f8'),gr[ho])
    xt,yt,gt=train;xh,yh,gh=other
    assert not set(gt)&set(gh)
    mean=xt.mean(0);std=np.maximum(xt.std(0),1e-6);cap=6. if task=='har' else 8.
    return [(np.clip((x-mean)/std,-cap,cap).astype('f8'),y,g) for x,y,g in (train,other)],mean,std


class Transfer:
    def __init__(self,table,kind):
        self.kind=kind;self.B=table['boundary'];self.s=np.linspace(-15,15,30001)
        if kind=='tanh':
            self.value=np.tanh(self.s);return
        cell=NativeReceiver(table,'native');margin=.12+.56*expit(-self.s)
        length=cell.z(margin) if kind=='price' else margin*cell.z(.4)/.4
        def hit(z):return ndtr(.25-z)+np.exp(.5*z)*ndtr(-z-.25)
        edge=np.array([.68,.12]);lo,hi=hit(cell.z(edge) if kind=='price' else edge*cell.z(.4)/.4)
        self.value=2*(hit(length)-lo)/(hi-lo)-1
        if np.diff(self.value).min()<=0:raise ArithmeticError('noninvertible response')

    def forward(self,s):
        return np.interp(s,self.s,self.value)

    def derivative(self,s):
        ix=np.clip(((s+15)*1000).astype(int),0,len(self.s)-2)
        return np.where(abs(s)<15,(self.value[ix+1]-self.value[ix])*1000,0.)

    def inverse(self,h):
        return np.interp(h,self.value,self.s)

    def cold_price(self,s,table):
        cell=NativeReceiver(table,'native');sent=self.B/(1+.12+.56*expit(-s));margin=self.B/sent-1
        z=cell.z(margin)
        def f(x):return ndtr(.25-x)+np.exp(.5*x)*ndtr(-x-.25)
        lo,hi=f(cell.z(np.array([.68,.12])))
        return 2*(f(z)-lo)/(hi-lo)-1


def solve_ridge(x,t,l):
    xm=x.mean(0);tm=t.mean(0);a=x-xm;b=t-tm;n=len(a)
    gram=a.T@a;gram.flat[::len(gram)+1]+=n*l
    w=cho_solve(cho_factor(gram,check_finite=False),a.T@b,check_finite=False)
    return w,tm-xm@w


def target(task,y):
    if task=='har':return np.eye(6)[y]
    return y[:,None]/2.


def quality(task,y,p):
    return (float(1-(p.argmax(1)==y).mean()) if task=='har' else float(abs(y-2*p[:,0]).mean()))


def forward(x,weights,c):
    h=x
    for w,b in weights[:-1]:h=c.forward(h@w+b)
    return h@weights[-1][0]+weights[-1][1]


def initial(x,t,seed):
    rng=np.random.default_rng(seed);prev=x.shape[1];bank=[]
    for i in range(3):
        q=rng.normal(size=(prev,WIDTH))/np.sqrt(prev)
        u=rng.normal(size=(t.shape[1],WIDTH))
        bank.append((q,u));prev=WIDTH
    return bank


def local_fit(x,t,arm,c,bank,l,amount):
    wlist=[];h=x;norms=[];rec=[]
    if arm=='linear':
        return [solve_ridge(x,t,l)],[],[]
    for q,u in bank:
        # The source projects the label as well as the current representation.
        prior=h@q;label=t@u
        if arm=='frozen_price':w,b=q,np.zeros(WIDTH)
        else:
            if arm=='price_FP':v=(1-amount)*np.tanh(prior)+amount*np.tanh(label)
            else:v=c.inverse((1-amount)*c.forward(prior)+amount*c.forward(label))
            w,b=solve_ridge(h,v,l)
            rec.append(float(np.sqrt(np.mean((h@w+b-v)**2))))
        norms.append(float(np.linalg.norm(w-q)));wlist.append((w,b));h=c.forward(h@w+b)
    wlist.append(solve_ridge(h,t,l))
    return wlist,norms,rec


def bp(x,t,xv,yv,task,c,bank,seed):
    rng=np.random.default_rng(seed+974)
    w=[(q.copy(),np.zeros(WIDTH)) for q,_ in bank]+[(rng.normal(size=(WIDTH,t.shape[1]))/np.sqrt(WIDTH),np.zeros(t.shape[1]))]
    params=[v for pair in w for v in pair];m=[np.zeros_like(v) for v in params];v2=[np.zeros_like(v) for v in params]
    opts=[];best=None;selected=None;check=None
    for step in range(1,351):
        ids=rng.choice(len(x),80,replace=True);h=x[ids];hs=[h];zs=[]
        for matrix,bias in w[:-1]:
            z=h@matrix+bias;zs.append(z);h=c.forward(z);hs.append(h)
        pred=h@w[-1][0]+w[-1][1];dy=2*(pred-t[ids])/pred.size;grads=[]
        for layer in range(len(w)-1,-1,-1):
            grads.extend([dy.sum(0),hs[layer].T@dy])
            if layer:dy=(dy@w[layer][0].T)*c.derivative(zs[layer-1])
        grads.reverse()
        if step==1:
            direction=rng.normal(size=params[0].shape);direction/=np.linalg.norm(direction);e=2e-5
            def value():return np.mean((forward(x[ids],w,c)-t[ids])**2)
            params[0]+=e*direction;plus=value();params[0]-=2*e*direction;minus=value();params[0]+=e*direction
            check=dict(analytic=float((grads[0]*direction).sum()),numeric=(plus-minus)/(2*e))
        for p,g,m1,m2 in zip(params,grads,m,v2):
            m1*=.9;m1+=.1*g;m2*=.999;m2+=.001*g*g
            p-=.001*(m1/(1-.9**step))/(np.sqrt(m2/(1-.999**step))+1e-8)
        if step in (50,150,350):
            err=quality(task,yv,forward(xv,w,c));opts.append(dict(step=step,error=err))
            if best is None or err<best:
                best=err;selected=[(a.copy(),b.copy()) for a,b in w]
    return selected,dict(candidates=opts,selected=min(opts,key=lambda z:z['error']),first_directional=check)


def run(a):
    P=json.loads(a.table.read_bytes());(train,other),mu,sd=prepare(a.task,a.data,a.stage);x,y,gr=train;xh,yh,gh=other
    out=a.out;out.mkdir(exist_ok=True,parents=True);raw=target(a.task,y);bank=initial(x,raw,a.seed);arrays={};stats={};path=out/f'{a.task}-{a.seed}.npz'
    doc=out/f'{a.task}-{a.seed}.dev.json'
    if a.stage=='test':
        seal=json.loads(doc.read_bytes())
        if hashlib.sha256(path.read_bytes()).hexdigest()!=seal['weights_sha256']:raise ValueError('weights changed')
        archive=np.load(path)
    times={};predictions={'group':gh,'label':yh}
    for arm in ARMS:
        kind='brownian' if arm=='brownian_rate' else 'tanh' if arm=='tanh_rate' else 'price'
        c=Transfer(P,kind);start=time.perf_counter()
        if a.stage=='test':
            weights=[(archive[f'{arm}_{i}_w'],archive[f'{arm}_{i}_b']) for i in range(1 if arm=='linear' else 4)]
            pr=forward(xh,weights,c);predictions[arm]=pr;stats[arm]=dict(error=quality(a.task,yh,pr))
            if arm in ('price_rate','price_FP','price_BP','frozen_price'):
                h=xh[:92];approx=h.copy();cold_err=[]
                for w,b in weights[:-1]:
                    h=c.cold_price(h@w+b,P);approx=c.forward(approx@w+b);cold_err.append(float(abs(h-approx).max()))
                stats[arm]['cold_wall_score_error']=float(abs(h@weights[-1][0]+weights[-1][1]-pr[:len(h)]).max())
                stats[arm]['cold_wall_layer_error']=cold_err
            continue
        if arm=='price_BP':weights,stats[arm]=bp(x,raw,xh,yh,a.task,c,bank,a.seed)
        else:
            options=[];best=None;weights=None
            for l in (.0001,.01):
                for amount in ((.25,.65) if arm not in ('linear','frozen_price') else (.25,)):
                    fit,ns,errs=local_fit(x,raw,arm,c,bank,l,amount);pr=forward(xh,fit,c)
                    error=quality(a.task,yh,pr);options.append(dict(l=l,amount=amount,error=error,write_norms=ns,local_RMSE=errs))
                    if best is None or error<best:best=error;weights=fit
            stats[arm]=dict(candidates=options,selected=min(options,key=lambda h:h['error']))
        times[arm]=time.perf_counter()-start
        for j,(w,b) in enumerate(weights):arrays[f'{arm}_{j}_w']=w;arrays[f'{arm}_{j}_b']=b
    if a.stage=='fit':
        arrays['center']=mu;arrays['std']=sd;np.savez_compressed(path,**arrays)
        result=dict(task=a.task,seed=a.seed,training=len(y),validation=len(yh),train_groups=np.unique(gr).tolist(),
            validation_groups=np.unique(gh).tolist(),timing_including_selection=times,arms=stats,
            weights_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        doc.write_text(json.dumps(result,indent=2)+'\n')
    else:
        np.savez_compressed(out/f'{a.task}-{a.seed}.pred.npz',**predictions)
        result=dict(seed=a.seed,task=a.task,samples=len(yh),groups=np.unique(gh).tolist(),arms=stats)
        (out/f'{a.task}-{a.seed}.test.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['fit','test']);p.add_argument('task',choices=['har','mosi'])
    for arg in ['data','table','out']:p.add_argument(arg,type=Path)
    p.add_argument('seed',type=int);run(p.parse_args())
