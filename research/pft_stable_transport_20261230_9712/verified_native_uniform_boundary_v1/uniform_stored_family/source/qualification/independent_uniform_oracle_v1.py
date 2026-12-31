"""Independent bounded synthetic qualification; never reads model artifacts."""
import ctypes
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
from fractions import Fraction as F
import numpy as np

ROOT = Path(__file__).resolve().parent
CORE_PATH = ROOT.parent / 'uniform_storage_root_v1' / 'uniform_bounds.py'
CORE_SHA = '9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd'
SPEC = importlib.util.spec_from_file_location('qualified_uniform_core', CORE_PATH)
core = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(core)
DELTA, ETA, EPS, ZETA = F(1, 2**53), F(1, 2**1075), F(1, 2**24), F(1, 2**150)
COUNTS = dict(core_calls_attempted=0, core_calls_completed=0, expected_core_failures=0,
              trace_precondition_rejections=0,
              independent_pipeline_attempted=0, finite_pipeline_evaluations=0,
              excluded_nonfinite_pipeline_points=0, uniform_point_checks=0,
              below_cutoff_checks=0, positive_head_lower_checks=0,
              synthetic_candidate_points=0, binary_sqrt_oracle_calls=0)
TRACES, SECTIONS = [], []


def ratio(x):
    return F(*float(x).as_integer_ratio())


def sqnorm(values):
    return sum((ratio(x)**2 for x in np.asarray(values).flat), F(0))


