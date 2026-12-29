"""Independent replay audit. Read only frozen public files. No NumPy or upstream code required."""
import ast
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import zipfile

from math import exp, expm1, fsum, hypot, sqrt, tanh

BASE = Path('experiments/multimodal_output_portfolio')
C = BASE / 'conditional_ndu_control_20261229'
A = BASE / 'residual_controller_20261229'
P = BASE / 'residual_hcsn_replay_20261229'
REVIEW = Path('research/cell_system_review_20261229')
CROSS = '666244ea394aa9d6e6270761d3dc60fffde531d4ed622520ee19773ead9cb4f4'
FREEZE = '09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7'
COMPRESSED = 'dc87fa35ee7eb4e5531ff577ac5ced2db8adcf9783512f7e854a9c23d5f492c6'
ARCHIVE = 'b48f8e4adba37dbffc5f85b13b398bb80f0a3e8ac11a911a6376054bf2407a5c'
EXACT = '905c330ee880a673884d8e064ba19c5e747018997f57f3771addad40b6a08276'
PHYSICAL = '2f8ef3eece143df3d994a72c7baa1493f8998a325b2199113dbf29623f774e2b'
METHODS = ('cold', 'warm', 'slsqp', 'late_only')
SEEDS = range(291201, 291205)
J = range(4)


def require(test, why):
    if not test:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(p, expected=None):
    b = p.read_bytes()
    if expected:
        require(digest(b) == expected, 'sha256 ' + p.name)
    return b


def doc(p, expected=None):
    return json.loads(read(p, expected))


def npy(b):
    require(b.startswith(b'\x93NUMPY\x01\x00'), 'NPY version')
    end = 10 + int.from_bytes(b[8:10], 'little')
    h = ast.literal_eval(b[10:end].decode('ascii'))
    shape = h['shape']
    require(h['fortran_order'] is False and h['descr'] in ('<f8', '<i8') and
            1 <= len(shape) <= 6 and all(type(k) == int and k > 0 for k in shape), 'array header')
    count = math.prod(shape)
    require(len(b) == end + 8*count, 'array size')
    a = struct.unpack_from('<%d%s' % (count, {'<f8':'d','<i8':'q'}[h['descr']]), b, end)
    require(all(map(math.isfinite, a)), 'nonfinite')
    for k in reversed(shape[1:]):
        a = tuple(a[t:t+k] for t in range(0, len(a), k))
    return a


def arrays(p):
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        require(len(set(names)) == len(names) and all(k.endswith('.npy') for k in names), 'array names')
        return {k[:-4]: npy(z.read(k)) for k in names}


