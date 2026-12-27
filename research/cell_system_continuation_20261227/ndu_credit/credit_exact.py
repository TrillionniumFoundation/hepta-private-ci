"""Exact finite-state recursive utility: dual, adjoint and support-aware credit."""
from fractions import Fraction as F

class Dual:
    def __init__(self,value,gradient=(F(0),F(0))):
        self.value=F(value); self.gradient=tuple(gradient)
    def __add__(self,other):
        if not isinstance(other,Dual): other=Dual(other)
        return Dual(self.value+other.value,tuple(a+b for a,b in zip(self.gradient,other.gradient)))
    __radd__=__add__
    def __neg__(self):
        return Dual(-self.value,tuple(-g for g in self.gradient))
    def __sub__(self,other):
        return self+-other
    def __rsub__(self,other):
        return self.__neg__()+other
    def __mul__(self,other):
        if not isinstance(other,Dual): other=Dual(other)
        return Dual(self.value*other.value,tuple(a*other.value+self.value*b for a,b in zip(self.gradient,other.gradient)))
    __rmul__=__mul__

def probabilities(theta):
    values=[v.value if isinstance(v,Dual) else v for v in theta]
    if len(values)!=2 or any(not -1<v<1 for v in values):
        raise ValueError("Two interior policy parameters required")
    return [[(1-value)*F(1,2),(1+value)*F(1,2)] for value in theta]

def evaluate(theta,horizon,beta,gamma,reward,transition,terminal):
    pi=probabilities(theta); values=[None]*horizon+[terminal]
    z_values=[]; factors=[]
    for t in range(horizon-1,-1,-1):
        current=[]; current_z=[]; current_f=[]
        for s in range(2):
            reward_mean=sum(pi[s][a]*reward[s][a] for a in range(2))
            z=sum(pi[s][a]*transition[s][a][n]*values[t+1][n] for a in range(2) for n in range(2))
            current.append(reward_mean+beta*z+gamma*z*z)
            current_z.append(z); current_f.append(beta+2*gamma*z)
        values[t]=current; z_values.insert(0,current_z); factors.insert(0,current_f)
    return values,z_values,factors

def adjoint(theta,horizon,beta,gamma,reward,transition,terminal,initial,propagation="recursive"):
    pi=probabilities(theta)
    values,z,factors=evaluate(theta,horizon,beta,gamma,reward,transition,terminal)
    weights=list(initial); gradient=[F(0),F(0)]
    for t in range(horizon):
        for s in range(2):
            direct=(reward[s][1]-reward[s][0])*F(1,2)
            continuation=sum((transition[s][1][n]-transition[s][0][n])*values[t+1][n] for n in range(2))*F(1,2)
            gradient[s]+=weights[s]*(direct+factors[t][s]*continuation)
        gains=[1 if propagation=="unit" else beta if propagation=="linear_discount" else factors[t][s] for s in range(2)]
        weights=[sum(weights[s]*gains[s]*pi[s][a]*transition[s][a][n] for s in range(2) for a in range(2)) for n in range(2)]
    return tuple(gradient),values,factors

def exact_offpolicy(theta,horizon,reward,transition,values,factors,initial,behavior):
    pi=probabilities(theta)
    for s in range(2):
        if sum(behavior[s])!=1 or any(x<0 for x in behavior[s]):
            raise ValueError("Invalid behavior probability")
        for a in range(2):
            if pi[s][a]>0 and behavior[s][a]==0:
                raise ValueError("Behavior does not support target policy")
    gradient=[F(0),F(0)]; prefixes=0
    def visit(t,s,mass,importance,recursive_factor):
        nonlocal prefixes
        if t==horizon: return
        for a in range(2):
            if behavior[s][a]==0: continue
            prefixes+=1
            action_mass=mass*behavior[s][a]
            ratio=importance*pi[s][a]/behavior[s][a]
            score=F(1 if a else -1,2)/pi[s][a]
            continuation=sum(transition[s][a][n]*values[t+1][n] for n in range(2))
            gradient[s]+=action_mass*ratio*recursive_factor*score*(reward[s][a]+factors[t][s]*continuation)
            for n in range(2):
                visit(t+1,n,action_mass*transition[s][a][n],ratio,recursive_factor*factors[t][s])
    for s in range(2): visit(0,s,initial[s],F(1),F(1))
    return tuple(gradient),prefixes