def binary_sqrt(q):
    """Integer binary search, independent of core's isqrt implementation."""
    COUNTS['binary_sqrt_oracle_calls'] += 1
    assert type(q) is F and q >= 0
    if q == 0:
        return F(0), F(0)
    scaled, denominator = q.numerator << 256, q.denominator
    lo, hi = 0, 1 << ((scaled.bit_length() + 1) // 2)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if mid * mid * denominator <= scaled:
            lo = mid
        else:
            hi = mid
    lower = F(lo, 2**128)
    upper = lower if lower * lower == q else F(lo + 1, 2**128)
    assert lower * lower <= q <= upper * upper
    return lower, upper


def simple_arguments():
    norms = {key: F(0) for key in ('a0', 'a1', 'v', 'w', 'parent_body', 'parent_head')}
    norms['w'] = F(1)
    return dict(d=1, m=1, squared_norms=norms, C=[], D=[], ideal_lower=F(0),
                candidate_energy=F(0), candidate_u=F(1))


def call_bound(args, expected=None, fragment=None):
    trace = {}
    COUNTS['core_calls_attempted'] += 1
    try:
        answer = core.bound_family(**args, trace=trace)
    except Exception as exc:
        TRACES.append(trace)
        if expected is None:
            raise
        assert isinstance(exc, expected), (type(exc).__name__, str(exc))
        if fragment is not None:
            assert fragment in str(exc), str(exc)
        assert trace['status'] == 'failed' and trace['completed'] is False
        assert 'work' in trace and trace['error_type'] == type(exc).__name__
        COUNTS['expected_core_failures'] += 1
        return trace
    TRACES.append(trace)
    assert expected is None, 'expected rejection was accepted'
    assert trace['status'] == 'completed' and trace['completed'] is True
    assert answer['work'] == trace['work']
    assert answer['all_F32_parameter_optimality_claimed'] is False
    assert answer['finite_pipeline_required'] is True
    COUNTS['core_calls_completed'] += 1
    return answer


def independent_formulas(args):
    d, m = args['d'], args['m']
    roots = {k: binary_sqrt(v) for k, v in args['squared_norms'].items()}
    A0, A1, V, W = (roots[k][1] for k in ('a0', 'a1', 'v', 'w'))
    Bb, Bh, Wlo = roots['parent_body'][1], roots['parent_head'][1], roots['w'][0]
    sd, sm, sdm = (binary_sqrt(F(x))[1] for x in (d, m, d*m))
    R = binary_sqrt(args['candidate_energy'])[1]
    Ah = (1-EPS)*(1-DELTA)**2
    G0 = (1-DELTA)+(2-DELTA)*ETA
    P = (1-EPS)*(1-DELTA)**4*Wlo
    Q = Ah*G0*W + ((1-EPS)*DELTA+EPS)*Bh + ((1-EPS)*(2-DELTA)*ETA+ZETA)*sm
    u0 = min(F(1), P/(R+Q))
    S = 1/u0
    maxima = []
    for j in range(m):
        lines = [F(0)]
        for point in (u0, F(1)):
            lines.extend(6-c[j]-point*q[j] for c, q in zip(args['C'], args['D']))
        maxima.append(max(lines))
    ksq = sum((x*x for x in maxima), F(0))
    K, A = binary_sqrt(ksq)[1], A0+A1
    Ea = DELTA*A0+(2*DELTA+DELTA**2)*A1+(2+DELTA)*ETA*sd
    Ek = DELTA*K+ETA*sm
    M = A*W+V*K
    EP = Ea*W+V*Ek+DELTA*((A+Ea)*W+V*(K+Ek))+2*ETA*sdm
    ET = (1+DELTA)*EP+DELTA*M+ETA*sdm
    ER = (1+DELTA)*ET+DELTA*(Bb+M)+ETA*sdm
    EB = (1+EPS)*ER+EPS*(Bb+M)+ZETA*sdm
    Eg = (2*DELTA+DELTA**2)*S+(2+DELTA)*ETA
    Et = Eg*W+DELTA*(S-1+Eg)*W+ETA*sm
    Er = (1+DELTA)*Et+DELTA*(Bh+(S-1)*W)+ETA*sm
    EH = (1+EPS)*Er+EPS*(Bh+(S-1)*W)+ZETA*sm
    E2 = EB**2+EH**2
    E = binary_sqrt(E2)[1]
    low = max(F(0), binary_sqrt(args['ideal_lower'])[0]-E)**2
    constants = dict(A=A, K_upper=K, M=M, E_a=Ea, E_k=Ek, E_P=EP, E_T=ET,
                     E_R=ER, E_body=EB, E_g=Eg, E_t=Et, E_r=Er, E_head=EH,
                     joint_error_squared_upper=E2, joint_error_upper=E)
    return dict(roots=roots, P=P, Q=Q, R=R, u0=u0, S=S, maxima=tuple(maxima),
                ksq=ksq, constants=constants, low=low)


def compare_formulas(args, result):
    ref = independent_formulas(args)
    assert result['norm_intervals'] == ref['roots']
    assert result['uniform_constants'] == ref['constants']
    for key, oracle_key in [('P_lower','P'), ('Q_upper','Q'), ('candidate_norm_upper','R'),
                            ('u_lower','u0'), ('reciprocal_upper','S')]:
        assert result['cutoff'][key] == ref[oracle_key], key
    assert result['endpoint_maxima_private'] == ref['maxima']
    assert result['endpoint_kappa_squared_norm'] == ref['ksq']
    assert result['unclipped_stored_energy_lower'] == ref['low']
    assert result['stored_family_energy_lower'] == ref['low']
    assert result['candidate_suboptimality_upper'] == args['candidate_energy']-ref['low']
    return ref


def pipeline(family, u):
    """Separate native operations; independent exact stored/ideal differences."""
    COUNTS['independent_pipeline_attempted'] += 1
    uf = ratio(u)
    a0, a1, v, w, body, head, C, D = family
    kappas = [max([F(0)]+[6-c[j]-uf*q[j] for c, q in zip(C,D)]) for j in range(len(w))]
    with np.errstate(over='ignore', under='ignore', invalid='ignore', divide='ignore'):
        ua1 = np.multiply(np.float64(u), a1)
        ahat = np.add(a0, ua1)
        khat = np.array([float(x) for x in kappas], dtype=np.float64)
        p0 = np.multiply(ahat[:,None], w[None,:])
        p1 = np.multiply(v[:,None], khat[None,:])
        total = np.add(p0, p1)
        body64 = np.add(body.astype(np.float64), total.T)
        newbody = body64.astype(np.float32)
        shat = np.divide(np.float64(1), np.float64(u))
        ghat = np.subtract(shat, np.float64(1))
        t = np.multiply(ghat, w)
        head64 = np.add(head.astype(np.float64), t)
        newhead = head64.astype(np.float32)
    stages = (ua1,ahat,khat,p0,p1,total,body64,newbody,shat,ghat,t,head64,newhead)
    if not all(np.all(np.isfinite(x)) for x in stages):
        COUNTS['excluded_nonfinite_pipeline_points'] += 1
        return None
    COUNTS['finite_pipeline_evaluations'] += 1
    benergy = henergy = bgap = hgap = F(0)
    for j in range(len(w)):
        for i in range(len(a0)):
            stored = ratio(newbody[j,i])-ratio(body[j,i])
            ideal = (ratio(a0[i])+uf*ratio(a1[i]))*ratio(w[j])+ratio(v[i])*kappas[j]
            benergy += stored*stored
            bgap += (stored-ideal)**2
        stored = ratio(newhead[j])-ratio(head[j])
        ideal = (1/uf-1)*ratio(w[j])
        henergy += stored*stored
        hgap += (stored-ideal)**2
    return dict(energy=benergy+henergy, body_energy=benergy, head_energy=henergy,
                body_gap_squared=bgap, head_gap_squared=hgap, u=uf)


def family_args(family, uc, ideal_lower=F(0)):
    a0,a1,v,w,body,head,C,D = family
    point = pipeline(family, uc)
    assert point is not None
    COUNTS['synthetic_candidate_points'] += 1
    norms = {k:sqnorm(x) for k,x in zip(('a0','a1','v','w','parent_body','parent_head'),
                                      (a0,a1,v,w,body,head))}
    return dict(d=len(a0),m=len(w),squared_norms=norms,C=C,D=D,ideal_lower=ideal_lower,
                candidate_energy=point['energy'],candidate_u=ratio(uc)), point


def check_point(result, point):
    assert point is not None
    u, cutoff = point['u'], result['cutoff']['u_lower']
    lower = result['cutoff']['P_lower']/u-result['cutoff']['Q_upper']
    if lower > 0:
        assert point['head_energy'] >= lower**2
        COUNTS['positive_head_lower_checks'] += 1
    if u < cutoff:
        assert point['energy'] > result['candidate_energy']
        COUNTS['below_cutoff_checks'] += 1
    else:
        c = result['uniform_constants']
        assert point['body_gap_squared'] <= c['E_body']**2
        assert point['head_gap_squared'] <= c['E_head']**2
        assert point['body_gap_squared']+point['head_gap_squared'] <= c['joint_error_squared_upper']
        assert point['energy'] >= result['stored_family_energy_lower']
        COUNTS['uniform_point_checks'] += 1


def constants_and_sqrt():
    assert ctypes.CDLL(None).fegetround() == 0, 'FE_TONEAREST is required'
    assert sys.byteorder == 'little'
    assert (core.DELTA,core.ETA,core.EPSILON,core.ZETA) == (DELTA,ETA,EPS,ZETA)
    values = [F(0),F(1),F(2),F(3,7),F(81,256),F(1,2**3000),F(2**500),F(104729,8191)]
    trace = {}
    arithmetic = core.Arithmetic(trace)
    for q in values:
        got = arithmetic.sqrt_interval(q)
        assert got == binary_sqrt(q)
        assert got[0]**2 <= q <= got[1]**2 and got[1]-got[0] <= F(1,2**128)
    assert trace['work']['sqrt_completed'] == len(values)
    return dict(square_root_cases=len(values),trace=trace)


def hand_cases():
    zero = simple_arguments()
    rz = call_bound(zero)
    compare_formulas(zero,rz)
    assert rz['stored_family_energy_lower'] == rz['stored_family_energy_upper'] == 0
    assert 0 < rz['cutoff']['u_lower'] < 1
    one = simple_arguments()
    one['squared_norms']['a0'] = one['candidate_energy'] = one['ideal_lower'] = F(1)
    ro = call_bound(one)
    compare_formulas(one,ro)
    assert F(0) < ro['candidate_suboptimality_upper'] < F(1,2**20)
    return dict(cases=2, zero_cutoff=rz['cutoff']['u_lower'], unit_body_result=ro)


def seeded_families():
    rng = np.random.default_rng(20261231)
    detail = []
    for index in range(8):
        d, m = 1+index%4, 1+index%(1+index%4)
        n = index%4
        a0,a1,v = [rng.integers(-9,10,size=d).astype(np.float64)/8 for _ in range(3)]
        w = rng.integers(-7,8,size=m).astype(np.float64)/8
        if not np.any(w): w[0] = .5
        body = (rng.integers(-5,6,size=(m,d))/4).astype(np.float32)
        head = (rng.integers(-5,6,size=m)/4).astype(np.float32)
        C = [[F(int(x),4) for x in row] for row in rng.integers(16,33,size=(n,m))]
        D = [[F(int(x),8) for x in row] for row in rng.integers(-8,9,size=(n,m))]
        family = (a0,a1,v,w,body,head,C,D)
        args,candidate = family_args(family,(.5,.75,1.)[index%3])
        result = call_bound(args)
        compare_formulas(args,result)
        check_point(result,candidate)
        cutoff = result['cutoff']['u_lower']
        ceiling = float(cutoff)
        if ratio(ceiling) < cutoff: ceiling = float(np.nextafter(ceiling, math.inf))
        points = sorted(set([1/32,1/16,1/8,.25,.5,.75,1.,ceiling,float(cutoff/2)]))
        for u in points:
            assert 0 < u <= 1
            check_point(result,pipeline(family,u))
        detail.append(dict(index=index,d=d,m=m,n=n,point_count=len(points)+1,
                           cutoff=cutoff,exact_candidate_energy=candidate['energy']))
    return dict(families=len(detail),details=detail)


def subnormals_and_nonfinite():
    z64,z32 = np.zeros(1,dtype=np.float64),np.zeros(1,dtype=np.float32)
    family = (np.array([2.**-150]),z64.copy(),z64.copy(),np.ones(1),z32.reshape(1,1),z32,[],[])
    args,point = family_args(family,1.)
    result = call_bound(args)
    compare_formulas(args,result)
    check_point(result,point)
    assert point['energy'] == 0 and point['body_gap_squared'] == ZETA**2
    assert result['uniform_constants']['E_body'] >= ZETA
    tiny = np.array([np.nextafter(np.float64(0),np.float64(1))])
    family2 = (z64.copy(),tiny,z64.copy(),np.ones(1),z32.reshape(1,1),z32,[],[])
    args2,point2 = family_args(family2,.5)
    result2 = call_bound(args2)
    compare_formulas(args2,result2)
    check_point(result2,point2)
    assert point2['body_gap_squared'] == ETA**2
    assert pipeline(family2,float(tiny[0])) is None
    return dict(F32_half_min_subnormal_gap_squared=point['body_gap_squared'],
                F64_half_min_subnormal_gap_squared=point2['body_gap_squared'],
                overflow_point_excluded=True)


def invalid_inputs():
    cases = []
    def trial(label,edit):
        args = simple_arguments()
        edit(args)
        trace = call_bound(args,ValueError)
        cases.append(dict(label=label,trace=trace))
    trial('float_energy',lambda a:a.update(candidate_energy=0.0))
    trial('negative_norm',lambda a:a['squared_norms'].update(v=F(-1)))
    trial('zero_w',lambda a:a['squared_norms'].update(w=F(0)))
    trial('missing_norm',lambda a:a['squared_norms'].pop('v'))
    trial('boolean_dimension',lambda a:a.update(d=True))
    trial('selected_exceeds_features',lambda a:a.update(m=2))
    trial('dimension_over_cap',lambda a:a.update(d=769))
    trial('constraint_over_cap',lambda a:a.update(C=[[F(0)]]*44,D=[[F(0)]]*44))
    trial('constraint_shape',lambda a:a.update(C=[[]],D=[[F(0)]]))
    trial('zero_u',lambda a:a.update(candidate_u=F(0)))
    trial('u_over_one',lambda a:a.update(candidate_u=F(2)))
    trial('negative_ideal_lower',lambda a:a.update(ideal_lower=F(-1)))
    trace = {'reserved':'unchanged'}
    COUNTS['core_calls_attempted'] += 1
    try: core.bound_family(**simple_arguments(),trace=trace)
    except ValueError:
        COUNTS['expected_core_failures'] += 1
        COUNTS['trace_precondition_rejections'] += 1
    else: raise AssertionError('reused trace was accepted')
    assert trace == {'reserved':'unchanged'}
    return dict(input_rejections=len(cases),trace_reuse_rejection=True,cases=cases)


def direction_and_precision_gates():
    args = simple_arguments()
    args.update(candidate_u=F(1,2))
    cutoff_trace = call_bound(args,ValueError,'derived cutoff')
    assert cutoff_trace['work']['columns_completed'] == 0
    args = simple_arguments()
    args['squared_norms']['a0'] = args['candidate_energy'] = F(1)
    args['ideal_lower'] = F(100)
    lower_trace = call_bound(args,ValueError,'conflicts with admitted candidate')
    assert lower_trace['work']['columns_completed'] == 1
    args = simple_arguments()
    args['squared_norms']['w'] = F(1,2**300)
    precision_trace = call_bound(args,core.LimitError,'positive cutoff numerator')
    assert precision_trace['work']['columns_completed'] == 0
    return dict(cutoff=cutoff_trace,unclipped_lower=lower_trace,precision=precision_trace)


def late_bit_cap():
    args = simple_arguments()
    cutoff = independent_formulas(args)['u0']
    numerator = cutoff.numerator
    denominator = numerator*((1<<16382)//numerator)+1
    assert denominator.bit_length() <= 16384 and math.gcd(denominator,numerator) == 1
    product = cutoff*F(1,denominator)
    assert product.denominator.bit_length() > 16384
    args.update(C=[[F(6)]],D=[[F(1,denominator)]])
    trace = call_bound(args,core.LimitError,'canonical Fraction bit cap')
    work = trace['work']
    assert work['constraint_lines_validated'] == 1
    assert work['endpoint_line_evaluations_attempted'] == 1
    assert work['endpoint_line_evaluations_completed'] == work['columns_completed'] == 0
    assert work['arithmetic_attempted'] == work['arithmetic_completed']+1
    assert work['maximum_fraction_bits_observed'] > 16384
    assert work['maximum_fraction_bits_accepted'] <= 16384
    return dict(valid_input_denominator_bits=denominator.bit_length(),
                failed_product_denominator_bits=product.denominator.bit_length(),trace=trace)


def encode(value):
    if type(value) is F: return {'numerator_hex':hex(value.numerator),'denominator_hex':hex(value.denominator)}
    if isinstance(value,dict): return {str(k):encode(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [encode(v) for v in value]
    return value


def main():
    started, cpu = time.perf_counter(), time.process_time()
    before = hashlib.sha256(CORE_PATH.read_bytes()).hexdigest()
    assert before == CORE_SHA
    for name,fn in [('constants_and_binary_sqrt',constants_and_sqrt),('hand_cases',hand_cases),
                    ('seeded_fixed_pipeline',seeded_families),('subnormals_and_nonfinite',subnormals_and_nonfinite),
                    ('invalid_inputs',invalid_inputs),('direction_and_precision_gates',direction_and_precision_gates),
                    ('late_canonical_bit_cap',late_bit_cap)]:
        try: SECTIONS.append(dict(name=name,status='passed',details=fn()))
        except Exception as exc: SECTIONS.append(dict(name=name,status='failed',error_type=type(exc).__name__,error=str(exc)))
    after = hashlib.sha256(CORE_PATH.read_bytes()).hexdigest()
    passed = before == after == CORE_SHA and all(x['status']=='passed' for x in SECTIONS)
    report = dict(schema='hepta.uniform-bound.independent-synthetic-qualification.v1',status='passed' if passed else 'failed',
                  core_sha256_before=before,core_sha256_after=after,sections=SECTIONS,counts=COUNTS,core_traces=TRACES,
                  python=sys.version,numpy=np.__version__,rounding='FE_TONEAREST',byteorder=sys.byteorder,
                  measured_test_wall_seconds=time.perf_counter()-started,measured_test_cpu_seconds=time.process_time()-cpu,
                  actual_npz_reads=0,actual_candidate_constructions=0,model_forwards=0,optimizer_calls=0,
                  native_model_evaluations=0,packet_decodes=0,author_test_oracles_called=0,
                  scope='Synthetic implementation qualification; point sampling does not prove uniformity.')
    print(json.dumps(encode(report),sort_keys=True,indent=2,allow_nan=False))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