def inputs(new, old, physical):
    base = new / REVIEW
    run = base / 'conditional_replay_v1'
    original = new / C / 'results_comparison_rog_v1'
    result = run / 'run1/comparison'
    actor = old / A / 'results_rog_v1'
    flow = physical / P / 'results_rog_v1'
    cross = doc(base / 'validation/CONDITIONAL_COMPARISON_CROSS_RUN.json', CROSS)
    sources = doc(run / 'EXACT_SCIENTIFIC_SOURCES.json', EXACT)
    require(len(sources['scientific_sources']) == 19 and
            sources['conditional_source_freeze_sha256'] == cross['source_freeze_sha256'] == FREEZE, 'freeze')
    for path, h in sources['scientific_sources'].items():
        read(old / path, h)
    read(old / C / 'SOURCE_FREEZE.json', FREEZE)
    files = cross['files']
    require(len({f['path'] for f in files}) == len(files) == 13, 'prior inventory')
    for f in files:
        b = read(new / f['path'], f['sha256'])
        blob = hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()
        require(blob == f['git_blob_sha'] and f['matched'] and len(b) == f['bytes'], 'prior identity')
    prior, current = cross['execution_records']
    compressed = read(result / 'COMPARISON.json.gz', COMPRESSED)
    raw = gzip.decompress(compressed)
    require(digest(raw) == current['result_sha256'] and len(raw) == 1051260, 'raw report')
    archive = run / 'conditional_comparison_results_v1.zip'
    read(archive, ARCHIVE)
    with zipfile.ZipFile(archive) as z:
        require(len(set(z.namelist())) == len(z.namelist()) == 15, 'archive count')
        for k in z.namelist():
            require(z.read(k) == (raw if k == 'run1/comparison/COMPARISON.json' else read(run/k)), 'archive member')
    for item in cross['identical_artifacts']:
        k, h = item['file'], item['sha256']
        require(read(result/k, h) == read(original/'results'/k, h), 'paired artifacts')
    seal = doc(result/'CONTINUOUS_SEAL.json')
    require(read(result/'ALL_CONTINUOUS_OR_PARTIAL.npz') ==
            read(result/'CONTINUOUS_SOLUTIONS.npz', seal['continuous_sha256']), 'complete partial')
    require(seal['old_integer_oracle_values_opened'] is False and seal['source_freeze_sha256'] == FREEZE, 'seal')
    require(len(seal['actor_artifacts']) == 9, 'actor material')
    for path, h in seal['actor_artifacts'].items():
        read(actor / path, h)
    qual = doc(old / C / 'results_qualification_v1/QUALIFICATION.json', cross['shared_qualification_sha256'])
    phys = doc(flow / 'REPLAY_QUALIFICATION.json', cross['shared_replay_report_sha256'])
    require(qual['all_passed'] and qual['source_freeze_sha256'] == FREEZE and phys['all_passed'] and
            phys['training_steps'] == 0 and phys['replayed_policies'] == 296 and
            phys['raw_actor_gate_outcomes'] == [False]*4, 'prerequisites')
    require(all(seal['actor_artifacts']['results/'+('assess/' if f.startswith('ACTOR') else 'train/')+f] == h
                for f,h in phys['input_sha256'].items()) and len(phys['input_sha256']) == 7, 'physical actor identity')
    read(flow/'ACTUAL_FLOW_POLICY_REPLAY.npz', PHYSICAL)
    before = doc(original / 'RUN_RECEIPT.json')
    after = doc(run / 'run1/RUN_RECEIPT.json')
    report = json.loads(raw)
    summary = doc(original / 'COMPARISON_SUMMARY.json')
    require(before['exit_code'] == after['exit_code'] == 0 and not before['timed_out'] and not after['timed_out']
            and before['scientific_all_required_gates_passed'] and before['slsqp_target_passed_separate']
            and before['source_and_actor_inputs_unchanged'] and after['originals_unchanged'] and
            after['staged_sources_and_inputs_unchanged'] and after['process_passed'], 'run receipts')
    require(after['new_replay_calls'] == after['new_qualification_runs'] == after['new_dp_searches'] ==
            after['training_steps'] == after['actor_parameters_updated'] == 0, 'new scope')
    require(report['training_steps'] == report['fresh_dp_oracle_calls'] == 0 and all(after['comparison_flags'].values())
            and report['source_freeze_sha256'] == FREEZE and report['qualification_sha256'] ==
            before['prerequisite_qualification_sha256'] == cross['shared_qualification_sha256'] and
            report['replay_sha256'] == before['prerequisite_replay_sha256'] == seal['replay_sha256'] ==
            cross['shared_replay_report_sha256'], 'comparison identities')
    require(prior['result_sha256'] == summary['original_result_sha256'] ==
            before['files']['results/COMPARISON.json']['sha256'] != current['result_sha256'] ==
            after['comparison_report']['sha256'], 'separate full reports')
    require(prior['scientific_seconds'] == before['scientific_seconds'] == summary['elapsed_seconds'] and
            prior['child_seconds'] == before['elapsed_child_seconds'] and
            current['scientific_seconds'] == report['elapsed_seconds'] and
            current['child_seconds'] == after['scientific_process_seconds'], 'times')
    require(prior['environment'] == doc(original/'ENVIRONMENT.json') and all(
        current['environment'][k] == v for k,v in after['package_versions'].items()), 'environments')
    for k,v in summary.items():
        if k.endswith('_timing'):
            require(v == prior[k] and all(report[k][a] == b for a,b in v.items() if 'seconds' not in a), 'counts')
        elif k not in ('original_result_sha256', 'elapsed_seconds'):
            require(v == report[k], 'summary ' + k)
    identity = dict(scientific_files=19, actor_files=9, prior_files=13, verified_zip_members=15,
                    byte_equal_artifacts=cross['identical_artifacts'], prior_full_report_available=False,
                    prior_full_report_sha256_from_receipt=prior['result_sha256'],
                    current_full_report_sha256=digest(raw), physical_arrays_sha256=PHYSICAL,
                    distinct_host_verified=False, jobs=[{k:x[k] for k in ('job_id','scientific_seconds','child_seconds')}
                        | {'environment':{k:x['environment'][k] for k in ('python','numpy','scipy')}}
                        for x in [prior,current]])
    return dict(identity=identity, cross=cross, report=report, seal=seal, phys=phys,
                protocols=[doc(old / p / 'PRE_RUN_PROTOCOL.json') for p in (A,C,P)],
                q=arrays(result/'CONTINUOUS_SOLUTIONS.npz'), grid=arrays(result/'GRID_SCORES.npz'),
                physical=arrays(flow/'ACTUAL_FLOW_POLICY_REPLAY.npz'),
                assessment=doc(actor/'results/assess/ASSESSMENT.json'),
                actor=arrays(actor/'results/assess/ACTOR_EVALUATION.npz'),
                scores=arrays(actor/'results/assess/SCORED_POLICIES.npz'),
                training=doc(actor/'results/train/TRAINING.json'),
                weights=[arrays(actor/('results/train/final_%d.npz'%s)) for s in SEEDS])


