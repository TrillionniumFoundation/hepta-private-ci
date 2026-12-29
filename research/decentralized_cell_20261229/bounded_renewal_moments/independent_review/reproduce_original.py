from pathlib import Path
import json, hashlib, math, sys, types
import sympy as sp
sys.dont_write_bytecode=True
r=Path(__file__).resolve().parent/'original_inputs';saved=json.loads((r/'RESULTS.json').read_text())
for n,h in saved['source_sha256'].items(): assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h
assert hashlib.sha256((r/'upstream_moment_risk.py').read_bytes()).hexdigest()==saved['upstream_moment_risk_sha256']
q,z,h=sp.symbols('q z h');a=1-q;half=sp.Rational(1,2)
M=sp.zeros(6);M[0,0]=-h;M[0,1]=half;M[1,0]=q*q*h;M[1,1]=-half;M[2,2]=-h;M[2,3]=half;M[3,0]=q*a*h;M[3,2]=q*h;M[3,3]=-half;M[4,0]=a*h;M[4,2]=a*h;M[5,0]=a*a*h;M[5,2]=2*a*h
def phi(x,ready): return sp.Matrix([x*x*ready,x*x*(1-ready),x*(1-x)*ready,x*(1-x)*(1-ready),1-x,(1-x)**2])
identities=[]
for ready in (0,1):
 f=phi(z,ready);generator=h*(phi(q*z,0)-f) if ready else half*(phi(z,1)-f)
 identities.extend(sp.expand(v)==0 for v in generator-M*f)
assert len(identities)==12 and all(identities)
def module(name,path):
 m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(path.read_text(),str(path),'exec'),m.__dict__);return m
lift=module('independent_renewal_lift',r/'lift.py');risk=module('independent_renewal_risk',r/'upstream_moment_risk.py')
lifted=lift.moment_lift([lift.Segment(1.,.5)],.2,.4)
bad=risk.Driver(dt=1e308,rho=1e308,curvature=0.,beta=.3)
out=lift.bounded_utility(lifted,bad,risk.from_moments)
assert not math.isfinite(out['implicit_residual'])
selected=[]
for target in [(1.,1.,2.,1.),(.5,.4,20.,.2)]:
 row=next(v for v in saved['checks'] if v['name']=='capped-law-bound' and tuple(v[k] for k in ['h','initial','duration','eta'])==target)
 C=row['utility']['inverse_lipschitz'];residual=row['utility']['implicit_residual']+row['capped_utility']['implicit_residual'];delta=row['utility']['value']-row['capped_utility']['value'];bound=C*(row['tail_bound']+residual)
 assert -2e-12<=delta<=bound+2e-12
 assert row['lifted']['variance']>=row['capped_utility']['variance']-2e-12
 selected.append({'case':target,'signed_utility_difference':delta,'sharper_cap_bound_plus_root_residual':bound})
equal=risk.Driver(dt=.5,rho=.4,curvature=.4,beta=.3)
lo=risk.from_moments(0.,0.,equal)['value'];assert lo==0.
print(json.dumps({'read_only':True,'source_pins_match':True,'symbolic_generator_identities':len(identities),'all_identities_zero':all(identities),'accepted_finite_driver_nonfinite_result':{'dt':bad.dt,'rho':bad.rho,'curvature':bad.curvature,'beta':bad.beta,'value':out['value'],'implicit_residual':str(out['implicit_residual']),'inverse_lipschitz':out['inverse_lipschitz']},'saved_case_sharper_cap_checks':selected,'rho_equals_curvature_example':{'global_bound':equal.inverse_lipschitz,'fixed_reward_zero_bounded_payoff_bound':1/equal.h_prime(lo)}}))
