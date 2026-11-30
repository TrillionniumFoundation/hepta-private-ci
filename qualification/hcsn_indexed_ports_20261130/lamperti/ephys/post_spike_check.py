"""Direct integration over one latent precision and a same-wall history counterexample."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import gammaln
from real_counts import point
from gamma_closed_port import logtails
from post_spike import hitlog


def prior(logw,k,b):
    return k*np.log(b)-gammaln(k)+k*logw-b*np.exp(logw)


def event(logw,d,m,t):
    return .5*logw+np.log(d)-.5*np.log(2*np.pi)-1.5*np.log(t)-np.exp(logw)*(d+m*t)**2/(2*t)


def check(k,b,d,m,t,dr,H):
    def numer(logw,surv):
        base=prior(logw,k,b)+event(logw,d,m,t);root=np.exp(logw/2)
        if surv:base+=point(root*dr,root*m,H)[0]
        return np.exp(base)
    den=quad(numer,-40,8,args=(False,),epsabs=1e-12,epsrel=1e-11)[0]
    A=quad(numer,-40,8,args=(True,),epsabs=1e-12,epsrel=1e-11)[0]/den
    bp=b+(d+m*t)**2/(2*t)
    pred=np.exp(logtails(dr,m,bp,k+.5,H)[0])
    norm=quad(lambda u:np.exp(hitlog(dr,m,bp,k+.5,u)),0,H,epsabs=1e-12,epsrel=1e-10)[0]+pred
    return dict(quad= A,posterior=pred,difference=abs(A-pred),total=norm)


def main():
    out=[check(1.4,.7,.8,m,.27,.48,.75) for m in (-.6,0.,.55)]
    assert max(z['difference'] for z in out)<4e-10 and max(abs(z['total']-1) for z in out)<4e-10
    # Both histories begin at the same d and have identical last-hit clock/count,
    # elapsed time, physical reset position, and drift.
    k=1.25;b=.7;d=.6;r=.05;final=.8;H=.7;m=0.
    packet=[]
    for tfirst in (.12,.375):
        intervals=(tfirst,final-tfirst-r)
        bpost=b+sum((d+m*t)**2/(2*t) for t in intervals);kpost=k+1
        packet.append(dict(tfirst=tfirst,last_hit=final,reset=d,shape=kpost,rate=bpost,
                     next_hit=float(np.exp(logtails(d,m,bpost,kpost,H)[1]))))
    assert abs(packet[0]['next_hit']-packet[1]['next_hit'])>.025
    Path('post_spike_check.json').write_text(json.dumps(dict(integration=out,same_wall_count_last_time=packet),indent=2)+'\n')


if __name__=='__main__':main()
