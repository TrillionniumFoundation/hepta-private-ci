"""High-precision complete edit budgets; diagnostics, not interval certificates."""
import math
import mpmath as mp
import numpy as np


class ExactFields:
    def __init__(self,operator):
        p=operator.phase;m=p.model
        self.mu,self.D,self.r,self.reward,self.tau,self.H,self.R=map(mp.mpf,vars(m).values())
        disc=mp.sqrt(self.mu*self.mu+4*self.D*self.r)
        self.rp=(-self.mu+disc)/(2*self.D)
        self.rn=(-self.mu-disc)/(2*self.D)
        self.delta=mp.exp(-self.r*self.tau);self.eta=-mp.expm1(-self.r*self.tau)
        self.A,self.B,self.kappa,self.epsilon,self.gamma,self.relaxation=map(mp.mpf,
            (p.restoring,p.risk_weight,p.damping,p.epsilon,p.gamma,p.relaxation))
        self.h=mp.mpf(operator.h)
        self.den=1+self.h*self.epsilon*self.gamma
        self.d=1+self.h*self.kappa+self.h*self.h*self.epsilon/self.den
        self.q=mp.exp(-self.relaxation*self.h);self.alpha=1-self.q
        self.lo,self.hi=map(mp.mpf,p.boundary_box)
        low,high=self.frame(self.lo),self.frame(self.hi)
        product=(mp.mpf('.25') if low['hr']<=mp.mpf('.5')<=high['hr']
            else max(low['hr']*(1-low['hr']),high['hr']*(1-high['hr'])))
        self.M=high['amplitude'];self.Sp=self.M*(-self.rn)/2
        self.Sc=self.reward/(self.r*high['scale'])
        self.Scb=self.reward*(-self.rn)*(1-low['hH'])/(self.r*high['ell']*high['scale'])
        mb=2*self.delta*self.eta*product*low['ell']/high['risk_den']**2
        self.Spb=mb+self.M*low['ell']/2
        self.m=self.d-self.h*self.B*self.Sp
        self.Fb=self.A*self.Scb+self.B*self.Spb
        if not self.m>0:raise ArithmeticError('high-precision monotonicity bound is not positive')

    def frame(self,b):
        L=self.H-b;p,n=self.rp,self.rn
        z=mp.exp((n-p)*L);den=-mp.expm1((n-p)*L)
        a=-mp.expm1(n*L)*mp.exp(-p*L)/den
        bb=-mp.expm1(-p*L)/den
        def hitting(y):
            return (p*mp.exp(n*y)-n*z*mp.exp(p*y))/(p-n*z)
        scale=self.reward/self.r*(L-a*mp.expm1(p*L)/p-bb*mp.expm1(n*L)/n)
        hr,hH=hitting(self.R-b),hitting(L)
        risk_den=self.eta+self.delta*(1-hr)**2
        return dict(b=b,L=L,z=z,a=a,bb=bb,hr=hr,hH=hH,
            scale=scale,risk_den=risk_den,amplitude=self.eta/risk_den,
            ell=(-p*n)*(1-z)/(p-n*z))

    def channels(self,x,b):
        f=self.frame(b);y=min(max(x-b,mp.mpf(0)),f['L']);p,n=self.rp,self.rn
        if x<=b:c=mp.mpf(0)
        elif x>=self.H:c=mp.mpf(1)
        else:
            call=self.reward/self.r*(y-f['a']*mp.expm1(p*y)/p-f['bb']*mp.expm1(n*y)/n)
            c=call/f['scale']
        hitting=(p*mp.exp(n*y)-n*f['z']*mp.exp(p*y))/(p-n*f['z'])
        return c,f['amplitude']*hitting*(2-hitting)

    def sigmoid_target(self,logit):
        return self.lo+(self.hi-self.lo)/(1+mp.exp(-logit))

    def residuals(self,before,after,drive,target):
        x,v,b=before;z,vn,bn=after;c,p=self.channels(z,bn)
        scalar=self.d*z+self.h*self.A*c+self.h*self.B*p-(x+self.h*drive-self.h*v/self.den)
        recovery=vn-(v+self.h*self.epsilon*z)/self.den
        boundary=bn-self.q*b-self.alpha*target
        return scalar,recovery,boundary,c,p


