"""Twelve predeclared finite policy examples; stdlib only, no old oracle."""
import argparse
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

NAMES = ('positive_tilt_identity', 'negative_and_tied_advantage', 'terminal_moment_improvement',
         'zero_support_and_midpoint_grid', 'net_fee_direction', 'shared_feature_counterexample',
         'single_input_fixed_critic', 'cross_input_critic_counterexample', 'old_optimal_critic_bound',
         'positive_error_projection_margin', 'negative_error_projection_margins', 'guard_nullspace')
PRECISION, TOL, EXPECTED_CHECKS = 80, D('1e-60'), 35

def dec(x):
    return D(x.numerator)/D(x.denominator) if isinstance(x, F) else D(x)

def dot(p, q):
    return sum((dec(a)*dec(b) for a, b in zip(p, q)), D(0))

def kl(q, p):
    if any(a > 0 and b == 0 for a, b in zip(q, p)):
        return None
    return sum((dec(a)*(dec(a)/dec(b)).ln() for a, b in zip(q, p) if a > 0), D(0))

def tilt(p, q, tau=D(1)):
    weights = [dec(a)*(dec(b)/tau).exp() for a, b in zip(p, q)]
    total = sum(weights)
    return [x/total for x in weights], total

def l1(a, b):
    return sum((abs(dec(x)-dec(y)) for x, y in zip(a, b)), D(0))

def psi(r, v, beta):
    return (1-(-beta*(dec(r)-v)).exp())/beta

def moment(p, z):
    return 1-p+p*z

def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

def encode(x):
    if isinstance(x, F): return dict(numerator=x.numerator, denominator=x.denominator)
    if isinstance(x, D): return dict(decimal=str(x))
    raise TypeError(type(x).__name__)

class Audit:
    def __init__(self):
        self.rows, self.current = [], None
    def begin(self, name, inputs):
        if name != NAMES[len(self.rows)]: raise AssertionError('predeclared case order')
        self.current = dict(index=len(self.rows)+1, name=name, inputs=inputs, checks=[])
    def check(self, name, condition, **evidence):
        self.current['checks'].append(dict(name=name, passed=bool(condition), **evidence))
        if not condition: raise AssertionError(self.current['name']+': '+name)
    def close(self, **results):
        self.current['results'] = results
        self.rows.append(self.current); self.current = None

