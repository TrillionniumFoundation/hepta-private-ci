"""Analytic observed geometry for the frozen hidden-state price model.

Production Hessians use posterior moments, not finite differences. Finite
differences and a separate terminal-state integral appear only in the audit.
"""
import argparse
import hashlib
import json
from math import exp, expm1, isfinite, log, pi, sqrt
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad, quad_vec
from scipy.special import log_ndtr

import study

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from quantization_bounds import censor_loss

UPPER6=np.triu_indices(6)


def signed_exp_difference(a, b):
    if a == b:
        return 0.
    if a > b:
        return exp(a)*(-expm1(b-a))
    return -exp(b)*(-expm1(a-b))


def weighted_censor(log_k, y, mu, time=study.H2, sigma=study.SIGMA2):
    """K1 times (S, S_mu, S_mumu), including the sign of the last entry."""
    width=sigma*sqrt(time)
    a,b=(y+mu*time)/width,(-y+mu*time)/width
    log_first=float(log_ndtr(a))
    reflection=-2*y*mu/(sigma*sigma)
    log_reflected=reflection+float(log_ndtr(b))
    gap=log_reflected-log_first
    scale=1+abs(log_first)+abs(log_reflected)+abs(reflection)
    if not isfinite(gap) or -gap <= 1e-7*scale:
        log_s=-float(censor_loss(y,mu,time,sigma))
    else:
        log_s=log_first+log(-expm1(gap))
    first=exp(log_k+log_reflected+log(2)+log(y)-2*log(sigma))
    positive=(log_k+log(2)+log(y)+.5*log(time)-3*log(sigma)
              -.5*a*a-.5*log(2*pi))
    negative=log_k+log_reflected+log(4)+2*log(y)-4*log(sigma)
    second=signed_exp_difference(positive,negative)
    return exp(log_k+log_s),first,second


class LouisEvaluator(study.Evaluator):
    """`evaluate` is the original score oracle; `louis` adds analytic curvature."""
    def __init__(self, observations, prices, base_loss, strict=False):
        super().__init__(observations,prices,base_loss,strict)
        u,_,kind,time=self.data.T
        valid=(np.isfinite(self.data).all() and np.all(u>0) and np.all(time>0)
               and np.isin(kind,(0.,1.,2.)).all()
               and np.all(time[kind==0] <= study.H1)
               and np.all(time[kind==1] <= study.H2)
               and np.all(time[kind==2] == study.H2))
        if not valid:
            raise ValueError('Observations violate the fixed three-type time schema.')
        self.louis_calls=0
        self.louis_last_theta=self.louis_last_result=None

    def row_louis(self, row, theta):
        u,s,kind,time=row
        z1=np.array([1.,s])
        mu1=theta[:2]@z1
        variance1,variance2=study.SIGMA1**2,study.SIGMA2**2
        if kind == 0:
            score=np.r_[z1*(-u-mu1*time)/variance1,np.zeros(4)]
            hessian=np.zeros((6,6))
            hessian[:2,:2]=time/variance1*np.outer(z1,z1)
            return study.log_hit(time,u,mu1,study.SIGMA1),score,hessian

        def integrand(y):
            log_k=study.log_kernel(y,study.H1,u,mu1,study.SIGMA1)
            if log_k < -800:
                return np.zeros(28)
            a,loss=self.cached_prices(float(y))
            z2=np.array([1.,s,a,loss])
            mu2=theta[2:]@z2
            first_score=(y-u-mu1*study.H1)/variance1
            score=np.empty(6)
            raw=np.empty((6,6))
            if kind == 1:
                weight=exp(log_k+study.log_hit(time,y,mu2,study.SIGMA2))
                second_score=(-y-mu2*time)/variance2
                score[:2]=weight*first_score*z1
                score[2:]=weight*second_score*z2
                raw[:2,:2]=weight*(study.H1/variance1-first_score**2)*np.outer(z1,z1)
                raw[:2,2:]=-weight*first_score*second_score*np.outer(z1,z2)
                raw[2:,2:]=weight*(time/variance2-second_score**2)*np.outer(z2,z2)
            else:
                weight,weighted_first,weighted_second=weighted_censor(log_k,y,mu2)
                score[:2]=weight*first_score*z1
                score[2:]=weighted_first*z2
                raw[:2,:2]=weight*(study.H1/variance1-first_score**2)*np.outer(z1,z1)
                raw[:2,2:]=-first_score*weighted_first*np.outer(z1,z2)
                # The +h/sigma^2 terms cancel algebraically before evaluation.
                raw[2:,2:]=-weighted_second*np.outer(z2,z2)
            raw[2:,:2]=raw[:2,2:].T
            return np.r_[weight,score,raw[UPPER6]]

        tight=self.strict
        while True:
            value,error,info=quad_vec(integrand,0.,np.inf,epsabs=1e-13 if tight else 1e-11,
                                      epsrel=5e-11 if tight else 2e-9,norm='max',
                                      limit=256 if tight else 128,full_output=True)
            self.quad_calls+=1
            self.integrand_evaluations+=int(info.neval)
            if not info.success or value[0] <= 0 or not np.isfinite(value).all():
                raise ArithmeticError('Louis positive-kernel quadrature failed: '+str(info.message))
            normalized_error=float(error/value[0])
            if normalized_error <= 1e-7 or tight:
                break
            tight=True
            self.refinements+=1
        if normalized_error > 1e-7:
            raise ArithmeticError('Louis quadrature exceeded the normalized error budget.')
        self.max_normalized_quad_error=max(self.max_normalized_quad_error,normalized_error)
        score=value[1:7]/value[0]
        raw=np.zeros((6,6))
        raw[UPPER6]=value[7:]/value[0]
        raw[(UPPER6[1],UPPER6[0])]=raw[UPPER6]
        return log(value[0]),score,raw+np.outer(score,score)

    def louis(self, theta):
        theta=np.asarray(theta,dtype=float)
        if theta.shape != (6,) or not np.isfinite(theta).all():
            raise ValueError('Require six finite model coefficients.')
        if self.louis_last_theta is not None and np.array_equal(theta,self.louis_last_theta):
            return self.louis_last_result
        self.calls+=1
        self.louis_calls+=1
        nll,score,hessian=0.,np.zeros(6),np.zeros((6,6))
        for row in self.data:
            lp,gradient,information=self.row_louis(row,theta)
            nll-=lp
            score+=gradient
            hessian+=information
        count=len(self.data)
        nll/=count
        hessian=hessian/count+study.RIDGE*np.eye(6)
        result=dict(nll=float(nll),objective=float(nll+.5*study.RIDGE*(theta@theta)),
                    gradient=-score/count+study.RIDGE*theta,hessian=.5*(hessian+hessian.T))
        if not np.isfinite(result['hessian']).all() or not np.isfinite(result['gradient']).all():
            raise ArithmeticError('Louis geometry is nonfinite.')
        self.louis_last_theta,self.louis_last_result=theta.copy(),result
        return result

    def diagnostics(self):
        result=super().diagnostics()
        result['analytic_hessian_calls']=self.louis_calls
        return result