def flat(a):
    if isinstance(a,(list,tuple)):
        for x in a:
            yield from flat(x)
    else:
        yield a


def discrepancy(a,b):
    delta = [abs(x-y) for x,y in zip(flat(a),flat(b),strict=True)]
    require(delta and all(map(math.isfinite,delta)), 'finite differences')
    return max(delta)


def certify(stats, k, a, b, tol=2e-11):
    d = discrepancy(a,b)
    require(d <= tol, f'{k} {d} exceeds {tol}')
    stats[k] = max(stats.get(k,0.),d)
    return d


def sym(u,v):
    return ((u,)*4,) + tuple(tuple(v if j==i else 0. for i in J) for j in J)


def actor(w, context):
    b,d,c = context
    def affine(x,m,h,f):
        return tuple(f(fsum([t]+[a*r for a,r in zip(x,col,strict=True)]))
                     for col,t in zip(zip(*m,strict=True),h,strict=True))
    x = ((b-1)/.75,(d-.5)*4,(c-.1)*10)
    hidden = affine(x,w['w1'],w['b1'],tanh)
    s,t = affine(hidden,w['w2'],w['b2'],lambda y:1/(1+exp(-y)))
    return sym(s/4,(1-s)*t)


def root(y):
    # In this profile y <= 0 and 1.125 <= h' <= 1.2. Use scalar bisection.
    require(y <= 1e-15, 'nonpositive RHS')
    lo,hi = -abs(y),0.
    for _ in range(58):
        x = (lo+hi)/2
        if x == lo or x == hi:
            break
        if 1.2*x + .075*math.log(math.cosh(x)) < y:
            lo = x
        else:
            hi = x
    return (lo+hi)/2


def moments(u, d, cost):
    m = (d*fsum(u[:4])+(1-d)*fsum(u[4:]))/4
    v = (d*fsum((x-m)**2 for x in u[:4])+(1-d)*fsum((x-m)**2 for x in u[4:]))/4
    g = sqrt(1+2*v)
    return m,g,m-cost-.3*v/(1+g)


