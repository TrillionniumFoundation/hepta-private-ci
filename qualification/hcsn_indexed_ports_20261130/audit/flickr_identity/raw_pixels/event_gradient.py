"""Exact event information and terminal-sample gradient noise under a scaled original-debt wall."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.special import ndtr

from rawscan import acquire,physical_models,sha_file


def stats(a):
    aa=np.asarray(a,dtype='f8')
    return dict(min=float(aa.min()),q01=float(np.quantile(aa,.01)),median=float(np.median(aa)),
                mean=float(np.mean(aa)),q99=float(np.quantile(aa,.99)),max=float(aa.max()))


def execute(archive,tablefile,namesfile,output):
    names=namesfile.read_text().splitlines()[:128]
    apertures,source=acquire(archive,names)
    x=.38+.22*(2*apertures[:,0,:,0].astype('f8')-1)
    v=.38+.22*(2*apertures[:,0,:,1].astype('f8')-1)
    table=json.loads(tablefile.read_bytes());h=physical_models(table)[0]['original']
    equity=CubicHermiteSpline(table['knots'],table['equity'],table['equity_slope'])
    debt=CubicHermiteSpline(table['knots'],table['credit'],table['credit_slope'])
    variance=lambda y:.22**2+4*(.025*equity(y)+.018*debt(y))
    grid=np.linspace(0,1.10,12289)
    Z=PchipInterpolator(grid,cumulative_simpson(1/np.sqrt(variance(grid)),x=grid,initial=0.))
    z=Z(x);mu=-.25
    hz=-2*np.exp(-.5*(z+mu)**2)/np.sqrt(2*np.pi)-2*mu*np.exp(-2*mu*z)*ndtr(mu-z)
    dq=-(1+x)*hz/np.sqrt(variance(x));q=h(x)
    r0=h((1+v)*np.exp(.06)-1);r1=h((1+v)*np.exp(-.06)-1)
    p=(1-q)*r0+q*r1;g=dq*(r1-r0)
    def full(theta):
        prior=h((1+x)*np.exp(-theta)-1)
        return (1-prior)*r0+prior*r1
    delta=1e-5;fd=(full(delta)-full(-delta))/(2*delta)
    assert np.max(np.abs(g-fd))<2.e-8
    iscore=dq**2/(q*(1-q));iy=g**2/(p*(1-p))
    rho2=(r1-r0)**2*q*(1-q)/(p*(1-p))
    assert np.allclose(rho2,iy/iscore,rtol=2e-15,atol=1e-15) and rho2.max()<=1
    base=(1-q)*r1+q*r0
    var=dq**2*(r1*(1-r1)/q+r0*(1-r0)/(1-q))
    am=np.zeros_like(q);a2=np.zeros_like(q);conditional=[]
    for early in (0,1):
        rs=r1 if early else r0;ps=q if early else 1-q
        score=(early-q)*dq/(q*(1-q))
        conditional.append((rs-base)*score)
        for late in (0,1):
            py=rs if late else 1-rs
            G=(late-base)*score
            am+=ps*py*G;a2+=ps*py*G**2
    assert np.max(abs(am-g))<1e-13 and np.max(abs(a2-am**2-var))<1e-13
    ce=max(float(np.max(abs(m-g))) for m in conditional);assert ce<1e-13
    n=np.ceil(16*var/g**2)
    rng=np.random.default_rng(81306444);square=0.;sum_mean=0.;nrep=128
    for j in range(nrep):
        S=rng.random(q.shape)<q;Y=rng.random(q.shape)<np.where(S,r1,r0)
        estimate=(Y.astype('f8')-base)*(S.astype('f8')-q)*dq/(q*(1-q))
        square+=float(np.mean((estimate-g)**2));sum_mean+=float(estimate.mean())
    info=dict(datasets=dict(official_archive=sha_file(archive),native_price_table=sha_file(tablefile),
              ordered_128_pixel_sha256=hashlib.sha256(('\n'.join(source)+'\n').encode()).hexdigest(),real_photos=128,
              distinct_apertures=int(q.size),subset='training indices 0..127; original gamma=1'),
              d_wall_d_log_scale=stats(g),analytic_gradient_abs_fd=stats(abs(g-fd)),
              event_rate_early=stats(q),event_rate_late=stats(p),fisher_relative_terminal_to_complete=stats(rho2),
              joint_independent_cells_fisher_ratio=float(iy.sum()/iscore.sum()),
              conditional_baseline_zero_gradient_residual=ce,
              irreducible_variance_per_aperture=stats(var),sample_size_for_25pct_relative_RMSE=stats(n),
              monte_carlo=dict(seed=81306444,replications=nrep,number_of_binary_pairs=nrep*q.size,
                        measured_mean_sq_error=square/nrep,expected_mean_sq_error=float(np.mean(var)),
                        observed_score_mean=sum_mean/nrep,true_score_mean=float(g.mean())),
              exact_four_outcome_mean_max_error=float(np.max(abs(am-g))),
              exact_four_outcome_variance_max_error=float(np.max(abs(a2-am**2-var))))
    with output.open('x') as f:json.dump(info,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(info))


if __name__=='__main__':execute(*(Path(x) for x in sys.argv[1:]))
