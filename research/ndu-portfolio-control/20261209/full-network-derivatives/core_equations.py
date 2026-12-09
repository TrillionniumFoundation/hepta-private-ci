"""Independent finite, conditional, scalar Brownian-bridge and ordinary-gate adjoints."""
import mpmath as mp
import numpy as np
from scipy.special import expit


def bridge_derivatives(x, b, mu, sigma, time, y, hit):
    # Conditional on the event, hold the normalized killed-CDF quantile fixed.
    with mp.workdps(85):
        x,b,mu,sigma,time,y=map(lambda v:mp.mpf(float(v)),(x,b,mu,sigma,time,y))
        root=mp.sqrt(time)
        s=sigma*root
        distance=b-x
        ell=2*mu*distance/sigma**2
        E=mp.exp(ell)
        cdf=lambda z:mp.erfc(-z/mp.sqrt(2))/2
        pdf=lambda z:mp.exp(-z*z/2)/mp.sqrt(2*mp.pi)
        a=(mu*time-distance)/s
        q=(-mu*time-distance)/s
        H=cdf(a)+E*cdf(q)
        # Express survival directly using complements to preserve tail accuracy.
        S=cdf(-a)-E*cdf(q)
        assert H>0 and S>0 and distance>0
        if not hit:
            u=(y-x-mu*time)/s
            v=(y-2*b+x-mu*time)/s
            quantile=(cdf(u)-E*cdf(v))/S
            density=(pdf(u)-E*pdf(v))/s
            assert density>0 and 0<=quantile<=1
        score=[]
        transport=[]
        for dx,db,dm,dsigma in ((1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,1)):
            dd=db-dx
            ds=dsigma*root
            dE_log=2*(dm*distance+mu*dd)/sigma**2-4*mu*distance*dsigma/sigma**3
            da=(dm*time-dd-a*ds)/s
            dq=(-dm*time-dd-q*ds)/s
            dh=pdf(a)*da+E*(cdf(q)*dE_log+pdf(q)*dq)
            score.append(float(dh/H if hit else -dh/S))
            if hit:
                transport.append(0.)
            else:
                du=(-dx-dm*time-u*ds)/s
                dv=(-2*db+dx-dm*time-v*ds)/s
                dA=pdf(u)*du-E*(dE_log*cdf(v)+pdf(v)*dv)
                transport.append(float((-quantile*dh-dA)/density))
        return np.array(transport),np.array(score)


