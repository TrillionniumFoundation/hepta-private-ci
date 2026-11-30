"""First-event likelihood on existing Allen current-clamp windows using a pretabulated true diffusion."""
import argparse
import hashlib
import json
from pathlib import Path
from dataclasses import replace
import numpy as np
from scipy.linalg.lapack import dgttrf,dgttrs
from scipy.optimize import minimize
from scipy.special import expit
from excitable import Excitable,NativeReceiver


ARMS=('excitable','stable_OU','constant','flat_excitable','hazard')
def prepare(path):
    data=json.loads(path.read_bytes());X=[];Y=[];ids=[]
    for person,row in sorted(data.items()):
        for sample in row['rows']:
            X.append(sample[:5]);times=sample[5]
            if times and (min(times)<0 or min(times)>80.00000001):raise ValueError('out of window')
            y=min(7,int(min(times)//10)) if times else 8
            Y.append(y);ids.append(person)
    return np.array(X),np.array(Y),np.array(ids)


def cdf_grid(arm,process,n=1200,steps=640):
    hi=14.;z=np.linspace(0,hi,n+1);h=z[1];dt=1/steps
    drift=process.g(z[1:-1])
    if arm=='stable_OU':drift=process.down*(process.rest-z[1:-1])
    if arm=='constant':drift=np.full(n-1,-.25)
    dlo=.5*process.noise**2/h**2-drift/(2*h)
    dhi=.5*process.noise**2/h**2+drift/(2*h)
    if min(dlo.min(),dhi.min())<=0:raise ValueError('nonpositive difference rates')
    diag=-(dlo+dhi);diag[-1]+=dhi[-1]
    a=dgttrf(-.5*dt*dlo[1:],1-.5*dt*diag,-.5*dt*dhi[:-1])
    if a[-1]!=0:raise ArithmeticError('factorization')
    def solve(rhs):
        v,info=dgttrs(*a[:-1],rhs)
        if info:raise ArithmeticError(info)
        return v
    def apply(u):
        y=diag*u;y[:-1]+=dhi[:-1]*u[1:];y[1:]+=dlo[1:]*u[:-1]
        return y
    u=np.zeros(n-1);p=np.zeros((n+1,8));p[0]=1.
    for i in range(1,steps+1):
        if i==1:
            for _ in range(2):
                tmp=u.copy();tmp[0]+=.5*dt*dlo[0];u=solve(tmp)
        else:
            y=u+.5*dt*apply(u);y[0]+=dt*dlo[0];u=solve(y)
        if i%(steps//8)==0:p[1:-1,i//(steps//8)-1]=u;p[-1]=p[-2]
    if p.min() < -1e-8 or p.max()>1+1e-8 or np.diff(p,axis=1).min() < -2e-8:
        raise ArithmeticError('CDF consistency')
    return z,np.clip(p,0.,1.)


def features(x,center=None,scale=None):
    vals=x.copy();vals[:,0]=np.log1p(vals[:,0])
    if center is None:center=vals.mean(0);scale=np.maximum(vals.std(0),1e-10)
    return np.column_stack([np.ones(len(x)),(vals-center)/scale]),center,scale


def predict(arm,beta,x,mat,cell,grids):
    if arm=='hazard':
        # An additive logit offset for each observation interval and shared covariates.
        hazard=expit(mat[:,1:]@beta[8:,None]+beta[None,:8]);surv=np.cumprod(1-hazard,axis=1)
        p=np.column_stack([hazard*np.column_stack([np.ones(len(x)),surv[:,:-1]]),surv[:,-1]])
    else:
        g,cdf=grids[arm];base=cell.z(x[:,0]) if arm!='flat_excitable' else x[:,0]/.27
        dist=8*expit(mat@beta+np.log(base)-np.log(8.))
        pos=dist/g[1];j=np.floor(pos).astype(int);w=(pos-j)[:,None]
        F=cdf[j]+w*(cdf[j+1]-cdf[j]);p=np.column_stack([F[:,0],np.diff(F,axis=1),1-F[:,-1]])
    if p.min() < -2e-8 or abs(p.sum(axis=1)-1).max()>2e-12:raise ArithmeticError('invalid first-hit bins')
    return np.maximum(p,1e-14)


def scores(p,y):
    i=np.arange(len(y));event=y!=8;ph=p[:,-1]
    nll=-np.log(p[i,y]);binary=-np.log(np.where(event,1-np.minimum(ph,1.-1e-14),ph))
    return dict(n=len(y),hits=int(event.sum()),expected_hits=float((1-ph).sum()),NLL=nll.mean(),
                event_NLL=binary.mean(),conditional_time_NLL=float((nll[event]-binary[event]).mean())),np.column_stack([nll,binary,1-ph])


def model(args):
    cell=NativeReceiver(json.loads(args.table.read_bytes()),'native');process=Excitable();grids={};errors={}
    for arm in ARMS[:-1]:
        if arm=='flat_excitable':grids[arm]=grids['excitable'];continue
        g,p=cdf_grid(arm,process);z,c=cdf_grid(arm,process,n=600,steps=320);grids[arm]=(g,p)
        errors[arm]=float(abs(c-p[::2]).max())
    x,y,ids=prepare(args.data)
    if args.stage=='fit':
        mat,cen,std=features(x);fits={};result={}
        for arm in ARMS:
            dim=13 if arm=='hazard' else 6
            def objective(b):
                p=predict(arm,b,x,mat,cell,grids)
                # Equal five input-coefficient penalties, no penalty on the baseline time logits or common intercept.
                return -np.log(p[np.arange(len(y)),y]).mean()+.0025*np.dot(b[-5:],b[-5:])
            start=np.zeros(dim)
            if arm=='hazard':start[:8]=-4.5
            starts=[start.copy() for _ in range(3)]
            if arm!='hazard':starts[1][0]=-.6;starts[2][0]=.6
            opts=[minimize(objective,b,method='L-BFGS-B',bounds=[(-12,12)]*dim,
                options={'maxiter':350,'ftol':1e-12,'gtol':2e-7}) for b in starts]
            opt=min(opts,key=lambda a:a.fun);p=predict(arm,opt.x,x,mat,cell,grids)
            fits[arm]=opt.x;result[arm]=dict(scores=scores(p,y)[0],objective=float(opt.fun),
                three_fits=[dict(success=bool(i.success),objective=float(i.fun),message=str(i.message)) for i in opts])
        np.savez_compressed(args.out/'weights.npz',center=cen,scale=std,**fits)
        info=dict(subjects=np.unique(ids).tolist(),data_sha256=hashlib.sha256(args.data.read_bytes()).hexdigest(),
            training=result,weights_sha256=hashlib.sha256((args.out/'weights.npz').read_bytes()).hexdigest(),coarse_grid_error=errors)
        (args.out/'fit.json').write_text(json.dumps(info,indent=2)+'\n')
    else:
        train=json.loads((args.out/'fit.json').read_bytes());assert not(set(ids)&set(train['subjects']))
        assert train['weights_sha256']==hashlib.sha256((args.out/'weights.npz').read_bytes()).hexdigest()
        weights=np.load(args.out/'weights.npz');mat,_,_=features(x,weights['center'],weights['scale'])
        results={};vectors={};raw={'subjects':ids,'bins':y}
        for arm in ARMS:
            p=predict(arm,weights[arm],x,mat,cell,grids);results[arm],vectors[arm]=scores(p,y);raw[arm]=p
        people,group=np.unique(ids,return_inverse=True);n=np.bincount(group)
        boot=np.random.default_rng(81306).integers(len(n),size=(10000,len(n)));paired={}
        for arm in ARMS:
            diff=vectors['excitable']-vectors[arm];result={}
            for j,what in enumerate(['NLL','event_NLL','forecast_probability']):
                sums=np.bincount(group,weights=diff[:,j]);result[what]=dict(effect=diff[:,j].mean(),
                    mouse_CI=np.quantile(sums[boot].sum(axis=1)/n[boot].sum(axis=1),[.025,.975]).tolist())
            paired[arm]=result
        np.savez_compressed(args.out/'animal_predictions.npz',**raw)
        report=dict(people=people.tolist(),results=results,paired=paired,coarse_grid_error=errors,
            test_data_sha256=hashlib.sha256(args.data.read_bytes()).hexdigest())
        (args.out/'test.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('stage',choices=['fit','test'])
    for arg in ['table','data','out']:cli.add_argument(arg,type=Path)
    args=cli.parse_args();args.out.mkdir(parents=True,exist_ok=True);model(args)
