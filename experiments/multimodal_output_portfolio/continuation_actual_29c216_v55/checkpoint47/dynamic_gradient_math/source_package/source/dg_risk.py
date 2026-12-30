"""Whole-child-interval G/q/g enclosures; no midpoint equals true-value claim."""
from fractions import Fraction as F
import dg_interval as I
import dg_contract as C


def evaluate(p, values, h, beta):
    C.need(type(p) in (list,tuple) and len(p) in (2,16) and len(values)==len(p)
           and all(type(x) is F and x>0 for x in p) and sum(p,F(0))==1, 'Positive normalized law')
    C.need((len(p),h,beta) in ((16,C.H,C.BETA),(2,C.INITIAL_H,C.INITIAL_BETA)), 'Fixed original risk clocks')
    C.need(all(C.K[0]<=v[0]<=v[1]<=C.K[1] for v in values), 'Whole value intervals inside the cash box')
    width=C.K[1]-C.K[0]
    mean=I.total(I.scale(v,w) for w,v in zip(p,values))
    centered=I.total(I.scale(I.square(I.sub(v,mean)),w) for w,v in zip(p,values))
    pairwise=I.total(I.scale(I.square(I.sub(values[i],values[j])),p[i]*p[j])
                     for i in range(len(p)) for j in range(i+1,len(p)))
    cap=I.iv(F(0),width*width/4)
    centered,pairwise=I.meet(centered,cap),I.meet(pairwise,cap)
    variance=I.iv(min(centered[0],pairwise[0]),max(centered[1],pairwise[1]))
    radicand=I.add(I.iv(F(1)),I.scale(variance,1/h))
    sigma=I.sqrt_enclosure(radicand)
    raw=I.sub(mean,I.scale(I.sub(sigma,I.iv(F(1))),h*beta))
    value=I.meet(raw,I.iv(min(v[0] for v in values),max(v[1] for v in values)))
    q,g=[],[]
    for w,v in zip(p,values):
        diff=I.sub(v,mean)
        qi=I.scale(I.sub(I.iv(F(1)),I.scale(I.div(diff,sigma),beta)),w)
        qi=I.meet(qi,I.iv(w*(1-beta*width),w*(1+beta*width)))
        C.need(qi[0]>0, 'Strict positive-box cotangent')
        q.append(qi)
        g.append(I.sub(v,I.scale(I.div(I.square(diff),sigma),beta/2)))
    summed=I.total(q)
    C.need(summed[0]<=1<=summed[1], 'Cash-additive q sum encloses one')
    return {'p':tuple(p),'children':tuple(values),'h':h,'beta':beta,
            'mean':mean,'centered_variance':centered,'pairwise_variance':pairwise,
            'variance':variance,'radicand':radicand,'sigma':sigma,'value':value,
            'q':tuple(q),'g':tuple(g),'full_child_intervals_used':True,
            'gauge':'v-beta*(v-mean)^2/(2*sigma); simplex tangent only',
            'actual_primitive_error_qualified':False}