def audit(prices, base_loss):
    rows=np.array([[.6,.2,0.,.17],[.5,-.3,1.,.35],[.4,.6,2.,study.H2]])
    cases=[(rows[j:j+1],study.TEACHER*.6) for j in range(3)]
    cases.append((rows,np.zeros(6)))
    cases.append((np.array([[.6,.2,1.,.5]]),np.array([-.25,.35,1.101024520157332,
                  -1.8141398852129078,-2.187610405559024,1.7700884294577834])))
    checks=[]
    for data,theta in cases:
        geometry=LouisEvaluator(data,prices,base_loss).louis(theta)
        reference=study.Evaluator(data,prices,base_loss)
        original=reference.evaluate(theta)
        step=2e-5
        fd=np.column_stack([(reference.evaluate(theta+d)['gradient']-reference.evaluate(theta-d)['gradient'])/(2*step)
                            for d in np.eye(6)*step])
        error=float(np.max(abs(fd-geometry['hessian'])))
        score_error=float(np.max(abs(original['gradient']-geometry['gradient'])))
        assert error<2e-7 and score_error<1e-8 and abs(original['objective']-geometry['objective'])<1e-9
        checks.append(dict(observations=data.tolist(),parameters=theta.tolist(),hessian_fd_max_error=error,
                           independent_score_max_error=score_error,objective_difference=abs(original['objective']-geometry['objective']),
                           minimum_hessian_eigenvalue=float(np.linalg.eigvalsh(geometry['hessian'])[0])))
    terminal=[]
    for y,mu in ((.1,-1.5),(.6,.2),(1.3,1.2)):
        mass,first,second=weighted_censor(0.,y,mu)
        def integrand(v,power):
            return exp(study.log_kernel(v,study.H2,y,mu,study.SIGMA2))*((v-y-mu*study.H2)/study.SIGMA2**2)**power
        direct=[quad(lambda v:integrand(v,p),0,np.inf,epsabs=1e-12,epsrel=1e-11)[0] for p in (1,2)]
        expected_second=study.H2/study.SIGMA2**2*mass+second
        error=max(abs(direct[0]-first),abs(direct[1]-expected_second))
        assert error<1e-9
        terminal.append(dict(start=y,drift=mu,first_score_moment=first,second_score_moment=expected_second,
                             independent_terminal_integral_max_error=error))
    return dict(hessian_checks=checks,terminal_moment_checks=terminal,
                production_hessian='analytic posterior moments; finite differences used only for this independent audit')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('louis_geometry_checks.json'))
    args=parser.parse_args()
    native=Path(__file__).resolve().parents[3]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
    sys.path.insert(0,str(native))
    from native_graph import prices,BASE_LOSS
    report=audit(prices,BASE_LOSS)
    paths=[Path(__file__),Path(study.__file__),Path(__file__).resolve().parents[1]/'quantization_bounds.py',
           native/'native_graph.py',native/'native_contract.py']
    report['source_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(max_hessian_error=max(r['hessian_fd_max_error'] for r in report['hessian_checks']),
                          max_terminal_moment_error=max(r['independent_terminal_integral_max_error'] for r in report['terminal_moment_checks']))))
