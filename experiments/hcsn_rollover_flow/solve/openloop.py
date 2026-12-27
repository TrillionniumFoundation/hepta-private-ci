"""Two genuine nonlinear HX layers with causal linear upstream filters only."""
from .route import fit_dictionary, transform, Reduced, CLOCK, HERE, load, np, csv
from .study import save
from .feedback import compress
from flow.kernel import flow, DT, EPS, LOOK, SCALE, CENTER
from fractions import Fraction as Q
from pathlib import Path
import argparse


def prove():
    """Rational inequalities for the exact real polynomial with stored binary coefficients."""
    dt=Q(DT);eps=Q(EPS);gain=Q(3,2);scale=Q(SCALE);m=Q(7,2);rho=Q(24,25)
    width=Q(1,1000)
    base=(Q(CENTER)+8)*scale
    i=int(base);t=base-i
    assert 0<t-width*scale<t+width*scale<1

    def bounds(coefficients):
        a,b,c,d=map(Q,coefficients)
        value=a+t*(b+t*(c+t*d))
        derivative=scale*(b+t*(2*c+t*3*d))
        first=scale*(abs(b)+2*abs(c)+3*abs(d))
        second=scale**2*(2*abs(c)+6*abs(d))
        return value,derivative,first,second

    k,_,kp,kpp=bounds(LOOK[i,:4])
    _,rp,_,rpp=bounds(LOOK[i,4:])
    a=1-dt*(k+gain*rp);b=dt/m
    c=dt*eps*gain*rp*m;d=1-dt*eps
    left=rho**2-a*a-c*c
    right=rho**2-b*b-d*d
    assert left>0 and left*right>(a*b+c*d)**2
    h2=(dt*(2*kp+width*kpp+gain*rpp))**2+(m*dt*eps*gain*rpp)**2
    assert h2<16
    A=Q(2,8192)
    assert 4*A<=width and 32*A*A/(1-rho)<=A
    return float(a),float(c/m),float(d)


A,C,D=prove()


def apply(commands,kind):
    # Each input depends only on the command trajectory up to this frame.
    u=commands.copy()
    if kind!='none':
        slow=np.zeros_like(commands[:,0])
        for i in range(1,u.shape[1]):
            prior=commands[:,i-1]
            u[:,i]-=A*prior
            if kind=='filter':
                u[:,i]-=DT*slow
            slow=D*slow+C*prior
    return flow(u/DT,'hx',1.5)[0]


def bound(h1,ratio):
    """Data-dependent a priori L2 error radius, computed without rolling out HX."""
    b=np.zeros(len(h1))
    c=b.copy()
    for i in range(h1.shape[1]-1):
        z=h1[:,i]
        # The desired second-layer input uses the actual first-layer output.
        size1=np.linalg.norm(z,axis=1)+b
        size2=np.linalg.norm(z*ratio,axis=1)+b+c
        c=.96*c+2*size2**2
        b=.96*b+2*size1**2
        assert max(size1.max(),size2.max())<=.001
    return b+c


def sequences(root,task,folder):
    with (folder/(task+'_lock.csv')).open()as f:
        r=next(row for row in csv.DictReader(f) if row['mode']=='hx' and row['method']=='gates')
    seed,pen=int(r['seed']),float(r['pen'])
    x,y,who,n,t=load(root,task,seed)
    state,f=fit_dictionary(x[:n],task,'hx',seed)
    u=Reduced(f,y[:n])
    d=np.asarray([float(r['d'+str(i)]) for i in range(8)])
    w,e,v=compress(u,d,pen)
    rank=y.shape[1]-1
    U,s,V=np.linalg.svd(w,full_matrices=False)
    q=np.sqrt(np.repeat(d,u.rank))
    h=[]
    tic=CLOCK()
    # Each frame is a fresh prefix estimate under causal zero padding.
    for i in range(1,x.shape[1]+1):
        prefix=x[t:].copy()
        prefix[:,i:]=0.
        features=transform(prefix,task,'hx',state).reshape(len(prefix),-1)
        h.append((features*q)@U[:,:rank])
    times=CLOCK()-tic
    ref=(features*q)@w+u.mean
    margin=np.sort(ref,axis=1)
    margin=margin[:,-1]-margin[:,-2]
    h=np.stack(h,1)
    ratio=(s[:rank]/s[0])**(1/3)
    h*=ratio
    return seed,y[t:],ref,u.mean,h,ratio,s[0],V[:rank],times,margin


def run(root,task,folder):
    seed,labels,ref,mean,h,ratio,sigma,v,times,margin=sequences(root,task,folder)
    rows=[]
    for kind,L in [('none',8192),('tap',8192)]+[('filter',k) for k in (4,64,8192,32768,131072,524288)]:
        tic=CLOCK()
        command=h/L
        first=apply(command,kind)
        second=apply(first*ratio,kind)
        yhat=(second[:,-1]*ratio)@v*(L*sigma)+mean
        sec=CLOCK()-tic
        diff=np.linalg.norm(yhat-ref,axis=1)
        change=yhat.argmax(1)!=ref.argmax(1)
        upper=safe=''
        if L>=8192 and kind=='filter':
            radius=bound(command,ratio)*(L*sigma)
            assert np.all(diff<=radius+1.e-8)
            safe=int(np.sum(margin>np.sqrt(2)*radius))
            upper=radius.max()
            assert not np.any(change&(margin>np.sqrt(2)*radius))
        rows.append(dict(task=task,seed=seed,controller=kind,scale=L,rows=len(diff),
                         sigma=sigma,prefix_s=times,drive_s=sec,max_l2=diff.max(),
                         mean_l2=diff.mean(),upper=upper,maintained_bound=safe,changed=change.sum(),
                         before=int((ref.argmax(1)==labels.argmax(1)).sum()),
                         after=int((yhat.argmax(1)==labels.argmax(1)).sum())))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=('av','har','digits'))
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    for task in args.tasks:
        rows=run(args.root,task,args.out)
        save(args.out/(task+'_stream.csv'),rows)
        print(task,[(r['scale'],round(r['max_l2'],7),r['maintained_bound'],r['changed']) for r in rows],flush=True)
