"""Transport the recursive value and its directional derivative for a 16 x 16 event law."""
import math
import torch
import numpy as np
from window_control import require,GAIN,BITS,schedule
from soft_control import KEYS,legal,child,BELONG
from recursive_clarify import transform,inverse,aggregate
from risk_curve import SCHEDULES,STATIC,FALLING,prefix,charge,bound
from proper import policy,score
from window_control import execute

GAIN_T=torch.tensor(GAIN,dtype=torch.double)
ALPHA=bound(FALLING,16)+.02
ARMS={'static':(STATIC,.02),'rising':(SCHEDULES['rising'],.02),
      'falling_light':(FALLING,.02),'falling':(FALLING,ALPHA),'heavy':(STATIC,ALPHA)}
FEES=torch.tensor([round(256*charge(m)) for m,s in KEYS])
REVEAL=torch.tensor([m for m,s in KEYS])


class Tree:
    def __init__(self,eta,beta=24.):
        self.eta=eta
        self.beta=beta
        self.cost=torch.stack([transform(eta[m.bit_count()],charge(m)-GAIN_T) for m,_ in KEYS])
        self.tau=torch.tensor([math.exp(eta[m.bit_count()]*charge(m))/beta
                               for m,s in KEYS],dtype=torch.double)[None,:,None]
        self.links={h:[(child(m,s,j,0),child(m,s,j,1)) for j in legal(m)[1:]]
                    for h,(m,s) in enumerate(KEYS) if m.bit_count()<2}

    def compute(self,p,d):
        # p[x,s,y] is a row of conditional probabilities. d is an arbitrary
        # direction in unnormalized masses, including an empirical joint law.
        joint=BELONG@p
        m=joint.sum(-1)
        require(bool((m>0).all()),'history support')
        joint_dot=BELONG@d
        dm=joint_dot.sum(-1)
        costs=torch.einsum('nhy,hyk->nhk',joint/m[...,None],self.cost)
        if self.beta==math.inf:
            now,answer=costs.min(-1)
            direct=(torch.einsum('nhy,hyk->nhk',joint_dot,self.cost)
                       .gather(-1,answer[...,None]).squeeze(-1))
        else:
            logpi=(-costs/self.tau).log_softmax(-1)
            answer=logpi.exp()
            reg=(self.tau*answer*(logpi+math.log(16))).sum(-1)
            now=(costs*answer).sum(-1)+reg
            direct=(torch.einsum('nhy,hyk->nhk',joint_dot,self.cost)*answer).sum(-1)+dm*reg
        value,der,route={},{},{}
        for h,(mask,s) in reversed(list(enumerate(KEYS))):
            depth=mask.bit_count()
            if depth==2:
                value[h]=now[:,h]
                der[h]=direct[:,h]
                continue
            r,t=self.eta[depth:depth+2]
            costs=[now[:,h]]
            derivatives=[direct[:,h]]
            for indices in self.links[h]:
                z,g=0.,0.
                for j in indices:
                    if t==r:
                        z=z+m[:,j]*value[j]
                        g=g+der[j]
                    else:
                        y=inverse(t,value[j])
                        transformed=transform(r,y)
                        slope=torch.exp((r-t)*y)
                        z=z+m[:,j]*transformed
                        g=g+slope*der[j]+(transformed-slope*value[j])*dm[:,j]
                costs.append(z/m[:,h])
                derivatives.append(g)
            scale=math.exp(r*prefix(mask))/self.beta
            val,prob,pen=aggregate(torch.stack(costs,-1),scale)
            value[h]=val
            der[h]=(torch.stack(derivatives,-1)*prob).sum(-1)+dm[:,h]*pen
            route[h]=prob
        return value[0]*m[:,0],der[0],answer,route

    def objective(self,z,d,alpha):
        logp=z.double().log_softmax(-1).reshape(-1,16,16)
        v,g,_,_=self.compute(logp.exp(),d)
        nll=-(d*logp).sum()
        return g.sum()+alpha*nll,nll

    def hard(self,p):
        require(self.beta==math.inf,'hard only')
        v,_,a,actions=self.compute(p,p)
        a=a.numpy()
        pick={h:t.argmax(-1).numpy() for h,t in actions.items()}
        out=np.zeros((len(p),16,3),dtype=np.int64)
        fee=FEES.numpy()
        mask=REVEAL.numpy()
        for row in range(len(p)):
            for s in range(16):
                h=0
                while h in pick:
                    m,r=KEYS[h]
                    j=legal(m)[pick[h][row]]
                    if j<0:
                        break
                    h=child(m,r,j,int(BITS[s,j]))
                out[row,s]=(a[row,h],fee[h],mask[h])
        return out,v.numpy()


def test():
    torch.manual_seed(572)
    p=torch.randn(6,256,dtype=torch.double).softmax(-1).reshape(-1,16,16).requires_grad_()
    d=torch.randn(6,256,dtype=torch.double).softmax(-1).reshape(-1,16,16)
    err=second=hard=ordinary=0.
    for eta in (*SCHEDULES.values(),(0.,0.,0.)):
        tree=Tree(eta)
        v,g,_,_=tree.compute(p,d)
        grad,=torch.autograd.grad(v.sum(),p,create_graph=True)
        direct=(grad*d).sum((1,2))
        err=max(err,float((g-direct).abs().max().detach()))
        mixed,=torch.autograd.grad((direct-g).sum(),p)
        second=max(second,float(mixed.abs().max()))
        if eta==STATIC:
            reference=policy(p,True)
            ordinary=max(float((reference[2]-1-v).abs().max().detach()),
                   float((score(reference,d,True)-1-g).abs().max().detach()))
        with torch.no_grad():
            tc=Tree(eta,math.inf)
            tab,value=tc.hard(p)
            if eta==STATIC:
                ref=schedule(p.detach().numpy())
                hard=max(hard,float(abs(ref['value']-1-value).max()))
                for x in range(len(p)):
                    for s in range(16):
                        require(tuple(tab[x,s])==execute(ref,x,lambda j:int(BITS[s,j])),'table')
    require(max(err,second,hard,ordinary)<1e-10,'adjoint')
    return dict(derivative=err,second=second,hard=hard,static=ordinary,compensated=ALPHA)
