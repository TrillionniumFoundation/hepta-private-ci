"""Legal one-token histories followed by identical drives; exact rotation and memory bounds."""
import json
from math import exp, expm1, floor, log, log1p, sqrt


def run():
    h=.5;dt=.2;a=exp(-dt)
    period=dt*sqrt(3)
    d=h/(-expm1(-period))
    assert .15<d<1.85
    prior=(.4,1.4)
    v=[(1-a)*x for x in prior]
    w=[2*x for x in v]
    phases=[-log1p(-x/d) for x in v]
    jac=[1.,1.];hits=[0,0]
    phase_err=linear_err=jac_err=0.
    checkpoints={}
    tail=[]
    def shape(z):
        s=2*z
        return .2*exp(4-1/(s*(1-s))) if 0<s<1 else 0.
    for t in range(1,8193):
        for j in (0,1):
            free=a*v[j]+(1-a)*d
            if free>=h:
                hits[j]+=1
                v[j]=d*(free-h)/(d-h)
                jac[j]*=a*d/(d-h)
            else:
                v[j]=free
                jac[j]*=a
            w[j]=a*w[j]+2*(1-a)*d
            theta=(phases[j]+t*dt)%period
            expected=d*(-expm1(-theta))
            phase_err=max(phase_err,abs(expected-v[j]))
            by_rotation=exp(theta*-1 + phases[j]) # derivative at fixed t, through the phase coordinate
            jac_err=max(jac_err,abs(jac[j]-by_rotation))
        linear_err=max(linear_err, abs(abs(w[0]-w[1])-2*(1-a)*abs(prior[0]-prior[1])*exp(-t*dt)))
        delta=abs((w[0]+shape(v[0]))-(w[1]+shape(v[1])))
        bound=3.4*exp(-t*dt)+.2
        assert delta<=bound+1e-12
        if t in (16,32,128,1024,8192):
            checkpoints[t]=dict(drive_only_gap=abs(w[0]-w[1]),observed_phase_gap=delta,upper_bound=bound,
                                membrane_tangent=jac.copy(),total_hits=hits.copy())
        if t>7168: tail.append(delta)
    assert phase_err<1e-10 and jac_err<1e-9 and linear_err<1e-13 and max(tail)>.05
    return dict(dt=dt,shared_suffix_drive=d,continuous_period=period,initial_drives=prior,
                common_suffix_tokens=8192,legal_initial_membranes=[(1-a)*x for x in prior],
                worst_voltage_error_vs_rotation=phase_err,worst_pathwise_jacobian_error=jac_err,
                worst_linear_gap_error=linear_err,observed_gap_min_last_1024=min(tail),
                observed_gap_max_last_1024=max(tail),checkpoints=checkpoints)


if __name__=='__main__': print(json.dumps(run(),indent=2))