def upward(value):
    value=float(value)
    if not math.isfinite(value) or value<0:raise ArithmeticError('finite nonnegative bound required')
    return float(np.nextafter(value,math.inf)) if value else 0.

def complete_budget(operator,nominal_before,desired_state,desired_observation,
                    target_raw,target_boundary,actual_before,actual_raw,step,*,digits=80):
    with mp.workdps(digits):
        f=ExactFields(operator)
        convert=lambda values:tuple(mp.mpf(float(v)) for v in values)
        nominal,desired,observation=map(convert,(nominal_before,desired_state,desired_observation))
        actual,after,raw,wanted=map(convert,(actual_before,step.after,actual_raw,target_raw))
        target=mp.mpf(float(target_boundary))
        used_target,used_drive=mp.mpf(float(step.control[1])),mp.mpf(float(step.control[0]))
        ga,rva,rba,ca,pa=f.residuals(actual,after,used_drive,used_target)
        gt,rvt,rbt,ct,pt=f.residuals(nominal,desired,wanted[0],target)
        sigmoid_actual=used_target-f.sigmoid_target(raw[1])
        sigmoid_target=target-f.sigmoid_target(wanted[1])
        delta_state=tuple(abs(a-b) for a,b in zip(actual,nominal))
        du,dl=abs(used_drive-wanted[0]),abs(raw[1]-wanted[1])
        target_error=(f.hi-f.lo)*dl/4+abs(sigmoid_actual)+abs(sigmoid_target)
        eb=f.q*delta_state[2]+f.alpha*target_error+abs(rba)+abs(rbt)
        ex=(delta_state[0]+f.h*du+f.h*delta_state[1]/f.den+
            f.h*f.Fb*eb+abs(ga)+abs(gt))/f.m
        ev=(delta_state[1]+f.h*f.epsilon*ex)/f.den+abs(rva)+abs(rvt)
        saved=convert(step.observation.value)
        call_actual,call_target=saved[0]-ca,ct-observation[0]
        risk_actual,risk_target=saved[1]-pa,pt-observation[1]
        margin_actual=saved[2]-(after[0]-after[2])
        margin_target=(desired[0]-desired[2])-observation[2]
        ec=f.Sc*ex+f.Scb*eb+abs(call_actual)+abs(call_target)
        ep=f.Sp*ex+f.Spb*eb+abs(risk_actual)+abs(risk_target)
        em=ex+eb+abs(margin_actual)+abs(margin_target)
        return dict(state=list(map(upward,(ex,ev,eb))),
            observation=list(map(upward,(ec,ep,em,eb))),
            delta_old_state=list(map(float,delta_state)),drive_residual=float(du),
            logit_residual=float(dl),target_boundary_error_bound=upward(target_error),
            residuals={name:float(value) for name,value in (
                ('actual_scalar',ga),('target_scalar',gt),
                ('actual_recovery',rva),('target_recovery',rvt),
                ('actual_boundary',rba),('target_boundary',rbt),
                ('actual_sigmoid',sigmoid_actual),('target_sigmoid',sigmoid_target),
                ('actual_call_observation',call_actual),('target_call_observation',call_target),
                ('actual_risk_observation',risk_actual),('target_risk_observation',risk_target),
                ('actual_margin_observation',margin_actual),('target_margin_observation',margin_target))},
            constants={name:float(value) for name,value in (
                ('monotonicity_margin',f.m),('risk_spatial_max',f.Sp),
                ('call_spatial_max',f.Sc),('call_shape_max',f.Scb),
                ('risk_shape_max',f.Spb),('force_shape_max',f.Fb),
                ('q',f.q),('alpha',f.alpha))},
            high_precision_digits=digits,
            numerical_scope='high-precision complete real-arithmetic inequalities; not outward interval certificates')
