"""Independent forward-mode dual calculus and complete F64 temporal objective."""
import math
import numpy as np
from contract import *
from reference import float_reference,matrix


class Dual:
    def __init__(self,value,derivative=None):
        self.value=np.broadcast_to(np.asarray(value,dtype=np.float64),(D,)).copy()
        self.derivative=np.zeros((2,D)) if derivative is None else np.asarray(derivative,dtype=np.float64)

    @staticmethod
    def of(x):return x if isinstance(x,Dual) else Dual(x)

    def __add__(self,other):
        o=self.of(other);return Dual(self.value+o.value,self.derivative+o.derivative)
    __radd__=__add__

    def __neg__(self):return Dual(-self.value,-self.derivative)

    def __sub__(self,other):return self+-self.of(other)
    def __rsub__(self,other):return self.of(other)+-self

    def __mul__(self,other):
        o=self.of(other)
        return Dual(self.value*o.value,self.derivative*o.value+o.derivative*self.value)
    __rmul__=__mul__

    def __truediv__(self,other):
        o=self.of(other)
        return Dual(self.value/o.value,(self.derivative*o.value-o.derivative*self.value)/(o.value**2))

    def __rtruediv__(self,other):return self.of(other)/self

    def __pow__(self,power):
        return Dual(self.value**power,power*self.value**(power-1)*self.derivative)

    def exp(self):
        value=np.exp(self.value);return Dual(value,self.derivative*value)

    def expm1(self):
        return Dual(np.expm1(self.value),self.derivative*np.exp(self.value))

    def positive(self):
        return Dual(np.maximum(self.value,0),self.derivative*(self.value>=0))

    def negative(self):
        return Dual(np.minimum(self.value,0),self.derivative*(self.value<=0))

    def probability(self):
        return Dual(np.clip(self.value,0,1),self.derivative*((self.value>=0)&(self.value<=1)))


def select(mask,first,second):
    return Dual(np.where(mask,first.value,second.value),np.where(mask[None,:],first.derivative,second.derivative))


def dual_phi(x):
    value=np.asarray([1. if g==0 else -math.expm1(-float(g))/g for g in x.value])
    derivative=[]
    for g in x.value:
        if abs(g)<1e-3:
            derivative.append(sum((-1)**(j+1)*(j+1)*g**j/math.factorial(j+2) for j in range(18)))
        else:derivative.append(((1+g)*math.exp(-float(g))-1)/(g*g))
    return Dual(value,x.derivative*np.asarray(derivative))


def continuous_partials(drive,time,b_previous,a_previous):
    drive=Dual(drive,np.stack([np.ones(D),np.zeros(D)]))
    time=Dual(time,np.stack([np.zeros(D),np.ones(D)]))
    cx=.825-drive;y=cx.positive();z=(-y).exp();gap=-(-y).expm1()
    call=(gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+
          (640/3711)*(y*z**4-gap)).probability()
    put=((1+3*y)*(-3*y).exp()).probability()
    hit=select(cx.value>=0,(.625+.5*y)*(-2*y).exp(),1-.375*(2*cx.negative()).exp()).probability()
    dt=.05+.95/(1+(-time).exp());lam=.5+hit;eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=(-.75*dt).exp();da=(-lam*dt).exp()
    integral=dt*db*dual_phi((lam-.75)*dt)
    coupling=.1875*hit*integral
    rb=-(-.75*dt).expm1()*steady-coupling*eq
    ra=-(-lam*dt).expm1()*eq
    b=db*b_previous+coupling*a_previous+rb
    a=da*a_previous+ra
    return np.stack([b.derivative,a.derivative],axis=1)


def continuous_credit(parameters,rows,state,targets,initial_eligibility):
    trace,final_state=float_reference(parameters,rows,state)
    eligibility=np.asarray(initial_eligibility,dtype=np.float64).reshape(2,2,D,FEATURES)/Q
    gradient=np.zeros((2,D,FEATURES));loss=0.
    heads=np.concatenate([matrix(parameters,'head.'+name)[0] for name in FAMILIES])
    out=matrix(parameters,f'layer{L-1}.out')[0]
    for t,((reset,_),event,target) in enumerate(zip(rows,trace,targets)):
        st=event[0][(L-1)*len(STATIONS):]
        error=event[2]-np.asarray(target,dtype=np.float64)/Q
        loss+=float(error@error)/2
        adjoint=6*(2**-.5)*st[16]*(out.T@(heads.T@error))
        if reset:
            eligibility=np.zeros_like(eligibility);bprev=aprev=np.full(D,.5)
        elif t==0:
            bprev=np.asarray(state[2*D*(L-1):2*D*(L-1)+D],dtype=np.float64)/Q
            aprev=np.asarray(state[2*D*(L-1)+D:2*D*L],dtype=np.float64)/Q
        else:
            prev=trace[t-1][0][(L-1)*len(STATIONS):]
            bprev,aprev=prev[13],prev[14]
        local=continuous_partials(st[1],st[2],bprev,aprev)
        features=np.concatenate([st[0],[1.]])
        old_b,old_a=eligibility[:,0].copy(),eligibility[:,1].copy()
        eligibility[:,0]=st[8][None,:,None]*old_b+st[9][None,:,None]*old_a+local[:,0,:,None]*features
        eligibility[:,1]=st[11][None,:,None]*old_a+local[:,1,:,None]*features
        gradient+=adjoint[None,:,None]*eligibility[:,0]
    return {'gradient':gradient.reshape(-1)/len(rows),'eligibility':eligibility.reshape(-1),
            'loss':loss/len(rows),'trace':trace,'state':final_state}


def objective(parameters,rows,state,targets):
    trace,_=float_reference(parameters,rows,state)
    return sum(float(np.sum((x[2]-np.asarray(y,dtype=np.float64)/Q)**2))/2
               for x,y in zip(trace,targets))/len(rows)


def parameter_index(index):
    family,within=divmod(index,PER_FAMILY);row,column=divmod(within,FEATURES)
    name=f'layer{L-1}.'+('drive' if family==0 else 'time')
    start=layout()[name][0]-PARAM_START
    return start+row*D+column if column<D else start+D*D+row
