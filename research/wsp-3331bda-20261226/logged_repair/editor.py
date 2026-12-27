"""Log-only worker. Its entire input is one sanitized JSON packet on stdin."""
import json
import math
import sys

import numpy as np

PUBLIC={'duration','drive','reliability','read_price','read_delay','latency_price',
        'repair_price','failure_probability','prior_distance'}
BUDGET=101
RIDGE=1/32
STEPS=512

def require(ok,key):
    if not ok:
        raise ValueError(key)

def wire(h):
    return dict(last=h//2,emission=h//2,terminal=h%2)

def unpack(rec):
    """Reconstruct the public terminal state and observable correct command."""
    require(set(rec)=={'calendar','actions','events','success','return'},'record')
    p=rec['calendar']
    require(set(p)==PUBLIC,'calendar')
    acts=rec['actions']
    require(1<=len(acts)<=7 and acts[-1] in (0,4,5) and len(rec['events'])==len(acts)-1,'actions')
    due=None
    broken=False
    charges=elapsed=0.
    remaining=3
    last=0
    reliability=.5
    for i,a in enumerate(acts[:-1]):
        require(type(a) is int and a in (1,2,3),'continuation')
        if a==2:
            require(due is None and not broken and remaining>0,'read')
            due=i+p['read_delay'][i]
            require(due<=6,'due')
            remaining-=1
            charges+=p['read_price'][i]
        if a==3:
            require(broken,'repair')
            broken=False
            charges+=p['repair_price']
        elapsed+=p['duration'][i]
        charges+=p['duration'][i]*p['latency_price']
        e=rec['events'][i]
        require((e is not None)==(due==i+1),'event clock')
        if e is not None:
            require(type(e) is int and e in (-1,0,1),'event')
            due=None
            if e==-1:
                broken=True
            else:
                last=2*e-1
                reliability=p['reliability'][i]
    k=len(acts)-1
    v=[k/6,remaining/3,elapsed/9,charges,float(broken),float(due is not None),
       0. if due is None else (due-k)/2,last,reliability,p['latency_price'],
       p['repair_price'],p['failure_probability']]
    for i in range(6):
        v+=[p['duration'][i]/2,p['reliability'][i],p['read_price'][i],p['read_delay'][i]/2]
    v+=p['drive']+[p['prior_distance']]
    success=rec['success']
    if acts[-1]==0:
        require(success is None,'stop')
        y=None
        gross=0
    else:
        require(type(success) is int and success in (0,1),'success')
        y=(acts[-1]-4)^(1-success)
        gross=2*success-1
    require(abs(gross-charges-rec['return'])<1.e-13,'accounting')
    return p,k,np.array(v),y

class Replay:
    def __init__(self,m):
        require(set(m)=={'coordinates','network','confusion','tables'},'visible policy')
        self.C=np.array(m['confusion'])
        self.xyz=np.array(m['coordinates'])
        self.sign=(self.xyz>0).astype(int)
        self.mask=np.stack([self.xyz>x for x in (-.5,0,.5)],axis=-1)
        self.tables={(t['dt'],t['drive']):np.array(t['matrix']) for t in m['tables']}
        self.n={k:np.asarray(v) for k,v in m['network'].items()}
        require(len(self.tables)==12 and self.n['w1'].shape==(48,85) and
                self.n['w2'].shape==(4,48) and self.C.shape==(2,2),'architecture')
        self.w=np.r_[self.n['w2'][3],self.n['b2'][3]]

    def trace(self,record,sensor):
        p,k,x,y=unpack(record)
        dist=p['prior_distance']
        mass=np.zeros(33)
        for d in (-dist,dist):
            mass[np.argmin(abs(self.xyz[:31]-d))]+=.5
        z=[mass]
        ln=0.
        for i in range(6):
            mass=mass@self.tables[p['duration'][i],p['drive'][i]]
            obs=record['events'][i] if i<k else None
            if obs in (0,1):
                r=p['reliability'][i]
                E=(np.array([[r,1-r],[1-r,r]])@self.C)[self.sign]
                mass=mass*E[:,obs^sensor]
                ln+=math.log(mass.sum())
                mass=mass/mass.sum()
            z.append(mass)
        bank=np.concatenate([z[j]@self.mask for j in (min(k+1,6),min(k+2,6),6)])
        if sensor:
            x[7]*=-1
        h=np.tanh(self.n['w1']@np.r_[x,z[k],bank]+self.n['b1'])
        return ln,float(bank[7]),np.r_[h,1.],y

    def features(self,records):
        views=[[self.trace(row,s) for row in records] for s in (0,1)]
        keep=[i for i,(_,_,_,y) in enumerate(views[0]) if y is not None]
        y=np.array([views[0][i][3] for i in keep],dtype=int)
        h=np.array([[rows[i][2] for i in keep] for rows in views]).reshape(2,len(keep),49)
        return (np.array([sum(v[0] for v in rows) for rows in views]),
                np.array([[rows[i][1] for i in keep] for rows in views]),h,y)

def score(feats,rotate=False):
    obs,p,_,y=feats
    if rotate:
        y=np.roll(y,1)
    require((p>0).all() and (p<1).all(),'support')
    # All candidates refer to the same LOGGING policy. Never rescore its
    # commands under the counterfactual target policy.
    return np.array([obs[s]+np.log(np.where(y^t,p[s],1-p[s])).sum()
                     for s in (0,1) for t in (0,1)])

def posterior(ll):
    p=np.exp(ll-np.max(ll))
    return p/p.sum()

def choose(prob,source_ok,threshold):
    k=int(np.argmax(prob))
    return k if source_ok and prob[k]>=threshold else 0

def logistic(x,y,w,anchor,reg):
    z=x@w
    p=1/(1+np.exp(-np.clip(z,-700,700)))
    d=w-anchor
    return float(np.mean(np.logaddexp(0,z)-y*z)+.5*reg*(d@d)),x.T@(p-y)/len(y)+reg*d

def bp(x,y,initial,origin,radius,reg=RIDGE):
    """Full-batch reverse pass on the frozen feature map, projected acceleration."""
    if not len(y):
        return initial.copy(),0.,0.
    L=np.linalg.norm(x,2)**2/(4*len(y))+reg
    if L==0:
        return initial.copy(),0.,0.
    def project(w):
        d=w-origin
        return origin+d*min(1.,radius/max(1.e-300,np.linalg.norm(d)))
    w=v=initial.copy()
    for i in range(STEPS):
        _,g=logistic(x,y,v,initial,reg)
        wn=project(v-g/L)
        beta=((math.sqrt(L)-math.sqrt(reg))/(math.sqrt(L)+math.sqrt(reg))
              if reg else i/(i+3))
        v=wn+beta*(wn-w)
        w=wn
    loss,g=logistic(x,y,w,initial,reg)
    residual=float(L*np.linalg.norm(project(w-g/L)-w))
    return w,residual,loss

def plan(data):
    require(set(data)=={'policy','source','target'} and
            len(data['source'])==100 and len(data['target'])==20,'packet')
    base=Replay(data['policy'])
    source=base.features(data['source'])
    target=base.features(data['target'])
    ok=int(np.argmax(score(source)))==0
    prob=posterior(score(target))
    k=choose(prob,ok,.8)
    s,t=divmod(k,2)
    marginal=posterior(target[0])
    sensor_only=2*choose(marginal,ok,.8)
    out=dict(original=wire(0),direct=wire(k),adapter=wire(k),strict=wire(choose(prob,ok,60/61)),
             forced=wire(int(np.argmax(prob))),no_reward=wire(sensor_only),
             rotated=wire(choose(posterior(score(target,True)),ok,.8)),
             no_last=dict(wire(k),last=0),no_emission=dict(wire(k),emission=0),
             no_belief=dict(wire(k),terminal=0))
    out['parity']=wire(int(ok and prob[1]+prob[2]>=.8))
    low=int(sum(rec['success']!=0 for rec in data['target'])<=4)
    out['safe']=wire(low)
    out['safe_decoder']=wire(low)
    y=target[-1]
    X=target[2]
    w=base.w
    radius=2*np.linalg.norm(w)
    raw,g1,c1=bp(X[0],y,w,w,radius)
    warm,g2,c2=bp(X[s],y,w*(-1 if t else 1),w,radius)
    tied,g3,c3=bp((X[s]@w)[:,None],y,np.ones(1),np.zeros(1),1.,0.)
    direction=int(tied[0]<0)
    if len(y) and abs((2*y-1)@(X[s]@w))>1.e-8:
        require(direction==int((2*y-1)@(X[s]@w)<0),'tied optimum sign')
    out.update(bp_raw=dict(wire(0),vector=raw.tolist()),
               bp_warm=dict(wire(2*s),vector=warm.tolist()),bp_sign=wire(2*s+direction))
    return dict(plans=out,source_ok=ok,primary=k,map=int(np.argmax(prob)),posterior=prob.tolist(),
                committed=len(y),residual=[g1,g2,g3],loss=[c1,c2,c3])

if __name__=='__main__':
    print(json.dumps(plan(json.load(sys.stdin)),sort_keys=True,separators=(',',':'),allow_nan=False))
