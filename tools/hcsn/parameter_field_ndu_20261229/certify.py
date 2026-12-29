"""Independent finite-model certificate for saved outputs. No Rust compilation."""
from fractions import Fraction as F
from itertools import product
from math import isqrt, isfinite
from pathlib import Path
import json
import hashlib
import sys

INDEX = Path('research/hcsn_parameter_field_ndu_20261229/SOURCE_LOCK.json')
LOCK = 'f50529fd419f1d50a2e58899be72149e2b8cbfb421ebfd3e6a1e641919c025d8'
NDU = 'research/ndu_portfolio_continuation_20261229/rust_moment_ndu/'
DOCS = 'research/hcsn_strong_anchor_docs_20261229/results/'
MIX = 'research/hcsn_byte_mixture_20261229/SCORES.json'
SIZE = ('0.1B','0.5B','1B')
S = 10**42
PRINT = 10**22
PINS = {}


def pin():
    data = INDEX.read_bytes()
    assert hashlib.sha256(data).hexdigest() == LOCK
    for record in json.loads(data)['snapshots'].values():
        for k, v in record['files'].items():
            assert k not in PINS and not k.startswith('/') and '..' not in Path(k).parts
            PINS[k] = v


def read(path):
    data = Path(path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[path], path
    return data


def get(path):
    return json.loads(read(path))


def q(x):
    y = float(x)
    assert isfinite(y)
    return F.from_float(y)


def floor(x):
    return F(x*S//1,S)


def ceil(x):
    return -floor(-x)


def down(x):
    return int(x*PRINT//1)


def up(x):
    return -down(-x)


def sqrt_range(x):
    assert x >= 0
    n = isqrt(x.numerator*S*S//x.denominator)
    a = F(n,S)
    b = a if a*a == x else F(n+1,S)
    assert a*a <= x <= b*b
    return a,b


def log_cosh_range(x):
    # The returned points and images in this dataset have |x|<=1/2.
    assert abs(x) <= F(1,2)
    t = c = F(1)
    for k in range(1,13):
        t *= x*x / ((2*k-1)*(2*k))
        c += t
    omitted = t*x*x/(25*26)
    hi = c + omitted/(1-x*x/(27*28))
    z = floor((c-1)/(c+1))
    w = ceil((hi-1)/(hi+1))
    assert 0 <= z <= w <= F(1,10)

    def series(a):
        term = a
        total = F(0)
        for i in range(16):
            total += 2*term/(2*i+1)
            term *= a*a
        return total

    return floor(series(z)),ceil(series(w)+2*w**33/(33*(1-w*w)))


def H(x,p):
    d,r,l,_,_,_ = p
    base = (1+d*r)*x
    if not l:
        return base,base
    return tuple(base + d*l*b for b in log_cosh_range(x))


def admit(p):
    d,r,l,b,m,R = p
    assert d>0 and r>l>=0 and 0<=b*m<=1 and m>0 and R>=0
    assert (r-l)*m > R + b*m*m/(8*d)
    return 1/(1+d*(r-l))


def rhs(v,counts,reward,p):
    d,_,_,b,m,R = p
    assert -R <= reward <= 0 and len(v)==len(counts) and 1<=len(v)<=128
    assert all(-m <= u <= 0 for u in v)
    assert all(type(k) is int and k>=0 for k in counts)
    n = sum(counts)
    assert 0 < n <= 10**9
    mean = sum(k*u for k,u in zip(counts,v))/n
    var = sum(k*(u-mean)**2 for k,u in zip(counts,v))/n
    lo,hi = sqrt_range(1+var/d)
    z = mean + d*reward
    return z - b*d*(hi-1),z - b*d*(lo-1)


def gap(a,b):
    return a[0]-b[1], a[1]-b[0]


def sep(a,b):
    return max(abs(x) for x in gap(a,b))


def exact_linear(model,p,selected,w):
    d,r,l,b,m,R = p
    assert not l and not b
    solutions = {}
    for pi in product((0,1),repeat=4):
        matrix = []
        for j,k in enumerate(pi):
            count = model['counts'][j][k]
            row = [(1+d*r)*int(i==j)-F(c,sum(count)) for i,c in enumerate(count)]
            matrix.append(row+[d*q(model['rewards'][j][k])])
        initial = [list(row) for row in matrix]
        for i in range(4):
            pivot = next(j for j in range(i,4) if matrix[j][i])
            matrix[i],matrix[pivot] = matrix[pivot],matrix[i]
            matrix[i] = [x/matrix[i][i] for x in matrix[i]]
            for j in range(4):
                if j!=i:
                    matrix[j] = [x-matrix[j][i]*y for x,y in zip(matrix[j],matrix[i])]
        val = tuple(row[-1] for row in matrix)
        assert all(-m <= x <= 0 for x in val)
        assert all(sum(x*y for x,y in zip(row[:4],val)) == row[-1] for row in initial)
        solutions[pi] = val
    best = tuple(max(v[j] for v in solutions.values()) for j in range(4))
    assert solutions[tuple(selected)] == best
    assert sum(v==best for v in solutions.values()) == 1
    return max(abs(x-y) for x,y in zip(w,best))


def verify_stationary():
    folder=NDU+'actual_stationary_v1/gates_v1/qualification_v1/'
    models=get(folder+'INPUTS.json')
    table=read(folder+'RUST_OUTPUT.tsv').decode().strip().splitlines()
    original=get(folder+'QUALIFICATION.json')
    range_report=get(NDU+'actual_range_v2/gates_v1/qualification_v1/RANGE_QUALIFICATION.json')
    assert len(models)==len(table)==18
    assert original['reference_failures']==48 and not original['passed']
    assert [r['model_id'] for r in original['comparisons'] if not r['passed']]==[12,13,14]
    assert range_report['passed'] and range_report['numerical']['rust_rows']==832
    output=[]
    for i,(model,line) in enumerate(zip(models,table)):
        f=line.split('\t')
        assert len(f)==20 and int(f[0])==i==model['id']
        assert f[1]=='ObservedToleranceMet' and int(f[3])==len(f[-1].split(','))
        w=list(map(q,f[7:11]))
        image=list(map(q,f[11:15]))
        policy=list(map(int,f[15:19]))
        p=tuple(map(q,model['parameters']))
        d,_,_,b,m,R=p
        C=admit(p)
        err=imerr=delta=F(0)
        margins=[]
        for s,k in enumerate(policy):
            assert k in (0,1)
            scores=[rhs(w,model['counts'][s][j],q(model['rewards'][s][j]),p) for j in (0,1)]
            margins.append(gap(scores[k],scores[1-k])[0])
            point_gap=sep(H(w[s],p),scores[k])
            residual_gap=sep(H(image[s],p),scores[k])
            err=max(err,point_gap)
            imerr=max(imerr,residual_gap)
            delta=max(delta,min(C*point_gap,abs(w[s]-image[s])+C*residual_gap))
        assert len(margins)==4 and min(margins)>0
        assert delta<=C*err and delta<=F(1,10**11)
        e=delta/(1-C)
        assert e < F(2,10**9) and C*imerr < F(2,10**11)
        # z, before H inversion, has common sup Lipschitz constant 1.
        margin=min(margins)-2*e
        assert margin>0
        # Uniform perturbation to z. Strictly below the printed threshold.
        allowance=margin*(1-C)/2
        tv=allowance/(m+b*m*m/2)
        record=dict(id=i,policy=policy,greedy_at_true_fixed_point=True,policy_loss=0,
                    point_value_error_upper=up(e),backup_image_error_upper=up(C*imerr),
                    actual_residual_upper=up(delta),rhs_gap_at_point_lower=down(min(margins)),
                    rhs_gap_at_optimum_lower=down(margin),perturbation_threshold_lower=down(allowance),
                    tv_only_threshold_lower=down(tv),rate_only_threshold_lower=down(allowance/d))
        if i in (12,13,14):
            difference=exact_linear(model,p,policy,w)
            assert difference<=e
            record.update(exact_linear_policies=16,exact_value_difference_upper=up(difference))
        output.append(record)
    fields=['point_value_error_upper','backup_image_error_upper','actual_residual_upper',
            'rhs_gap_at_point_lower','rhs_gap_at_optimum_lower','perturbation_threshold_lower',
            'tv_only_threshold_lower','rate_only_threshold_lower']
    extrema={k:(max if k.endswith('upper') else min)(r[k] for r in output) for k in fields}
    return dict(scale=PRINT,models=output,extrema=extrema,
        historical_stationary_passed=original['passed'],historical_reference_failures=original['reference_failures'],
        historical_range_scientific_passed=range_report['passed'],new_scipy_runs=0,new_rust_runs=0)

# A one-time action chooses an arm before the event is drawn.
# Every arm/event pair owns an absorbing state with reward rate -loss.
EVENT_PROFILE = tuple(map(F,(1,1,0,F(1,8),8,6)))


def fixed_event(arms,weights,pairs):
    d,r,l,b,m,R=EVENT_PROFILE
    C=admit(EVENT_PROFILE)
    assert (C,d,r,l)==(F(1,2),1,1,0)
    n=len(weights)
    assert 0<n<=128 and 1<=len(arms)<=16 and len(arms)*n+1<=128
    assert 2*len(arms)*n<=16384
    scores={}
    for name,loss in arms.items():
        assert len(loss)==n and all(F(0)<=x<=R for x in loss)
        for x in loss:
            # Under this profile, -x is exactly its own backup.
            assert H(-x,EVENT_PROFILE)==rhs([-x],[1],-x,EVENT_PROFILE)
        z=rhs([-x for x in loss],weights,F(0),EVENT_PROFILE)
        scores[name]=(z[0]/2,z[1]/2)
    # Never use midpoint sorting alone to establish a strict order.
    ranks=sorted(scores,key=lambda key:scores[key][0], reverse=True)
    assert all(gap(scores[i],scores[j])[0]>0 for i,j in zip(ranks,ranks[1:]))
    comparisons={}
    for a,t in pairs:
        gains=[x-y for x,y in zip(arms[t],arms[a])]
        lower,upper=gap(scores[a],scores[t])
        assert lower>0 or upper<0
        comparisons[a+' vs '+t]=dict(
            mean_loss_decrease=float(sum(k*x for k,x in zip(weights,gains))/sum(weights)),
            individual_regressions=sum(x<0 for x in gains),individual_wins=sum(x>0 for x in gains),
            largest_loss_increase=float(max(F(0),-min(gains))),
            root_gain_lower=down(lower),root_gain_upper=up(upper))
    return dict(states=n*len(arms)+1,events=n,ordered_actions=ranks,root_utility_intervals={
        key:[down(lower),up(upper)] for key,(lower,upper) in scores.items()},
        comparisons=comparisons)


def hcsn_events():
    docs,mixtures={},{}
    for lag in (0,32,128,256):
        group=get(DOCS+'LAG_'+str(lag)+'.json')['losses']['file']
        assert len(group)==56
        arms={a:[q(group[name][a][0]) for name in sorted(group)] for a in ['D','U']}
        docs[str(lag)]=fixed_event(arms,[1]*56,[('U','D')])
    measurements=get(MIX)
    labels=measurements['labels']
    assert len(measurements['groups'])==15 and len(set(labels))==len(labels)
    assert not measurements['all_scale_passed'] and not measurements['all_widths_passed']
    for width in SIZE:
        slots={'patch':width,'previous':'old_'+width,'credit':'credit_'+width,
               'pool':'cover_'+width,'grid':'grid','equal':'equal','ema':'ema'}
        arms={k:list(map(q,measurements['group_losses'][labels.index(source)])) for k,source in slots.items()}
        for name,loss in arms.items():
            assert abs(sum(loss)/15-q(measurements['group_average'][slots[name]])) < F(1,10**13)
        pairs=[('patch','previous'),('patch','grid'),('patch','credit'),('patch','equal'),
               ('grid','equal'),('pool','previous'),('previous','grid')]
        mixtures[width]=fixed_event(arms,[1]*15,pairs)
    return dict(scale=PRINT,profile=['1','1','0','1/8','8','6'],docs=docs,mixtures=mixtures,
                note='Post hoc. Count laws over frozen scores, not an estimated world model or a held-out controller.')


def edit_case():
    receipts={}
    for size in SIZE:
        raw=get('research/hcsn_foundation_20261227/results/'+size+'/edit_qualification.json')
        r=raw['linear_edit_receipt']
        assert raw['all_passed'] and r['protected_rank']==13 and r['editable_dimensions']==1
        assert r['changed_coefficients']==1 and r['delta_frobenius']==0.0625
        assert r['target_residual']==r['retention_residual']==0
        receipts[size]=dict(rank=r['protected_rank'],delta=r['delta_frobenius'],
            observed_drive_error=raw['drive_delta_absolute_error'],
            observed_phase_change=raw['maximum_phase_state_change'])
    # Drive increment on the two endpoint features (signal=target=+/-1,
    # uncertainty=budget=1). Their uncertainty coordinates are both 1.
    # Restricted support is row 0, column 6, matching the logged edit.
    step=F(1,16)
    old_shift=new_shift=step
    assert old_shift==new_shift!=0
    old,new=0,1
    keep=[F(0),step**2]
    edit=[old_shift**2,(new_shift-step)**2]
    chosen=fixed_event({'keep':keep,'edit':edit},[1,3],[('edit','keep')])
    assert chosen['ordered_actions'][0]=='edit' and edit[old]>keep[old] and edit[new]<keep[new]
    # Strict retention of the old drive plus the original 13 protected
    # directions spans 14 dimensions. In that feasible set, only KEEP survives.
    assert [a for a,v in [('keep',keep),('edit',edit)] if v[old]<=keep[old]]==['keep']
    # Diagnostic only: an extra interaction changes the model interface.
    def augmented(x,u):
        return step*u*(1+x)/2
    assert augmented(-1,1)==0 and augmented(1,1)==step
    return dict(logged_receipts=receipts,declared_old_new_counts=[1,3],
        old_and_new_drive_shift=str(step),protected_edit=chosen,
        retained_old_squared_error=str(edit[old]),strict_action='keep',
        projected_rank_after_old_endpoint=14,
        hypothetical_new_feature='u*(1+x)/2',new_feature_implemented=False,
        cumulative_unprotected_endpoint_shift_after_16_exact_increments=str(sum([step]*16)))


def law_stress():
    # This intentionally exceeds the uniform beta*M gate. The balanced
    # distribution satisfies the sharper law-specific gate. The rare one fails.
    p=tuple(map(F,(1,1,0,2,1,F(1,2))))
    d,r,l,b,m,R=p
    assert b*m>1 and (r-l)*m>=R
    def admissible(prob):
        return b*b*(1-prob)**2*m*m<=1+prob*(1-prob)*m*m/d
    assert admissible(F(1,2)) and not admissible(F(1,16))
    earlier=rhs([F(-1,16),F(-1)],[1,15],F(0),p)
    later=rhs([F(0),F(-1)],[1,15],F(0),p)
    a,b=gap(later,earlier)
    assert b<0 and -2<=later[0] and earlier[1]<=0
    return dict(uniform_v2_accepts=False,sharp_equal_counts=True,sharp_one_of_sixteen=False,
                rare_coordinate_increase='1/16',backup_change_interval=[down(a/2),up(b/2)])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('requires assertions')
    pin()
    if len(sys.argv)==2 and sys.argv[1]=='--sources':
        for p in PINS:
            read(p)
        print(len(PINS))
    else:
        assert len(sys.argv)==1
        answer=dict(source_lock=LOCK,scale=PRINT,stationary=verify_stationary(),
                    events=hcsn_events(),linear_edit=edit_case(),law=law_stress())
        print(json.dumps(answer,indent=2,sort_keys=True,allow_nan=False))