def manual_core(model, signal, prior, after, aux, gout, next_adj, coef):
    mode=model.config["mode"]
    assert model.config["depth"]==1 and mode in {"dual","ordinary"} and model.config["boundary"]=="direct"
    row={k:v.detach().numpy() for k,v in prior["core"][0].items()}
    following={k:v.detach().numpy() for k,v in after["core"][0].items()}
    trace={k:(v.detach().numpy() if hasattr(v,"detach") else v) for k,v in aux["trace"][0].items()}
    A=lambda k:model.W["core.layers.0."+k]
    prefix="core.layers.0."
    sp=lambda x:np.logaddexp(0.,x)
    x=signal
    centered=x-x.mean(1,keepdims=True)
    inv=1/np.sqrt((centered*centered).mean(1,keepdims=True)+1e-5)
    xhat=centered*inv
    signal_norm=xhat*A("norm.weight")+A("norm.bias")
    content=row["content"]
    volts=row["voltage"]
    adaptation=row["adaptation"]
    last=row["event"]
    h=following["event"]
    dt=trace["duration"]
    joint=np.concatenate([signal_norm,content],axis=1)
    gates=expit(model.linear(prefix+"channel_gates",joint))
    gr,gg=np.split(gates,2,axis=1)
    drift_in=np.tanh(model.linear(prefix+"drift_input",signal_norm))
    drift=A("drift_bias")+drift_in-sp(A("raw_recovery"))*gr*volts+sp(A("raw_regeneration"))*gg*last-adaptation
    sigma=sp(A("raw_diffusion"))+1e-4
    bar=sp(A("raw_boundary"))+1e-4
    model.good_forward(drift,trace["drift"])
    model.good_forward(sigma[None,:],trace["diffusion"])
    model.good_forward(bar[None,:],trace["boundary"])
    cand=np.tanh(model.linear(prefix+"content_input",signal_norm)+model.linear(prefix+"content_state",content))
    left=(1-h)*np.exp(-sp(A("raw_content_rate"))*dt)
    cn=left*content+(1-left)*cand
    model.good_forward(cn,following["content"])
    decay=np.exp(-sp(A("raw_adaptation_decay"))*dt)
    model.good_forward(adaptation*decay+sp(A("raw_adaptation"))*h,following["adaptation"])
    model.good_forward(np.tanh(signal+model.linear(prefix+"output",cn)),after["shared"].numpy())
    dcontent=next_adj[0]["content"]+model.reverse_linear(prefix+"output",cn,gout)
    dv=next_adj[0]["voltage"]
    da=next_adj[0]["adaptation"]
    old_c=dcontent*left
    model.accumulate(prefix+"raw_content_rate",(dcontent*(cand-content)*left*dt*expit(A("raw_content_rate"))).sum(0))
    dcand=dcontent*(1-left)*(1-cand*cand)
    dsig=model.reverse_linear(prefix+"content_input",signal_norm,dcand)
    old_c+=model.reverse_linear(prefix+"content_state",content,dcand)
    old_a=da*decay
    model.accumulate(prefix+"raw_adaptation",(da*h*expit(A("raw_adaptation"))).sum(0))
    model.accumulate(prefix+"raw_adaptation_decay",(-da*adaptation*dt*decay*expit(A("raw_adaptation_decay"))).sum(0))
    if mode=="ordinary":
        sig=trace["diffusion"]
        mu=trace["drift"]
        b=trace["boundary"]
        gaussian=trace["gaussian"]
        logit=(dt*mu-(b-volts))/(sig*np.sqrt(dt))
        scaled=coef*(h-expit(logit))
        surv=(1-h)*dv
        old_v=surv+scaled/(sig*np.sqrt(dt))
        db=-scaled/(sig*np.sqrt(dt))
        dmu=dt*(surv+scaled/(sig*np.sqrt(dt)))
        dsg=surv*np.sqrt(dt)*gaussian-scaled*logit/sig
        model.ordinary_coordinates+=h.size
    else:
        gradients=np.zeros((4,h.size))
        for j in range(h.size):
            path,score=bridge_derivatives(volts[0,j],trace["boundary"][0,j],trace["drift"][0,j],trace["diffusion"][0,j],
                                           dt[0,j],following["voltage"][0,j],bool(h[0,j]))
            gradients[:,j]=dv[0,j]*path+coef*score
        old_v,db,dmu,dsg=[v[None,:].copy() for v in gradients]
        model.bridge_coordinates+=h.size
    model.accumulate(prefix+"raw_diffusion",(dsg*expit(A("raw_diffusion"))).sum(0))
    model.accumulate(prefix+"raw_boundary",(db*expit(A("raw_boundary"))).sum(0))
    model.accumulate(prefix+"drift_bias",dmu.sum(0))
    dsig+=model.reverse_linear(prefix+"drift_input",signal_norm,dmu*(1-drift_in*drift_in))
    old_v-=dmu*sp(A("raw_recovery"))*gr
    old_a-=dmu
    old_h=dmu*sp(A("raw_regeneration"))*gg
    model.accumulate(prefix+"raw_recovery",(-dmu*volts*gr*expit(A("raw_recovery"))).sum(0))
    model.accumulate(prefix+"raw_regeneration",(dmu*last*gg*expit(A("raw_regeneration"))).sum(0))
    dg=np.concatenate([-dmu*volts*sp(A("raw_recovery")),dmu*last*sp(A("raw_regeneration"))],axis=1)*gates*(1-gates)
    ds_gate,dc_gate=np.split(model.reverse_linear(prefix+"channel_gates",joint,dg),2,axis=1)
    dsig+=ds_gate
    old_c+=dc_gate
    model.accumulate(prefix+"norm.weight",(dsig*xhat).sum(0))
    model.accumulate(prefix+"norm.bias",dsig.sum(0))
    dhat=dsig*A("norm.weight")
    inp=gout+inv*(dhat-dhat.mean(1,keepdims=True)-xhat*(dhat*xhat).mean(1,keepdims=True))
    return inp,[{"content":old_c,"voltage":old_v,"adaptation":old_a,"event":old_h}]
