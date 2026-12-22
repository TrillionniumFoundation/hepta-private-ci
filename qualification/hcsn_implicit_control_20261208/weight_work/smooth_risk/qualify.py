"""PDE, renewal, gradient and shared-QVI qualification of the C1 risk channel."""
from dataclasses import asdict,replace
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np

from model import Contract,SmoothRisk,shape
from integral_oracle import renewal_value,global_objective_value

HERE=Path(__file__).resolve().parent
BASE_PATH=HERE.parents[1]/'math_work/new_free_boundary/model.py'
spec=importlib.util.spec_from_file_location('_smooth_risk_qvi_reference',BASE_PATH)
QVI=importlib.util.module_from_spec(spec);sys.modules[spec.name]=QVI;spec.loader.exec_module(QVI)


def value(contract,x):return float(SmoothRisk(contract).evaluate(x)['risk_plus_events'])


def main():
    started=time.perf_counter()
    base_contracts=[QVI.Contract(drift=mu,volatility=sigma,discount=.3,reward_slope=1.,
                                reset_cost=.2,reset_level=.5,delay=delay)
                    for mu in (-.3,0.,.25) for sigma in (.4,.9) for delay in (0.,.2)]
    base_contracts.append(QVI.Contract(reset_level=-4.,delay=.2))
    qvi_solutions=[QVI.Solution(p) for p in base_contracts]
    contracts=[Contract(p.drift,p.volatility,p.discount,s.boundary,p.reset_level,p.delay)
               for p,s in zip(base_contracts,qvi_solutions)]
    contracts.extend([Contract(boundary=.3,reset_level=.3,delay=.2),
                      Contract(boundary=.3,reset_level=.1,delay=.2)])
    records=[];gradient_records=[]
    for idx,p in enumerate(contracts):
        risk=SmoothRisk(p)
        xs=p.boundary+np.array([-.2,0.,.05,.3,1.2])
        out=risk.evaluate(xs)
        at_boundary=value(p,p.boundary);at_reset=value(p,p.reset_level)
        active=xs>p.boundary
        residual=(p.discount*out['risk_plus_events']-p.drift*out['state_derivative']
                  -.5*p.volatility**2*out['state_second_derivative']-out['running_risk_source'])
        oracle=[]
        for y in (.05,.3,1.2):
            x=p.boundary+y
            actual=renewal_value(x,p.drift,p.volatility,p.discount,p.boundary,p.reset_level,
                                 p.delay,risk.amplitude,risk.kappa)
            expected=value(p,x)
            oracle.append({'margin':y,'expected':expected,'integral_value':actual['value'],
                           'relative_error':abs(actual['value']-expected)/(1+abs(expected)),
                           'hitting_integral_error':abs(actual['hit']-np.exp(-risk.kappa*y)),
                           'true_renewal_denominator':actual['true_renewal_denominator'],
                           'quadrature_error_estimates':actual['quadrature_absolute_error_estimates']})
        record={'index':idx,'contract':asdict(p),'kappa':risk.kappa,
                'reward_normalization_denominator':risk.denominator,
                'true_hit_renewal_denominator':risk.true_renewal_denominator,
                'value_matching_residual':abs(at_boundary-1-risk.delta*at_reset),
                'right_boundary_derivative':float(risk.evaluate(p.boundary)['state_derivative']),
                'maximum_relative_active_pde_residual':float(np.max(abs(residual[active])/(1+abs(out['running_risk_source'][active])))),
                'minimum_source_on_probed_domain':float(out['running_risk_source'].min()),
                'unscaled_source_boundary_derivative':risk.unscaled_source_boundary_derivative(),
                'unscaled_source_value_difference_at_boundary':float(at_boundary-risk.evaluate(p.boundary)['unscaled_source_reset_value']),
                'integral_oracle':oracle}
        if p.reset_level<=p.boundary:
            record['release_into_stop_identity_error']=abs(at_boundary-1/(-np.expm1(-p.discount*p.delay)))
        records.append(record)
        # Contact a=b is C1 but not generally C2; isolate its first-order
        # finite-difference convergence below instead of pretending C2 there.
        if p.reset_level==p.boundary:continue
        for x in (p.boundary-.2,p.boundary+.2,p.boundary+1.):
            derivatives=risk.evaluate(x)['derivatives']
            for name in ('state','drift','volatility','discount','boundary','reset_level','delay'):
                for h in (1e-4,1e-5,1e-6):
                    if name=='state':
                        fd=(value(p,x+h)-value(p,x-h))/(2*h)
                    elif name=='delay' and p.delay==0:
                        fd=(-3*value(p,x)+4*value(replace(p,delay=h),x)-value(replace(p,delay=2*h),x))/(2*h)
                    else:
                        plus=replace(p,**{name:getattr(p,name)+h});minus=replace(p,**{name:getattr(p,name)-h})
                        fd=(value(plus,x)-value(minus,x))/(2*h)
                    expected=float(derivatives[name])
                    gradient_records.append({'contract':idx,'state':x,'parameter':name,'step':h,
                                             'analytic':expected,'finite_difference':fd,
                                             'scaled_error':abs(fd-expected)/(1+abs(expected))})

    qvi_records=[]
    for p,base,rp in zip(base_contracts,qvi_solutions,contracts):
        risk=SmoothRisk(rp)
        xs=base.boundary+np.linspace(-1,2,31)
        u=base.evaluate(xs);rr=risk.evaluate(xs)
        ua=float(base.evaluate(p.reset_level)['value']);ra=value(rp,p.reset_level)
        for penalty in (0.,.2,2.):
            w=u['value']-penalty*rr['risk_plus_events']
            wx=u['value_state_derivative']-penalty*rr['state_derivative']
            wxx=u['value_state_second_derivative']-penalty*rr['state_second_derivative']
            cont=p.drift*wx+.5*p.volatility**2*wxx-p.discount*w+p.reward_slope*xs-penalty*rr['running_risk_source']
            intervention=-(p.reset_cost+penalty)+base.wait_discount*(ua-penalty*ra)-w
            probes=[]
            for y in (-.2,.2,1.):
                x=base.boundary+y
                actual=global_objective_value(x,p.drift,p.volatility,p.discount,base.boundary,p.reset_level,p.delay,
                                             risk.amplitude,risk.kappa,p.reward_slope,p.reset_cost,penalty)
                expected=float(base.evaluate(x)['value'])-penalty*value(rp,x)
                probes.append({'margin':y,'value':expected,'integral_value':actual['value'],
                               'scaled_error':abs(actual['value']-expected)/(1+abs(expected))})
            # All lambda derivatives hold with base b and source fixed.
            lam_h=1e-4
            xx=base.boundary+.3
            lo=global_objective_value(xx,p.drift,p.volatility,p.discount,base.boundary,p.reset_level,p.delay,
                                     risk.amplitude,risk.kappa,p.reward_slope,p.reset_cost,penalty)['value']
            hi=global_objective_value(xx,p.drift,p.volatility,p.discount,base.boundary,p.reset_level,p.delay,
                                     risk.amplitude,risk.kappa,p.reward_slope,p.reset_cost,penalty+lam_h)['value']
            fd=(hi-lo)/lam_h
            qvi_records.append({'base_contract':asdict(p),'base_regime':base.regime,'boundary':base.boundary,
                                'risk_penalty':penalty,
                                'maximum_positive_qvi_violation':float(max(0.,np.max(cont),np.max(intervention))),
                                'maximum_qvi_complementarity_residual':float(np.max(abs(np.maximum(cont,intervention)))),
                                'minimum_combined_continuation_advantage':float(np.min(-intervention)),
                                'maximum_stopping_continuation_residual':float(np.max(cont[xs<=base.boundary])),
                                'risk_sensitivity_scaled_error':abs(fd+value(rp,xx))/(1+abs(value(rp,xx))),
                                'objective_integral_oracle':probes})

    contact=SmoothRisk(Contract(boundary=.3,reset_level=.3,delay=.2))
    contact_checks=[]
    for h in (1e-2,1e-3,1e-4,1e-5):
        fd=(float(contact.evaluate(.3+h)['risk_plus_events'])-float(contact.evaluate(.3-h)['risk_plus_events']))/(2*h)
        contact_checks.append({'step':h,'centered_state_derivative_at_boundary':fd})
    rejections={}
    for name,kwargs in [('zero_delay_on_boundary',{'boundary':.3,'reset_level':.3,'delay':0.}),
                        ('zero_delay_below_boundary',{'boundary':.3,'reset_level':.1,'delay':0.})]:
        try:SmoothRisk(Contract(**kwargs));rejections[name]=False
        except ValueError:rejections[name]=True
    unstable=Contract(boundary=0.,reset_level=1e-5,delay=0.)
    try:SmoothRisk(unstable,minimum_denominator=1e-6);rejections['declared_denominator_floor']=False
    except ArithmeticError:rejections['declared_denominator_floor']=True
    shape_values=shape(np.array([-100.,0.,np.log(2.),100.]))
    summary={
        'risk_contracts':len(records),'integral_risk_points':sum(len(r['integral_oracle']) for r in records),
        'max_scaled_risk_integral_error':max(x['relative_error'] for r in records for x in r['integral_oracle']),
        'max_hit_laplace_integral_error':max(x['hitting_integral_error'] for r in records for x in r['integral_oracle']),
        'max_active_pde_scaled_residual':max(r['maximum_relative_active_pde_residual'] for r in records),
        'max_value_matching_residual':max(r['value_matching_residual'] for r in records),
        'gradient_comparisons':len(gradient_records),
        'max_gradient_scaled_error_by_step':{str(h):max(r['scaled_error'] for r in gradient_records if r['step']==h) for h in (1e-4,1e-5,1e-6)},
        'shared_qvi_contract_penalty_cases':len(qvi_records),
        'max_positive_qvi_violation':max(r['maximum_positive_qvi_violation'] for r in qvi_records),
        'max_qvi_complementarity_residual':max(r['maximum_qvi_complementarity_residual'] for r in qvi_records),
        'max_scaled_global_objective_integral_error':max(z['scaled_error'] for r in qvi_records for z in r['objective_integral_oracle']),
        'max_lambda_sensitivity_scaled_error':max(r['risk_sensitivity_scaled_error'] for r in qvi_records),
        'negative_control_max_unscaled_boundary_slope':max(abs(r['unscaled_source_boundary_derivative']) for r in records),
        'rejections':rejections}
    assert summary['max_scaled_risk_integral_error']<1e-8
    assert summary['max_scaled_global_objective_integral_error']<1e-8
    assert summary['max_positive_qvi_violation']<1e-9
    assert summary['max_gradient_scaled_error_by_step']['1e-05']<1e-5
    assert all(rejections.values())
    paths=[HERE/'model.py',HERE/'integral_oracle.py',Path(__file__),BASE_PATH]
    report={'status':'completed','summary':summary,'contracts':records,'gradient_records':gradient_records,
            'shared_qvi_checks':qvi_records,'contact_first_derivative_checks':contact_checks,
            'shape_values_at_minus100_zero_log2_plus100':shape_values.tolist(),
            'source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            'elapsed_seconds_context_only':time.perf_counter()-started,
            'scope':['New Brownian reset reward contract, not original He-Xiong default probability or put.',
                     'Source normalization depends on the chosen boundary/reset contract.',
                     'The shared QVI varies event cost and running penalty together; b/source are fixed when lambda varies.',
                     'C1 matching in the state variable does not remove the actual reset jump from an unaugmented value channel.',
                     'Numerical checks support the analytic proof; no task quality or training-speed measurement.']}
    (HERE/'RESULTS.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