def evaluate(context, q, observed=None):
    b,d,c = context
    a = 51*b/160
    den = -expm1(-a)
    price = b*c
    early = q[0]
    require(len(q) == 5 and all(len(t) == 4 for t in q) and min(flat(q)) >= -2e-13
            and fsum(early)+max(map(fsum,q[1:])) <= 1+2e-13, 'budget')
    def output(served):
        return -expm1(-a*served)/den
    def slope(served):
        return a*exp(-a*served)/den
    def loss(row,j):
        return fsum((y-(i==j))**2 for i,y in enumerate(row))
    total = tuple(tuple(early[i]+q[j+1][i] for i in J) for j in J)
    y0,y1 = observed or (tuple(map(output,early)),tuple(tuple(map(output,row)) for row in total))
    u0 = tuple(-loss(y0,j) for j in J)
    u1 = tuple(root(-loss(y1[j],j)-price*fsum(q[j+1])) for j in J)
    u = u0+u1
    m,g,rhs = moments(u,d,price*fsum(early))
    value = root(rhs)
    # Complete basis coefficient 0 is the stop/continue contrast.
    # Three within-group Walsh contrasts followed by three group interactions.
    def contrast(x):
        return tuple((x[0]+x[j]-fsum(x[i] for i in (1,2,3) if i!=j))/4 for j in (1,2,3))
    vs,vl = contrast(u0),contrast(u1)
    cd = sqrt(2*d*(1-d))
    z = (cd*(fsum(u0)-fsum(u1))/4,)+tuple(sqrt(2)*(d*x+(1-d)*y) for x,y in zip(vs,vl))+tuple(
        cd*(x-y) for x,y in zip(vs,vl))
    require(abs(hypot(1,*z)-g)<1e-13, 'complete variance')
    h0 = 1.2+.075*tanh(value)
    w = [(d if i<4 else 1-d)*(1-.3*(x-m)/g)/(4*h0) for i,x in enumerate(u)]
    require(min(w)>0, 'monotonicity')
    late = [w[j+4]/(1.2+.075*tanh(u1[j])) for j in J]
    dy = tuple(tuple(late[j]*2*slope(total[j][i])*((i==j)-y1[j][i]) for i in J) for j in J)
    early_g = tuple(2*slope(early[i])*(w[i]-y0[i]*fsum(w[:4]))+fsum(
        row[i] for row in dy)-price/h0 for i in J)
    grad = (early_g,)+tuple(tuple(dy[j][i]-late[j]*price for i in J) for j in J)
    support = max(max(early_g),fsum(max(0,max(row)) for row in grad[1:]))
    dot = fsum(x*y for x,y in zip(flat(grad),flat(q),strict=True))
    gu = fsum(early_g)
    gv = fsum(grad[j+1][j] for j in J)
    require(support-dot >= -2e-12, 'dual gap')
    return dict(value=value, gap=support-dot, z=z, y0=y0, y1=y1, u1=u1,
                support=support, gu=gu, gv=gv, gradient=grad)


def late_target(context):
    b,d,c = context
    a = 51*b/160
    den = -expm1(-a)
    lo,hi = 0.,1.
    for _ in range(60):
        z = (lo+hi)/2
        if 2*a*exp(-a*z)*(1+expm1(-a*z)/den)/den > b*c:
            lo = z
        else:
            hi = z
    return (lo+hi)/2


def conditional(u,target):
    return sym(u,max(0,min(target-u,1-4*u)))


def quantize(q,k):
    def assign(values,r,t):
        shares = [*values, max(0.,r-sum(values))]
        mass = [t*max(0.,x)/r for x in shares]
        n = [math.floor(x) for x in mass]
        order = sorted(range(5),key=lambda j:(n[j]-mass[j],j))
        for j in order[:t-sum(n)]:
            n[j] += 1
        require(sum(n) == t, 'rounding')
        return tuple(x/k for x in n[:4])
    e = assign(q[0],1.,k)
    left,r = k-round(k*sum(e)), max(0.,1.-sum(q[0]))
    return (e,)+tuple(assign(row,r,left) if r and left else (0.,)*4 for row in q[1:])


