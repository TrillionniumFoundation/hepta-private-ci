"""Analytic inverse-gamma mixture of Brownian first-hit and reset laws."""
from source import *
from scipy.special import kve,gammaln,stdtr
from argparse import ArgumentParser
A=13.5
SCALE=2.**(np.arange(-16,9)/4.)
def beta(x):
    raw=x.raw;P=raw[:,:,1:].sum(2)
    return 9+150*np.sum((np.diff(P,axis=1)*1e4/P[:,[-1]])**2/(np.diff(raw[:,:,0],axis=1)/1e3),axis=1)
def laplace(b,s):
    z=2*np.sqrt(b*s)
    return np.exp(np.log(2)+A/2*np.log(b*s)-gammaln(A)+np.log(kve(A,z))-z)
def survival(b,theta,terms=12):
    # Roots theta, 2pi-theta, 2pi+theta, ..., hence alternating decreasing terms.
    j=np.arange(terms+1)
    k=np.where(j%2,2*np.pi*((j+1)//2)-theta,2*np.pi*(j//2)+theta)
    coeff=2*(1-np.cos(theta))/(np.sin(theta)*k)
    values=coeff*laplace(b[...,None],k*k/2)
    assert np.all(np.diff(values,axis=-1)<=1e-14)
    return values[...,:-1]@((-1.)**j[:-1]),values[...,-1]
def spectral(b):
    n,eps=survival(b,np.pi/2)
    s,e=survival(b,np.pi/3)
    r=1-2*s+n;h=1-n
    assert (n>=-1e-10).all()and (r>=-1e-10).all()and (h>=r-1e-10).all()
    return np.column_stack([n,h-r,r]),float(np.max(2*(e+eps)))
def images(b,K=480):
    # sech(x)=2y/(1+y^2); reset transform =2y^2/((1+y^2)(1-y+y^2)), y=exp(-x).
    k=np.arange(1,K+1)
    hit=np.array([0,2,0,-2])[k%4]
    reset=np.array([0,0,2,2,-2,-4,0,4,2,-2,-2,0])[k%12]
    v=2*stdtr(2*A,-k[None,:]/np.sqrt(b[:,None]/A))
    h,r=v@hit,v@reset
    # K multiple of twelve. Bounded partial sums + monotone Student tails.
    assert K%12==0
    remainder=6*float(np.max(2*stdtr(2*A,-(K+1)/np.sqrt(b/A))))
    return np.column_stack([1-h,h-r,r]),remainder
def pre():
    verify={}
    for k,x in plan().items():
        b=beta(x);z,e=spectral(b);v,t=images(b)
        err=float(np.max(abs(v-z)));assert err<1e-11 and t<1e-11
        verify[k]=dict(states=len(b),error=err,spectral_tail=e,image_tail=t)
    q=dict(code=sha(Path(__file__)),protocol=sha(D/'renewal_protocol.json'),pre=sha(O/'preregistered.json'),checks=verify)
    js('renewal_plan.json',q);print(sha(O/'renewal_plan.json'),verify)
def events(x,file):
    with np.load(file,allow_pickle=False)as f:m=f[x.k+'_outcome'][x.ix]
    valid=m[:,0]>=0;a=m[valid].astype(int)
    assert np.all((a[:,1]==0)==(a[:,2]==0)) and np.array_equal(a[:,4],a[:,2]>abs(a[:,3]))
    assert np.all((a[:,1]!=0)|(a[:,4]==0))
    target=np.eye(3)[(a[:,1]!=0).astype(int)+a[:,4]]
    return valid,target,np.eye(3)[a[:,1]+1],a[:,4].astype(float)
def calibrate(inputs,T):
    ok,y,f,r=T;b=beta(inputs['B'])
    values=[np.mean(np.sum((spectral(b*s)[0][ok]-y)**2,1))*.5 for s in SCALE]
    scale=SCALE[int(np.argmin(values))];raw={}
    prior=(.5+y.sum(0))/(1.5+len(y))
    hit_sign=(.5+f[:,2].sum())/(1+f[:,0].sum()+f[:,2].sum())
    diagnostics=[]
    for k,x in inputs.items():
        for name,s in [('physical',1.),('B_scale',scale),('B_prior',None)]:
            if s is None:z=np.tile(prior,(x.n,1));p=hit_sign
            else:
                z,e=spectral(beta(x)*s);q,t=images(beta(x)*s)
                assert np.max(abs(q-z))<1.e-10 and t<1.e-10
                diagnostics.append(dict(panel=k,arm=name,spectral=e,images=t,max_error=np.max(abs(q-z))))
                p=.5
            first=np.c_[(1-z[:,0])*(1-p),z[:,0],(1-z[:,0])*p]
            raw[k+'__'+name]=np.c_[z,first]
    np.savez_compressed(O/'renewal.npz',**raw)
    js('renewal_B.json',dict(plan=sha(O/'renewal_plan.json'),fit=sha(O/'seal_B.json'),scale=scale,grid=SCALE,
        B_losses=values,prior=prior,hit_sign=hit_sign,predictions=sha(O/'renewal.npz'),checks=diagnostics))
def run(k,file):
    from evaluate import slices
    q=get('renewal_plan.json')
    assert q['code']==sha(Path(__file__))and q['protocol']==sha(D/'renewal_protocol.json')and q['pre']==sha(O/'preregistered.json')
    assert get('seal_'+k+'.json')['source']==sha(file)
    units=plan();x=units[k];T=events(x,file);ok,y,first,reset=T
    if k=='B':calibrate(units,T)
    fit=get('renewal_B.json');assert fit['predictions']==sha(O/'renewal.npz')and fit['fit']==sha(O/'seal_B.json')
    p=np.load(O/'renewal.npz',allow_pickle=False);rows=[]
    for group,m in list(slices(x))+[('date_'+str(d),x.h==d)for d in x.days]:
        idx=m[x.ix//4][ok]
        if not idx.any():continue
        for arm in ('physical','B_scale','B_prior'):
            pred=p[k+'__'+arm][ok][idx];z=pred[:,:3];f=pred[:,3:]
            rows.append(dict(panel=k,group=group,arm=arm,n=len(z),joint_brier=np.mean(np.sum((z-y[idx])**2,1))/2,
                 first=np.mean(np.sum((f-first[idx])**2,1))/2,reset=np.mean((reset[idx]-z[:,2])**2),
                 true_hit=1-y[idx,0].mean(),pred_hit=1-z[:,0].mean(),true_reset=reset[idx].mean(),pred_reset=z[:,2].mean()))
    save('renewal_'+k+'.csv',rows);print(k,fit['scale'],[(z['arm'],z['joint_brier'])for z in rows if z['group']=='all'])
if __name__=='__main__':
    args=ArgumentParser();args.add_argument('stage',choices=['plan','B','C','F']);args.add_argument('file',type=Path,nargs='?')
    q=args.parse_args()
    if q.stage=='plan':pre()
    else:run(q.stage,q.file)
