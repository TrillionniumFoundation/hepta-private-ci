"""Finite observation tree with one optional, paid rollback at the actual decision boundary."""
from fractions import Fraction as F
from dataclasses import dataclass
from math import isqrt
from kernel import S,N,Mode,uniform,root,tv,guard,need,rational

WIDTH=1<<96
M=F(2)
BETA=F(1,2)
RHO=F(1,8)
FEE=F(1,128)
BASE=Mode()
C=1/(1+RHO)
L=M+BETA*M*M/2

def floor(x):return F(int((x*WIDTH)//1),WIDTH)
def ceil(x):return -floor(-x)
def clip(x):return min(F(0),max(-M,x))

@dataclass(frozen=True)
class Span:
    lo:F
    hi:F
    def __post_init__(self):
        need(type(self.lo) in (F,int) and type(self.hi) in (F,int) and self.lo<=self.hi)
        guard(self.lo,self.hi)
    def __sub__(self,x):
        return Span(self.lo-x.hi,self.hi-x.lo) if isinstance(x,Span) else Span(self.lo-x,self.hi-x)
    def pad(self,r):
        need(r>=0)
        return Span(clip(self.lo-r),clip(self.hi+r))
    def gate(self):
        return 'gain' if self.lo>0 else 'loss' if self.hi<0 else 'unresolved'
    def decimal(self,digits=17):
        # Outward conversion of exact rational endpoints. Never round to nearest for a strict decision.
        def format_int(i):
            a,b=divmod(abs(i),10**digits)
            return ('-' if i<0 else '')+str(a)+'.'+str(b).zfill(digits)
        return [format_int((self.lo*10**digits)//1),format_int(-((-self.hi*10**digits)//1))]
def exact(x):return Span(F(x),F(x))
def sqrt_enclosure(a):
    need(a>=0)
    v=(a.numerator*(WIDTH**2))//a.denominator
    k=isqrt(v)
    lo=F(k,WIDTH)
    hi=lo if lo*lo==a else F(k+1,WIDTH)
    need(lo*lo<=a<=hi*hi)
    guard(v)
    return Span(lo,hi)

def backup(p,values,cost,eps,beta=BETA,t=F(1)):
    need(all(type(x) in (int,F) for x in (*p,cost,eps,beta,t)))
    need(len(p)==len(values)>0 and min(p)>=0 and sum(p)==1 and 0<=eps<=1)
    t=F(t)
    need(cost>=0 and t>0 and 0<=beta<=1/M)
    r=1/(1+RHO*t)
    pad=eps*(M+beta*M*M/2)
    def endpoint(high):
        v=[a.hi if high else a.lo for a in values]
        need(-M<=min(v) and max(v)<=0)
        mu=sum(w*x for w,x in zip(p,v))
        var=sum(w*x*x for w,x in zip(p,v))-mu*mu
        guard(mu,var)
        z=sqrt_enclosure(1+var/t)
        phi=mu-beta*t*((z.lo if high else z.hi)-1)
        vphi=max(min(v),min(max(v),phi+(pad if high else -pad)))
        x=clip(r*(vphi-cost))
        return ceil(x) if high else floor(x)
    return Span(endpoint(False),endpoint(True))

def failures(m):return (0,1,1,2)[m]
def resets(m):return int(m>=2)
def paid(source,target):
    return F(failures(target)-failures(source),16)+F(resets(target)-resets(source),32)
def terminal(m,a,b):
    return -F(3,2) if m==3 else -F(1-b+(a^b)+(m==1),2)

def terminal_vector(m,fees=True):
    # States outside a mode's monotone support are assigned a declared harmless placeholder.
    return [exact(terminal(z,a,b)-(paid(m,z) if fees and z>=m else 0)) for z,a,b in S]


def solve(parent,child,*,backup_beta=BETA,fees=True,allow_revert=True,root_cost=FEE,force_policy=None):
    """parent and child are full bounded packets. Both action rows must be available for every nonterminal."""
    root_cost=rational(root_cost)
    need(0<=root_cost<=M and type(fees)==type(allow_revert)==bool)
    if force_policy is not None:
        need(allow_revert and type(force_policy)==tuple and len(force_policy)==N)
        need(all(a in (('stop',) if i>=12 else ('keep','revert')) for i,a in enumerate(force_policy)))
    a,b=parent,child
    old,active,roll=[],[],[]
    chosen=[]
    unclear=[]
    for j,(m,ready,spike) in enumerate(S):
        first_fee=paid(0,m) if fees else 0
        if m==3:
            end=exact(terminal(m,ready,spike)-first_fee)
            old.append(end);active.append(end);roll.append(end);chosen.append('stop')
            continue
        leaf=terminal_vector(m,fees)
        for packet in (a,b):
            need(not any(p and s[0]<m for p,s in zip(packet.rows[j],S)))
        unchanged=backup(a.rows[j],leaf,0,a.eps,backup_beta)-first_fee
        keep=backup(b.rows[j],leaf,0,b.eps,backup_beta)-first_fee
        undo=backup(a.rows[j],leaf,FEE,a.eps,backup_beta)-first_fee
        old.append(unchanged)
        active.append(keep)
        if allow_revert and min(keep.hi,undo.hi)>=max(keep.lo,undo.lo):unclear.append(j)
        selected=(undo.lo>keep.lo) if force_policy is None else (force_policy[j]=='revert')
        if allow_revert and selected:
            chosen.append('revert')
            roll.append(undo)
        else:
            chosen.append('keep')
            roll.append(keep)
    old_value=backup(root(a.rows),old,0,a.eps,backup_beta)
    hold_value=backup(root(b.rows),active,root_cost,b.eps,backup_beta)
    policy=backup(root(b.rows),roll,root_cost,b.eps,backup_beta)
    return dict(parent=old_value,keep=hold_value,policy=policy,gap=policy-old_value,
                keep_gap=hold_value-old_value,option=policy-hold_value,actions=chosen,unclear=unclear)

def transfer_error(bound):
    need(0<=bound<=1)
    one=min(M,C*L*bound)
    return min(M,C*(one+L*bound))

def transmission(base,perturbed):
    upper=[]
    for x,y in zip(base.rows,perturbed.rows):
        upper.append(min(F(1),tv(x,y)+base.eps+perturbed.eps))
    return max(upper)

def conservative(g,extra_tv=None,extra_cost=None):
    if extra_tv is None or extra_cost is None:return 'unknown'
    need(type(extra_tv) in (int,F) and type(extra_cost) in (int,F))
    need(0<=extra_tv<=1 and extra_cost>=0)
    guard(extra_tv,extra_cost)
    one=min(M,C*(L*extra_tv+extra_cost))
    w=min(M,C*(one+L*extra_tv+extra_cost))
    return Span(g.lo-w,g.hi+w).gate()

def summary(x):
    return dict(**{k:v.decimal() for k,v in x.items() if isinstance(v,Span)},unclear=x['unclear'],decision=x['gap'].gate(),
                keep_decision=x['keep_gap'].gate(),revert=[j for j,a in enumerate(x['actions']) if a=='revert'])