def discrete(context,k):
    # For fixed early counts, every extra off-target late allocation weakly
    # worsens its event and costs service. Complete-law monotonicity then
    # lets us maximize each event separately over the target count.
    b,d,c = context
    alpha = 51*b/160
    x = [-expm1(-alpha*(i/k))/-expm1(-alpha) for i in range(k+1)]
    cost = b*c/k
    table = {(i,r): max(-(1-x[t])**2-cost*(t-i) for t in range(i,i+r+1))
             for i in range(k+1) for r in range(k-i+1)}
    best = -math.inf
    count = 0
    for a in range(k//4+1):
        for j in range(a,(k-a)//3+1):
            for l in range(j,(k-a-j)//2+1):
                for z in range(l,k-a-j-l+1):
                    early = (a,j,l,z)
                    r = k-sum(early)
                    square = fsum(x[i]**2 for i in early)
                    u0 = [2*x[i]-1-square for i in early]
                    u1 = [root(table[i,r]-max(0.,square-x[i]**2)) for i in early]
                    best = max(best,moments(u0+u1,d,cost*(k-r))[2])
                    count += 1
    return root(best), count


def check_oracles(d):
    scores = d['scores']
    error = {}
    n = 0
    values = []
    for i,context in enumerate(scores['contexts']):
        row = []
        for h,k in enumerate((12,24)):
            v,j = discrete(context,k)
            n += j
            certify(error,'optimum',v,scores['oracle_value'][i][h])
            early = scores['oracle_early'][i][h]
            final = scores['oracle_final'][i][h]
            policy = (tuple(t/k for t in early),) + tuple(tuple((t-u)/k for t,u in zip(f,early)) for f in final)
            certify(error,'attainment',evaluate(context,policy)['value'],v)
            row.append(v)
        values.append(row)
    return values, dict(optima=74,early_orbits=n,max_abs_error=error)


def policies(d,s,i):
    q = d['q']
    return (q['conditional_q'][24+i],q['warm_q'][s][i],q['slsqp_q'][s][i],q['late_only_q'][s][24+i])


def physical_recheck(d):
    scores = d['scores']
    thresholds = d['protocols'][2]['thresholds']
    results = {}
    for m,name in enumerate(('raw','refined')):
        a = {k[len(name)+1:]:v for k,v in d['physical'].items() if k.startswith(name+'_')}
        matching = {k:dict(exact=0,within_tolerance=0) for k in METHODS}
        errors = {}
        flow_errors = []
        for s in J:
            for i,context in enumerate(scores['contexts']):
                n = 37*s+i
                q = scores[name+'_q'][s][i]
                calc = evaluate(context,q)
                actual = (a['actual_early'][n],a['actual_final'][n])
                via_saved = evaluate(context,q,observed=actual)
                certify(errors,'flow_output',(calc['y0'],calc['y1']),actual,thresholds['output_error'])
                for k in ('value','z'):
                    ref = a['reference_'+k][n]
                    obs = a['actual_'+k][n]
                    limit = thresholds[k+'_error']
                    certify(errors,'saved_pair_'+k,ref,obs,limit)
                    certify(errors,'from_output_'+k,via_saved[k],obs,limit)
                    certify(errors,'reference_'+k,calc[k],ref,limit)
                certify(errors,'score_value',calc['value'],scores[name+'_value'][s][i])
                certify(errors,'score_gap',calc['gap'],scores[name+'_gap'][s][i])
                for k,p in zip(METHODS,policies(d,s,i),strict=True):
                    e = discrepancy(q,p)
                    matching[k]['exact'] += (e==0)
                    matching[k]['within_tolerance'] += (e <= thresholds['actor_policy_reconstruction_error'])
                    if k == 'slsqp' and m == 1:
                        triggered = d['assessment']['seeds'][s]['refinement'][i]['triggered']
                        require((e==0)==triggered,'old refined and forced match')
                        if e==0:
                            flow_errors.append(discrepancy(evaluate(context,p)['value'],a['actual_value'][n]))
        recorded = d['phys']['policies'][m]
        require(recorded['count'] == 148 and name == recorded['method'] and
                errors['saved_pair_value'] == recorded['max_value_error'] and
                errors['saved_pair_z'] == recorded['max_z_error'], 'saved discrepancies')
        # Match only the predeclared seed and known point, including all 20 coordinates.
        context = scores['contexts'][-1]
        q = scores[name+'_q'][0][-1]
        calc = evaluate(context,q)
        certify(errors,'implicit_gradient',calc['gradient'],a['actual_gradient'],thresholds['full_gradient_error'])
        certify(errors,'saved_gradient',a['actual_gradient'],a['analytic_gradient'],thresholds['full_gradient_error'])
        ends = (sym(0,0), ((1.,0.,0.,0.),)+sym(0,0)[1:],sym(0,1),
                ((.1,)*4,)+tuple(tuple(.6 if i==(j+1)%4 else 0 for i in J) for j in J))
        for t,end in enumerate(ends):
            direction = a['directions'][t]
            require(tuple(flat(direction)) == tuple(x-y for x,y in zip(flat(end),flat(q))), 'direction')
            prod = fsum(x*y for x,y in zip(flat(direction),flat(calc['gradient'])))
            certify(errors,'implicit_direction',prod,a['directional_autograd'][t],thresholds['full_gradient_error'])
            certify(errors,'saved_direction',a['directional_autograd'][t],a['directional_fd'][t],
                    thresholds['directional_finite_difference_error'])
            def point(eps):
                return tuple(tuple(x+eps*dx for x,dx in zip(row,delta)) for row,delta in zip(q,direction))
            step = d['protocols'][2]['autograd']['step']
            v1,v2 = [evaluate(context,point(x*step))['value'] for x in (1,2)]
            fd = (-3*calc['value']+4*v1-v2)/(2*step)
            certify(errors,'independent_direction',prod,fd,thresholds['directional_finite_difference_error'])
        recorded = d['phys']['autograd'][m]
        require(name == recorded['method'] and recorded['seed']==291201 and recorded['context_index']==36 and
                errors['saved_gradient'] == recorded['full_gradient_error'] and
                errors['saved_direction'] == recorded['directional_finite_difference_error'], 'gradient summary')
        results[name] = dict(historical_policy_rows=148, gradient_rows=1, directions=4,
                             max_abs_error=errors, aligned_policy_matches=matching)
        if m:
            results[name]['matched_forced_slsqp_max_value_difference'] = max(flow_errors)
    return dict(previous=results, matching_tolerance=thresholds['actor_policy_reconstruction_error'],
                physical_reruns=0, new_torch_trajectories=0)


def check_trace(context, target, row, q, errors):
    trace = row['trace']
    require(len(trace)==row['policy_evaluations'] and [t['u'] for t in trace[:2]] == [0.,.25]
            and len({t['u'] for t in trace}) == len(trace) and row['observed_gap_target_passed']
            and row['observed_gap']<=1e-8, 'conditional endpoints')
    require(any(all(row[k]==v for k,v in t.items()) for t in trace), 'selected point')
    require(q == sym(row['u'],row['v']), 'trace choice')
    certify(errors,'late_target',target,row['target'])
    for t in trace:
        u,v = t['u'],t['v']
        p = sym(u,v)
        certify(errors,'conditional_late',p,conditional(u,target))
        point = evaluate(context,p)
        face = 'carry' if row['target']>=1-3*u else 'zero_late' if row['target']<=u else 'interior'
        require(t['face']==face, 'trace face')
        slope = point['gu']-dict(carry=4,zero_late=0,interior=1)[face]*point['gv']
        for a,b in [('gu','partial_u'),('gv','partial_v'),('value','value'),('gap','observed_gap')]:
            certify(errors,'trace_'+b,point[a],t[b])
        certify(errors,'trace_derivative',slope,t['derivative'])
    require(evaluate(context,q)['gap'] <= 1e-8, 'conditional gap')
    return len(trace)


def continuous(d):
    q,r = d['q'],d['report']
    scores,assessment = d['scores'],d['assessment']
    errors = {}
    p = d['protocols'][0]
    def grid(t):
        return list(itertools.product(*(t[k] for k in ('budget','deadline_probability','service_cost'))))
    contexts = tuple(grid(p['train_cartesian']) + grid(p['heldout_cartesian']) + [(1.,.35,.15)])
    require(q['contexts'] == contexts and len(contexts)==len(set(contexts))==61 and
            contexts[24:]==scores['contexts'] and all(scores[k]==v for k,v in d['actor'].items()), 'order')
    require(len(r['cold'])==61 and len(r['seeds'])==4 and d['training']['trained_parameters']==98 and
            d['training']['all_passed'] and not assessment['all_raw_primary_gates_passed'], 'coverage')
    targets = [late_target(context) for context in contexts]
    cold_calls,warm_calls,forced_calls = 0,0,0
    gaps = dict(cold=[],warm=[],forced_slsqp=[])
    for i,c in enumerate(contexts):
        row = r['cold'][i]
        require(row['context']==i,'cold order')
        cold = q['conditional_q'][i]
        cold_calls += check_trace(c,targets[i],row,cold,errors)
        gaps['cold'].append(row['observed_gap'])
        calc = evaluate(c,cold)
        for k,b in [('value','value'),('z','z'),('u1','late_value')]:
            certify(errors,'cold_'+k,calc[k],q['conditional_'+b][i])
    rows = []
    worse = 0
    iterations = []
    for s,seed in enumerate(SEEDS):
        a = r['seeds'][s]
        old = assessment['seeds'][s]
        train = d['training']['seeds'][s]
        require(a['seed']==seed==old['seed']==train['seed'] and
                len(a['diagnosis'])==61 and len(a['warm'])==len(a['slsqp'])==len(old['refinement'])==37,
                'seed dimensions')
        fail = []
        train_values = []
        for i,c in enumerate(contexts):
            raw = q['raw_q'][s][i]
            late = q['late_only_q'][s][i]
            certify(errors,'actor_reconstruction',raw,actor(d['weights'][s],c),
                    d['protocols'][2]['thresholds']['actor_policy_reconstruction_error'])
            certify(errors,'late_only',conditional(raw[0][0],targets[i]),late)
            initial,post = evaluate(c,raw),evaluate(c,late)
            detail = a['diagnosis'][i]
            optimum = q['conditional_value'][i]
            regret,gain = optimum-initial['value'],post['value']-initial['value']
            group = 'train' if i<24 else 'observed_development' if i<60 else 'known'
            require(detail['context']==i and detail['group']==group and detail['symmetric_support_error']<1e-10 and
                    gain >= -2e-12 and -2e-11 <= regret <= initial['gap']+2e-11, 'diagnosis')
            u,v = raw[0][0],raw[1][0]
            require(raw == sym(u,v), 'symmetric actor')
            gu,gv = initial['gu'],initial['gv']
            require(abs(initial['support']-max(0,gu/4,gv))<1e-10,'symmetric support')
            compare = dict(early=u,late=v,carry=1-4*u,unused=1-4*u-v,partial_u=gu,partial_v=gv,
                           support=initial['support'],gap=initial['gap'],early_dot=u*gu,late_dot=v*gv,
                           raw_value=initial['value'],late_only_value=post['value'],late_only_gap=post['gap'],
                           late_only_value_gain=gain,conditional_value=optimum,conditional_regret=regret)
            for k,t in compare.items():
                certify(errors,'diagnosis',t,detail[k])
            certify(errors,'face_sum',fsum(detail['face_components'].values()),initial['gap'],1e-10)
            worse += (post['gap']>initial['gap']+2e-11)
            if i<24:
                train_values.append(initial['value'])
                continue
            j = i-24
            require(raw==scores['raw_q'][s][j], 'same old actor')
            old_gap = scores['raw_observed_root_budgeted_gap'][s][j]
            certify(errors,'raw_budgeted_gap',initial['gap'],old_gap)
            triggered = initial['gap']>p['refinement']['trigger_observed_gap']
            require(triggered==old['refinement'][j]['triggered'] and
                    triggered==(old_gap>p['primary_gate']['continuous_raw_actor_max_observed_gap']), 'trigger')
            if j<36 and triggered:
                fail.append(j)
            if not triggered:
                require(raw==scores['refined_q'][s][j], 'old skip')
            warm,forced = a['warm'][j],a['slsqp'][j]
            require(i==warm['context']==forced['context'], 'forced order')
            warm_calls += check_trace(c,targets[i],warm,q['warm_q'][s][j],errors)
            gaps['warm'].append(warm['observed_gap'])
            solve = evaluate(c,q['slsqp_q'][s][j])
            certify(errors,'forced_value',solve['value'],forced['value'])
            certify(errors,'forced_gap',solve['gap'],forced['observed_gap'])
            require(forced['triggered'] and forced['optimizer_success'] and forced['target_passed'] and
                    solve['gap']<=1e-5 and forced['observed_gap']<=1e-5 and
                    forced['policy_evaluations']==forced['function_calls']+2 and 0<forced['iterations']<=40,
                    'forced quality')
            gaps['forced_slsqp'].append(forced['observed_gap'])
            iterations.append(forced['iterations'])
            forced_calls += forced['policy_evaluations']
        certify(errors,'train_mean',fsum(train_values)/24,train['final_mean_value'])
        require(a['train_mean_value_replay_error']<2e-11 and fail==old['raw_failed_contexts']
                and old['raw_primary_gate_passed']==(not fail) and fail, 'original raw quality')
        rows.append(dict(seed=seed,development_failures=len(fail),maximum_raw_gap=old['raw_max_gap'],
                         raw_pass=False, known_triggered=old['refinement'][-1]['triggered']))
    for name,count in [('cold',sum(t['policy_evaluations'] for t in r['cold'][24:])),
                       ('warm',warm_calls),('slsqp',forced_calls)]:
        require(r[name+'_observed_timing']['policy_evaluations_sum']==count,'calls')
    require(all(r[k] for k in ('execution_complete','conditional_target_passed','slsqp_target_passed',
                              'diagnostic_identities_passed','train_value_replay_passed','grid_bounds_passed')),
            'public verdict')
    return dict(old_actor=rows, old_actor_parameters_per_seed=98,actor_reconstructions=244,
                raw_late_pairs=244, late_only_gap_worsened_by_over_2e_minus_11=worse,
                calls=dict(cold=cold_calls,warm=warm_calls,forced_including_pre_post=forced_calls),
                forced_iterations=dict(total=sum(iterations),maximum=max(iterations)),
                decision_counts={k:len(v) for k,v in gaps.items()},
                maximum_recorded_observed_gaps={k:max(v) for k,v in gaps.items()},max_abs_error=errors)


def integer(d):
    scores,grid = d['scores'],d['grid']
    oracle,search = check_oracles(d)
    errors = {}
    totals = {}
    methods = METHODS+('raw','refined')
    for h,k in enumerate((12,24)):
        rows = []
        changed = dict(better=0,worse=0,tied=0)
        on_skip = []
        for s in J:
            for i,context in enumerate(scores['contexts']):
                q = policies(d,s,i)+(scores['raw_q'][s][i],scores['refined_q'][s][i])
                rounded = [quantize(t,k) for t in q]
                require(rounded[0]==rounded[1]==rounded[2], 'aligned quantization')
                regret = []
                for t,policy in enumerate(rounded):
                    calc = evaluate(context,policy)
                    value,gap = calc['value'],calc['gap']
                    loss = oracle[i][h]-value
                    require(-3e-11<=loss<=gap+3e-11, 'grid bounds')
                    regret.append(loss)
                    if t<4:
                        saved = [grid[b][s][i][h][t] for b in ('value','gap','regret')]
                    else:
                        require(scores['integer_q'][s][i][h][t-4]==policy, 'old rounding')
                        saved = [scores['integer_'+b][s][i][h][t-4] for b in ('value','gap','regret')]
                        require(saved[2]==grid['old_'+methods[t]+'_regret'][s][i][h], 'old regret copy')
                    require(saved[2]==scores['oracle_value'][i][h]-saved[0], 'grid regret identity')
                    for name,u,v in zip(('value','gap','regret'),saved,[value,gap,loss]):
                        certify(errors,name,u,v,3e-11)
                if i==36:
                    continue
                rows.append(regret)
                delta = regret[0]-regret[5]
                triggered = d['assessment']['seeds'][s]['refinement'][i]['triggered']
                require(not triggered or rounded[0]==rounded[5], 'triggered equality')
                if not triggered:
                    on_skip.append(delta)
                changed['better' if delta<-3e-11 else 'worse' if delta>3e-11 else 'tied'] += 1
        require(len(rows)==144 and len(on_skip)==31, 'developed sample sizes')
        means = {key:fsum(v)/len(v) for key,v in zip(methods,zip(*rows))}
        certify(errors,'means',[means[t] for t in METHODS],d['report']['observed_development_regret_mean'][h])
        fixed = d['cross']['integer_regret_mean_on_36_observed_contexts_times_4_seeds']['K'+str(k)]
        certify(errors,'means',means['cold'],fixed['new_full_solved'])
        certify(errors,'means',means['refined'],fixed['old_gated_refined'])
        delta = means['cold']-means['refined']
        require((delta>0) == (k==12) and (delta<0) == (k==24), 'direction')
        totals['K'+str(k)] = dict(development_mean_regret=means,
                                delta_cold_minus_old_refined=delta,paired_144=changed,
                                triggered_113_all_equal=True,skipped_31_mean_delta=fsum(on_skip)/31)
    return dict(independent_integer_oracles=search, checked_new_grid_rows=1184, checked_old_grid_rows=592,
                development=totals, max_abs_error=errors)


def run(new,old,physical):
    d = inputs(new,old,physical)
    return dict(inputs=d['identity'], continuous=continuous(d), prior_flow=physical_recheck(d),
                integer=integer(d), new_training_steps=0, imported_upstream_code=False,
                fresh_contexts=0, new_host_proof=False, fresh_physical_replay=False)


if __name__=='__main__':
    require(len(sys.argv) in (2,4),'check.py COMPARISON_ROOT [FROZEN_SOURCE_ROOT PREVIOUS_REPLAY_ROOT]')
    roots = list(map(Path,sys.argv[1:]))
    print(json.dumps(run(*(roots*3 if len(roots)==1 else roots)),sort_keys=True,indent=2,allow_nan=False))
