#!/usr/bin/env python3
"""High-precision finite CE value/payoff/logit/eta derivative reference."""
from decimal import Decimal,localcontext

def number(x): return x if isinstance(x,Decimal) else Decimal(str(x))

def validate(logits,utilities,eta):
    z,u=list(map(number,logits)),list(map(number,utilities)); eta=number(eta)
    if not z or len(z)!=len(u) or any(not v.is_finite() for v in z+u+[eta]) or eta<0:
        raise ValueError("equal nonempty finite logits/utilities and nonnegative eta required")
    return z,u,eta

def softmax(z):
    anchor=max(z); weights=[(v-anchor).exp() for v in z]; total=sum(weights)
    return [v/total for v in weights]

def value(logits,utilities,eta,precision=90):
    """Independent anchor-probability scalar evaluator, no derivatives."""
    with localcontext() as ctx:
        ctx.prec=precision; z,u,eta=validate(logits,utilities,eta); p=softmax(z)
        if eta==0: return sum(a*b for a,b in zip(p,u))
        anchor=min(u)
        normalizer=sum(a*(-eta*(b-anchor)).exp() for a,b in zip(p,u))
        return anchor-normalizer.ln()/eta

def derivatives(logits,utilities,eta,precision=90):
    """Coordinates are logits, payoff values and eta, not network parameters."""
    with localcontext() as ctx:
        ctx.prec=precision; z,u,eta=validate(logits,utilities,eta); p=softmax(z)
        mu=sum(a*b for a,b in zip(p,u))
        if eta==0:
            var=sum(a*(b-mu)**2 for a,b in zip(p,u))
            return dict(value=mu,p=p,w=p,utility=p,
                logits=[a*(b-mu) for a,b in zip(p,u)],eta=-var/2,
                kl=Decimal(0),eta_identity_error=Decimal(0))
        tilted=[a-eta*b for a,b in zip(z,u)]; w=softmax(tilted)
        def lse(v):
            anchor=max(v); return anchor+sum((x-anchor).exp() for x in v).ln()
        result=(lse(z)-lse(tilted))/eta
        logits_gradient=[(a-b)/eta for a,b in zip(p,w)]
        kl=sum(q*(q/p0).ln() for p0,q in zip(p,w))
        eta_gradient=-kl/(eta*eta)
        alternative=(sum(q*x for q,x in zip(w,u))-result)/eta
        return dict(value=result,p=p,w=w,utility=w,logits=logits_gradient,
            eta=eta_gradient,kl=kl,eta_identity_error=abs(eta_gradient-alternative))

def directional(logits,utilities,eta,dlogits,dutilities,deta,precision=90):
    with localcontext() as ctx:
        ctx.prec=precision; result=derivatives(logits,utilities,eta,precision)
        dlogits,dutilities=list(map(number,dlogits)),list(map(number,dutilities)); deta=number(deta)
        if len(dlogits)!=len(result["p"]) or len(dutilities)!=len(result["p"]) or any(not x.is_finite() for x in dlogits+dutilities+[deta]):
            raise ValueError("direction geometry/finite")
        gradient=sum(g*number(v) for g,v in zip(result["logits"],dlogits))
        gradient+=sum(g*number(v) for g,v in zip(result["utility"],dutilities))
        gradient+=result["eta"]*number(deta)
        return result,gradient

def two_level(theta):
    """All local laws, terminal values and etas share one scalar parameter."""
    with localcontext() as ctx:
        ctx.prec=90; t=number(theta)
        z0=[t/3,-t/5]; dz0=[Decimal(1)/3,-Decimal(1)/5]
        z1=[[Decimal("-.2")+t/7,Decimal(".4")-t/11],
            [Decimal(".1")-t/13,Decimal("-.3")+t/17]]
        dz1=[[Decimal(1)/7,-Decimal(1)/11],[-Decimal(1)/13,Decimal(1)/17]]
        us=[[Decimal("-.4")+t/2,Decimal(".8")-t/3],
            [Decimal(".2")+t/5,Decimal("1.1")+t/7]]
        dus=[[Decimal(1)/2,-Decimal(1)/3],[Decimal(1)/5,Decimal(1)/7]]
        inner_eta=[Decimal(1)+t/19,Decimal(3)-t/23]
        deta=[Decimal(1)/19,-Decimal(1)/23]
        pairs=[directional(z,u,e,dz,du,de) for z,u,e,dz,du,de in zip(z1,us,inner_eta,dz1,dus,deta)]
        outer,grad=directional(z0,[r["value"] for r,g in pairs],Decimal(2)+t/29,
            dz0,[g for r,g in pairs],Decimal(1)/29)
        return outer["value"]-Decimal(".03")-t/31,grad-Decimal(1)/31

def two_level_value(theta):
    """Value-only recursion with a separate CE evaluation route."""
    with localcontext() as ctx:
        ctx.prec=90; t=number(theta)
        v0=value([Decimal("-.2")+t/7,Decimal(".4")-t/11],
                 [Decimal("-.4")+t/2,Decimal(".8")-t/3],Decimal(1)+t/19)
        v1=value([Decimal(".1")-t/13,Decimal("-.3")+t/17],
                 [Decimal(".2")+t/5,Decimal("1.1")+t/7],Decimal(3)-t/23)
        return value([t/3,-t/5],[v0,v1],Decimal(2)+t/29)-Decimal(".03")-t/31

def observation_value(theta,eta,freeze_marginal=False):
    """Bayes-coupled observation law; optional deliberately different target."""
    with localcontext() as ctx:
        ctx.prec=90; t=number(theta); eta=number(eta)
        logodds=(Decimal(1)/3).ln()+t; a=1/(1+(-logodds).exp()); b=Decimal(".5")
        marginal=[(2-a-b)/2,(a+b)/2]
        correct=[(1-a)/(2-a-b),b/(a+b)]
        child=[value([(1-r).ln(),r.ln()],[0,1],eta) for r in correct]
        if freeze_marginal: marginal=[Decimal(5)/8,Decimal(3)/8]
        nested=value([x.ln() for x in marginal],child,eta)
        success=(1-a+b)/2
        joint=value([(1-success).ln(),success.ln()],[0,1],eta)
        return nested,joint