def examples(a):
    half, one = F(1,2), D(1)
    log2, log3, log4 = D(2).ln(), D(3).ln(), D(4).ln()
    a.begin(NAMES[0], dict(p=[F(3,4),F(1,4)], q=['0','ln4'], tau=1, nu=[F(2,5),F(3,5)]))
    p, q, nu = [F(3,4),F(1,4)], [D(0),log4], [F(2,5),F(3,5)]
    mu, z = tilt(p,q)
    a.check('analytic_tilt', l1(mu,[F(3,7),F(4,7)]) < TOL, actual=mu)
    left, right = dot(nu,q)-kl(nu,p), z.ln()-kl(nu,mu)
    a.check('KL_identity', abs(left-right) < TOL, left=left, right=right)
    a.check('optimum_identity', abs(dot(mu,q)-kl(mu,p)-z.ln()) < TOL)
    gain = dot([mu[i]-dec(p[i]) for i in range(2)],q)
    a.check('positive_gain_KL_bound', gain > 0 and gain+TOL >= kl(mu,p))
    a.close(mu=mu, gain=gain, kl_bound=kl(mu,p))

    a.begin(NAMES[1], dict(p=[F(1,4),F(3,4)], q=['0','-ln4'], tied_q=['ln3','ln3']))
    p, q = [F(1,4),F(3,4)], [D(0),-log4]
    mu, _ = tilt(p,q); tied, _ = tilt(p,[log3,log3])
    a.check('negative_tilt_reference', l1(mu,[F(4,7),F(3,7)]) < TOL)
    a.check('I_decreases_gain_positive', mu[1] < dec(p[1]) and dot([mu[i]-dec(p[i]) for i in range(2)],q) > 0)
    a.check('zero_advantage_unchanged', l1(tied,p) < TOL)
    a.close(mu=mu, tied=tied)

    a.begin(NAMES[2], dict(weights=[F(1,4),F(3,4)], old_I=half, R_STOP=0, R_I=[1,-1], beta='ln2', tau='1/(2ln2ln3)', critic=0))
    tau = 1/(2*log2*log3)
    plus, _ = tilt([half,half],[D(0),psi(1,D(0),log2)],tau)
    minus, _ = tilt([half,half],[D(0),psi(-1,D(0),log2)],tau)
    a.check('analytic_state_tilts', abs(plus[1]-D('.75')) < TOL and abs(minus[1]-D('.1')) < TOL)
    old = F(1,4)*moment(half,F(1,2))+F(3,4)*moment(half,F(2))
    new = F(1,4)*moment(F(3,4),F(1,2))+F(3,4)*moment(F(1,10),F(2))
    delta = F(1,4)*(F(3,4)-half)*(F(1,2)-1)+F(3,4)*(F(1,10)-half)*(F(2)-1)
    a.check('exact_moments', old == F(21,16) and new == F(157,160))
    a.check('difference_identity', new-old == delta == -F(53,160))
    a.check('CE_improves', new < old and -(dec(new)/dec(old)).ln()/log2 > 0)
    a.close(old=old, new=new, difference=delta, CE_gain=-(dec(new)/dec(old)).ln()/log2)

    a.begin(NAMES[3], dict(zero_p=[1,0], proposed=[half,half], grid_Q=2**52, positive_rare=F(1,2**54)))
    mu, _ = tilt([F(1),F(0)],[D(0),log4])
    a.check('zero_support_not_restored', mu == [D(1),D(0)])
    a.check('infinite_KL_for_new_support', kl([half,half],[F(1),F(0)]) is None)
    grid, rare = 2**52, F(1,2**54)
    boundary = grid*(1-rare)-half; stop_count = -((-boundary.numerator)//boundary.denominator)
    grid_rare = F(grid-stop_count,grid)
    a.check('positive_p_zero_q', rare > 0 and grid_rare == 0)
    a.check('exact_TV', (abs((1-rare)-1)+abs(rare))/2 == rare)
    a.close(ideal_rare=rare, midpoint_rare=grid_rare, zero_support_mu=mu, scope='rational CDF, no float sampler')

    a.begin(NAMES[4], dict(quality_gain=F(1,50), extra_units=4928, fee=F(1,200000), beta=1, critic=0))
    quality, fee = F(1,50), F(4928,200000); net = quality-fee
    good, _ = tilt([half,half],[D(0),psi(net,D(0),one)])
    wrong, _ = tilt([half,half],[D(0),psi(quality,D(0),one)])
    a.check('exact_net_fee', net == -F(29,6250))
    a.check('opposite_directions', good[1] < D('.5') < wrong[1])
    a.close(net_gain=net, net_tilt_I=good[1], quality_only_I=wrong[1], expected_negative=True)

    a.begin(NAMES[5], dict(weights=[F(1,4),F(3,4)], old_I=half, shared_new_I=F(3,4), factors=[F(1,2),F(2)]))
    old = F(1,4)*moment(half,F(1,2))+F(3,4)*moment(half,F(2))
    new = F(1,4)*moment(F(3,4),F(1,2))+F(3,4)*moment(F(3,4),F(2))
    a.check('shared_moments', old == F(21,16) and new == F(47,32) and new-old == F(5,32))
    a.check('first_improves_global_worsens', moment(F(3,4),F(1,2)) < moment(half,F(1,2)) and new > old)
    a.close(old=old, new=new, CE_change=-dec(F(47,42)).ln()/log2, expected_negative=True)

    a.begin(NAMES[6], dict(beta=1, old_M=2, new_M=F(3,2), critics=['0','ln7']))
    old, new, changes = D(2), D('1.5'), []
    for tag, v in [('zero',D(0)),('ln7',D(7).ln())]:
        change = (v+1-v.exp()*new)-(v+1-v.exp()*old)
        a.check('fixed_critic_'+tag, change > 0 and abs(change-v.exp()*(old-new)) < TOL)
        changes.append(change)
    vstar = -old.ln()
    a.check('optimum_derivative_curvature_value', abs(1-vstar.exp()*old) < TOL and -vstar.exp()*old < 0 and abs(vstar+1-vstar.exp()*old+old.ln()) < TOL)
    a.close(J_changes=changes, CE_change=-(new/old).ln(), old_optimal_v=vstar)

    a.begin(NAMES[7], dict(beta='ln2', old_returns=[0,0], critics=[0,3], new_returns=[-2,1]))
    factors, critic_factors = [F(4),half], [F(1),F(8)]
    scaled_changes = [-v*(z-1) for v,z in zip(critic_factors,factors)]
    numeric = sum((psi(r,D(v),log2)-psi(0,D(v),log2))*log2 for r,v in [(-2,0),(1,3)])/2
    a.check('exact_opposite_average_signs', scaled_changes == [F(-3),F(4)] and sum(scaled_changes)/2 == half and F(-2+1,2) == -half)
    a.check('Decimal_matches_integer_powers', abs(numeric-dec(half)) < TOL)
    a.close(beta_J_changes=scaled_changes, mean_beta_J_gain=half, mean_CE_change=-half, expected_negative=True)

    a.begin(NAMES[8], dict(beta=1, old_M=[1,2], new_M=[half,F(5,2)], old_critics=['0','-ln2']))
    old, new = [F(1),F(2)], [half,F(5,2)]
    exact_gain = sum(1-n/o for n,o in zip(new,old))/2
    numeric = sum(-dec(o).ln()+1-dec(n)/dec(o)+dec(o).ln() for n,o in zip(new,old))/2
    ce_gain = -sum((dec(n)/dec(o)).ln() for n,o in zip(new,old))/2
    a.check('exact_J_gain', exact_gain == F(1,8) and abs(numeric-dec(exact_gain)) < TOL)
    a.check('CE_lower_bound', ce_gain+TOL >= dec(exact_gain) > 0 and abs(ce_gain-dec(F(8,5)).ln()/2) < TOL)
    a.close(J_gain=exact_gain, CE_gain=ce_gain)

    a.begin(NAMES[9], dict(p=[half,half], Qhat=['0','ln4'], Q=['1/20','ln4-1/20'], epsilon=F(1,20), projected=[F(21,100),F(79,100)]))
    p, mu, nu = [half,half], [F(1,5),F(4,5)], [F(21,100),F(79,100)]
    q, qhat, epsilon = [D('.05'),log4-D('.05')], [D(0),log4], D('.05')
    cert = kl(mu,p)-epsilon*l1(mu,p)-(max(q)-min(q))*l1(nu,mu)/2
    gain = dot([nu[i]-p[i] for i in range(2)],q)
    a.check('uniform_error_and_tilt', max(abs(x-y) for x,y in zip(q,qhat)) <= epsilon and l1(tilt(p,qhat)[0],mu) < TOL)
    a.check('positive_complete_certificate', cert > 0 and gain+TOL >= cert)
    a.close(certificate=cert, true_gain=gain, accepted=True)

    a.begin(NAMES[10], dict(p=[half,half], Qhat=['0','ln4'], wrong_Q=['ln4','0'], epsilon='ln4', wrong_projection=[F(9,10),F(1,10)]))
    error_gain = dot([mu[i]-p[i] for i in range(2)],[log4,D(0)])
    error_bound = kl(mu,p)-log4*l1(mu,p)
    wrong = [F(9,10),F(1,10)]
    projection_gain = dot([wrong[i]-p[i] for i in range(2)],[D(0),log4])
    projection_bound = kl(mu,p)-log4*l1(wrong,mu)/2
    a.check('error_rejects_harm', error_gain < 0 and error_bound < 0 and error_gain+TOL >= error_bound)
    a.check('projection_rejects_harm', projection_gain < 0 and projection_bound < 0 and projection_gain+TOL >= projection_bound)
    a.close(error_gain=error_gain, error_bound=error_bound, projection_gain=projection_gain, projection_bound=projection_bound, expected_negative=True)

    a.begin(NAMES[11], dict(guard=[1,1], X=[1,0], W=1, target=2, ridge=1, full_rank_guard=[[1,0],[0,1]]))
    t = F(2,3); delta = [t,-t]
    a.check('exact_guard_stationarity', sum(delta) == 0 and 3*t-2 == 0)
    value = (t-2)**2+2*t*t
    a.check('objective_and_PD', value == F(8,3) and F(3) > 0)
    n = 1/D(2).sqrt(); z = 2*n/(n*n+1)
    a.check('orthonormal_reduced_formula', abs(2*n*n-1) < TOL and l1([n*z,-n*z],delta) < TOL)
    a.check('unconstrained_violates_guard', sum([F(1),F(0)]) != 0 and F(2) < value)
    full_guard = [[F(1),F(0)],[F(0),F(1)]]
    determinant = full_guard[0][0]*full_guard[1][1]-full_guard[0][1]*full_guard[1][0]
    a.check('full_rank_and_unseen', determinant != 0 and any(sum(x*y for x,y in zip(row,delta)) != 0 for row in full_guard) and delta[0] == F(2,3) != 0)
    a.close(delta=delta, objective=value, full_rank_only_delta=[F(0),F(0)], unprotected_shift=delta[0])

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--freeze-sha256',required=True); args = parser.parse_args()
    root, started, audit = Path(__file__).resolve().parent, time.monotonic_ns(), Audit()
    args.output.mkdir(parents=True,exist_ok=False)
    before, after, errors = {}, {}, []
    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize): raise ValueError('-I -S -B, never -O')
        freeze_path = root/'SOURCE_FREEZE.json'
        if identity(freeze_path)['sha256'] != args.freeze_sha256: raise ValueError('freeze identity')
        freeze = json.loads(freeze_path.read_text())
        if set(freeze['files']) != {'finite_policy_examples.py','PROTOCOL_ZH.md','THEORY_SNAPSHOT.md'}: raise ValueError('declared sources')
        before = {n:identity(root/n) for n in freeze['files']}
        if before != freeze['files'] or identity(Path(sys.executable).resolve()) != freeze['python']['identity'] or sys.version != freeze['python']['version']: raise ValueError('source/runtime pin')
        with localcontext() as ctx:
            ctx.prec = PRECISION; ctx.rounding = ROUND_HALF_EVEN
            examples(audit)
        if len(audit.rows) != 12 or audit.current is not None or sum(len(r['checks']) for r in audit.rows) != EXPECTED_CHECKS: raise ValueError('complete twelve cases and 35 named checks')
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),unfinished_case=audit.current))
    try:
        after = {n:identity(root/n) for n in ('finite_policy_examples.py','PROTOCOL_ZH.md','THEORY_SNAPSHOT.md')}
        if before != after: raise ValueError('source changed or admission failed')
    except BaseException as exc:
        errors.append(dict(phase='identity_after',type=type(exc).__name__,message=str(exc)))
    def save(name,value):
        with (args.output/name).open('x') as f:
            f.write(json.dumps(value,default=encode,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n'); f.flush(); os.fsync(f.fileno())
    with (args.output/'cases.jsonl').open('x') as f:
        for row in audit.rows: f.write(json.dumps(row,default=encode,sort_keys=True,separators=(',',':'))+'\n')
        f.flush(); os.fsync(f.fileno())
    result = dict(passed=not errors,cases=len(audit.rows),named_checks=sum(len(r['checks']) for r in audit.rows),names=list(NAMES),precision=PRECISION,absolute_tolerance=str(TOL),source_before=before,source_after=after,elapsed_ns=time.monotonic_ns()-started,model_calls=0,training_updates=0,errors=errors)
    save('RESULT.json',result)
    if errors: save('FAILED.json',errors[0])
    save('MANIFEST.json',{p.name:identity(p) for p in sorted(args.output.iterdir()) if p.is_file()})
    print(json.dumps({k:result[k] for k in ('passed','cases','named_checks','model_calls')}),flush=True)
    return 0 if not errors else 1

if __name__ == '__main__':
    raise SystemExit(main())
