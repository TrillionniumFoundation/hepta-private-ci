"""Exact synthetic validation of the fixed alpha=1 probability transport.

Every fixture has N=200 and seven ordered classes. No actual checkpoint, private
profile, held-out label, or market row is read. A separately pinned source audit
executes only the actual experiment's matrix-fitting statements on synthetic
inputs, without loading its runtime or running the actual experiment.
"""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import argparse
import ast
import json
import math
import random
import types

K=7
ALPHA=F(1)
MARKERS=tuple(map(F,[-13,-6,-2,0,2,6,13]))
FROZEN_SOURCE='e36df29cd476178345a3ac2c50fe94ad7597227f55f6eda7846459e504b4f1cf'


def dot(x,y):return sum((a*b for a,b in zip(x,y,strict=True)),F(0))


def normalize(row):
    row=tuple(F(x) for x in row)
    assert len(row)==K and all(x>=0 for x in row) and sum(row)>0
    return tuple(x/sum(row) for x in row)


def rank(matrix):
    a=[list(row) for row in matrix];r=0
    for c in range(len(a[0])):
        pivot=next((i for i in range(r,len(a)) if a[i][c]),None)
        if pivot is None:continue
        a[r],a[pivot]=a[pivot],a[r]
        divisor=a[r][c];a[r]=[x/divisor for x in a[r]]
        for i in range(r+1,len(a)):
            factor=a[i][c]
            a[i]=[x-factor*y for x,y in zip(a[i],a[r],strict=True)]
        r+=1
    return r


def fit(rows,labels):
    p=tuple(normalize(row) for row in rows);n=len(p)
    assert n==200 and len(labels)==n and all(type(y)is int and 0<=y<K for y in labels)
    counts=tuple(labels.count(i) for i in range(K))
    mu=tuple(sum(row[k] for row in p)/n for k in range(K))
    cross=tuple(tuple(sum((row[k] for row,y in zip(p,labels,strict=True) if y==i),F(0))
                      for k in range(K)) for i in range(K))
    prior=tuple(F(v+1,n+K) for v in counts)
    joint=tuple(tuple((cross[i][k]+mu[k])/(n+K) for k in range(K)) for i in range(K))
    matrix=tuple(tuple(joint[i][k]/mu[k] if mu[k] else prior[i] for k in range(K)) for i in range(K))
    empirical=tuple(F(v,n) for v in counts)
    covariance=tuple(tuple(cross[i][k]/n-empirical[i]*mu[k] for k in range(K)) for i in range(K))
    return dict(p=p,labels=tuple(labels),N=n,counts=counts,mu=mu,C=cross,J=joint,M=matrix,
                prior=prior,empirical_prior=empirical,Gamma=covariance,rho=F(n,n+K),floor=F(1,n+K))


def apply(matrix,p):return tuple(dot(row,normalize(p)) for row in matrix)


def validate(model):
    n,mu,c,j,m=model['N'],model['mu'],model['C'],model['J'],model['M']
    prior,gamma,rho=model['prior'],model['Gamma'],model['rho']
    assert sum(mu)==sum(prior)==1
    for i in range(K):
        assert sum(c[i])==model['counts'][i]
        assert sum(j[i])==prior[i]
        assert dot(m[i],mu)==prior[i]
        for k in range(K):
            assert m[i][k]>=model['floor']
            assert -j[i][k]/m[i][k]+mu[k]==0
            # J = [I + (1/N)11^T] C / (N+7), with alpha fixed to one.
            assert j[i][k]==(c[i][k]+sum(c[z][k] for z in range(K))/n)/(n+K)
            expected=prior[i]+(rho*gamma[i][k]/mu[k] if mu[k] else 0)
            assert m[i][k]==expected
        if not model['counts'][i]:assert all(v==model['floor'] for v in m[i])
    for k in range(K):
        assert sum(c[i][k] for i in range(K))==n*mu[k]
        assert sum(j[i][k] for i in range(K))==mu[k]
        assert sum(m[i][k] for i in range(K))==1
    assert rank(m)==rank(c)==1+rank(gamma)
    assert rank(c)<=sum(v>0 for v in model['counts'])
    numerator=sum((row[y]-mu[y] for row,y in zip(model['p'],model['labels'],strict=True)),F(0))
    assert numerator==n*sum(gamma[i][i] for i in range(K))
    for row in model['p'][::17]:
        q=apply(m,row)
        assert sum(q)==1 and min(q)>=model['floor']
        for i in range(K):
            correction=rho*sum((gamma[i][k]*(row[k]-mu[k])/mu[k] if mu[k] else 0 for k in range(K)),F(0))
            assert q[i]==prior[i]+correction
    return dict(rank_C=rank(c),rank_M=rank(m),observed_classes=sum(v>0 for v in model['counts']),
                zero_latent_columns=sum(v==0 for v in mu),scalar_Brier_numerator=numerator)


def marker_pullback(matrix):
    return tuple(sum((MARKERS[i]*matrix[i][k] for i in range(K)),F(0)) for k in range(K))


def marker_affinity(w):
    a=(w[-1]-w[0])/(MARKERS[-1]-MARKERS[0]);b=w[0]-a*MARKERS[0]
    return dict(slope=a,intercept=b,equal=all(v==a*m+b for v,m in zip(w,MARKERS,strict=True)),
                globally_partition_invariant=a>0 and all(v==a*m+b for v,m in zip(w,MARKERS,strict=True)))


def conditional_ce(joint,matrix):
    return -sum(float(joint[i][k])*math.log(float(matrix[i][k])) for i in range(K) for k in range(K) if joint[i][k])


def anti_fixture():
    first=[F(1,20)]*K;first[6]=F(7,10)
    second=[F(1,20)]*K;second[0]=F(7,10)
    return fit([first]*100+[second]*100,[0]*100+[6]*100)


def marker_collision_fixture():
    u=[F(1,7)]*K;v=[F(1),F(0),F(0),F(-2),F(0),F(0),F(1)]
    first=[a+b/28 for a,b in zip(u,v,strict=True)]
    second=[a-b/28 for a,b in zip(u,v,strict=True)]
    return fit([first]*100+[second]*100,[0]*100+[6]*100)


def encode(value):
    if isinstance(value,F):return str(value)
    if isinstance(value,dict):return {str(k):encode(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [encode(v) for v in value]
    return value


def source_probe(path,models):
    import numpy as np
    raw=path.read_bytes();assert sha256(raw).hexdigest()==FROZEN_SOURCE
    tree=ast.parse(raw);main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    loop=next(n for n in main.body if isinstance(n,ast.For) and ast.unparse(n.target)=='(name, raw)')
    chosen=[]
    allowed={'p','pb','mu','cross','joint','matrix','positive','residual'}
    for node in loop.body:
        if isinstance(node,ast.Assign):
            names=[t.id for t in node.targets if isinstance(t,ast.Name)]
            if names==['profile']:break
            if names and all(n in allowed for n in names):chosen.append(node)
            elif any(isinstance(t,ast.Subscript) and isinstance(t.value,ast.Name) and t.value.id=='matrix' for t in node.targets):chosen.append(node)
        elif isinstance(node,ast.Assert):chosen.append(node)
    assert sum(isinstance(n,ast.Assign) for n in chosen)==9
    module=ast.fix_missing_locations(ast.Module(body=chosen,type_ignores=[]))
    block=compile(module,'frozen_transport_fit_subset','exec')
    def normalize_float(row):
        values=[float(v) for v in row];total=sum(values)
        assert len(values)==7 and all(math.isfinite(v) and 0<=v<=1 for v in values)
        assert abs(total-1)<=1e-5
        return [v/total for v in values]
    max_difference=0.
    for model in models:
        env=dict(np=np,len=len,raw=np.array([[float(v) for v in row] for row in model['p']]),
                 B=np.ones(200,dtype=bool),yB=np.array(model['labels'],dtype=int),
                 prior=np.array([float(v) for v in model['prior']]),
                 calibration=types.SimpleNamespace(_probabilities=normalize_float))
        exec(block,env)
        reference=np.array([[float(v) for v in row] for row in model['M']])
        error=float(np.max(abs(env['matrix']-reference)))
        assert error<2e-14
        max_difference=max(max_difference,error)
    return dict(source_sha256=FROZEN_SOURCE,synthetic_models=len(models),
        executed='Only pinned p/mu/C/J/M/residual assignments and their assertions, with a scalar probability-normalization stand-in.',
        exact_reference_to_F64_max_matrix_difference=max_difference,
        actual_checkpoint_executed=False,F_labels_read=False,full_runtime_or_production_validator_executed=False)


def main(args):
    rng=random.Random(20261214161);models=[];checks=[]
    for case in range(28):
        active=1+case%7;observed=1+(case*3)%7
        p=[]
        for _ in range(200):
            cuts=sorted(rng.sample(range(1,700),active-1));points=[0]+cuts+[700]
            p.append(tuple(F(points[k+1]-points[k],700) if k<active else F(0) for k in range(K)))
        y=[rng.randrange(observed) for _ in range(200)]
        model=fit(p,y);models.append(model);checks.append(validate(model))
    anti=anti_fixture();ac=validate(anti);models.append(anti)
    assert ac['scalar_Brier_numerator']==-65
    q0=apply(anti['M'],anti['p'][0]);q6=apply(anti['M'],anti['p'][-1])
    assert q0[0]==q6[6]==F(472,621)>anti['prior'][0]==F(101,207)
    assert max(range(7),key=lambda i:q0[i])==0 and max(range(7),key=lambda i:q6[i])==6
    # A feasible sharper channel has better observed-label CE but strictly
    # worse constructed-joint CE. It is only a counterexample, not a tuned method.
    alt=[]
    for i in range(K):
        row=[]
        for k in range(K):
            t=F(int(i==6)) if k==0 else F(int(i==0)) if k==6 else F(1,2) if i in [0,6] else F(0)
            row.append(anti['rho']*t+anti['floor'])
        alt.append(tuple(row))
    assert all(sum(alt[i][k] for i in range(K))==1 for k in range(K))
    assert all(dot(alt[i],anti['mu'])==anti['prior'][i] for i in range(K))
    sharper=apply(alt,anti['p'][0])[0]
    assert sharper==F(166,207)>q0[0]
    joint_gap=conditional_ce(anti['J'],alt)-conditional_ce(anti['J'],anti['M'])
    assert joint_gap>0
    collision=marker_collision_fixture();cc=validate(collision);models.append(collision)
    assert cc['scalar_Brier_numerator']==0
    raw_scores=[dot(MARKERS,collision['p'][i]) for i in [0,199]]
    new_scores=[dot(MARKERS,apply(collision['M'],collision['p'][i])) for i in [0,199]]
    assert raw_scores==[0,0] and new_scores[0]<0<new_scores[1]
    assert new_scores==[-F(2275,3381),F(2275,3381)]
    constant=fit([[F(1,7)]*7]*200,[0]*80+[6]*120);models.append(constant);validate(constant)
    assert all(constant['M'][i][k]==constant['prior'][i] for i in range(K) for k in range(K))
    zero=fit([[0,0,1,0,0,0,0]]*200,[0]*80+[6]*120);models.append(zero);validate(zero)
    assert all(zero['M'][i][k]==zero['prior'][i] for i in range(K) for k in range(K))
    # Zero-column likelihood is unchanged by arbitrary column replacement.
    changed=[list(row) for row in zero['M']]
    for i in range(K):changed[i][0]=F(1,7)
    assert all(zero['J'][i][0]==0 for i in range(K))
    assert conditional_ce(zero['J'],changed)==conditional_ce(zero['J'],zero['M'])
    assert apply(changed,[1,0,0,0,0,0,0])!=apply(zero['M'],[1,0,0,0,0,0,0])
    # Zero cross-covariance does not rule out information nonlinear in p.
    base=[F(3,8)]+[F(1,20)]*5+[F(3,8)];nonlinear_rows=[];nonlinear_labels=[]
    for shift,label in [(F(1,4),0),(-F(1,4),0),(F(1,8),6),(-F(1,8),6)]:
        row=base.copy();row[0]+=shift;row[6]-=shift
        nonlinear_rows.extend([row]*50);nonlinear_labels.extend([label]*50)
    nonlinear=fit(nonlinear_rows,nonlinear_labels);models.append(nonlinear);validate(nonlinear)
    assert rank(nonlinear['Gamma'])==0 and rank(nonlinear['M'])==1
    assert all(nonlinear['M'][i][k]==nonlinear['prior'][i] for i in range(K) for k in range(K))
    nonlinear_predictions=[0 if abs(row[0]-row[6])>F(3,8) else 6 for row in nonlinear['p']]
    assert nonlinear_predictions==nonlinear_labels
    payoffs=((F(0),F(1),F(-1)),(F(0),F(-1),F(1)))
    aliased=max(sum(row[a] for row in payoffs)/2 for a in range(3))
    informed=sum(max(row) for row in payoffs)/2
    assert aliased==0 and informed==1
    # KL objective gap identity and channel contraction are numerical checks;
    # exact normalization, ranks and KKT above are rational checks.
    kl_checks=0;largest_ratio=0.;max_gap_identity=0.;max_training_identity=0.
    strict_training_improvements=0;constant_training_equalities=0
    for model in models:
        m,mu,pi=model['M'],model['mu'],model['prior']
        prior_loss=-math.fsum(math.log(float(pi[y])) for y in model['labels'])/200
        empirical_loss=-math.fsum(math.log(float(apply(m,p)[y])) for p,y in zip(model['p'],model['labels'],strict=True))/200
        latent_loss=-math.fsum(float(p[k])*math.log(float(m[y][k])) for p,y in zip(model['p'],model['labels'],strict=True) for k in range(K))/200
        regularizer=-math.fsum(float(mu[k])*math.log(float(m[i][k])) for i in range(K) for k in range(K))/K
        prior_regularizer=-math.fsum(math.log(float(v)) for v in pi)/K
        information=math.fsum(float(model['J'][i][k])*math.log(float(m[i][k]/pi[i])) for i in range(K) for k in range(K))
        rho=float(model['rho']);gain=prior_loss-empirical_loss
        identity=information/rho+(1-rho)/rho*(regularizer-prior_regularizer)+(latent_loss-empirical_loss)
        assert regularizer>=prior_regularizer-2e-14 and latent_loss>=empirical_loss-2e-14
        assert gain>=information/rho-2e-14 and abs(gain-identity)<2e-14
        max_training_identity=max(max_training_identity,abs(gain-identity))
        if rank(model['Gamma']):
            assert information>0 and gain>0;strict_training_improvements+=1
        else:
            assert gain==information==0;constant_training_equalities+=1
        alt=[[F(rng.randrange(1,20)) for _ in range(K)] for _ in range(K)]
        for k in range(K):
            total=sum(alt[i][k] for i in range(K))
            for i in range(K):alt[i][k]/=total
        gap=conditional_ce(model['J'],alt)-conditional_ce(model['J'],model['M'])
        kl=sum(float(model['mu'][k])*sum(float(model['M'][i][k])*math.log(float(model['M'][i][k]/alt[i][k])) for i in range(K)) for k in range(K))
        assert gap>=-1e-14 and abs(gap-kl)<2e-14
        max_gap_identity=max(max_gap_identity,abs(gap-kl))
        for _ in range(8):
            p=normalize([rng.randrange(1,30) for _ in range(K)]);r=normalize([rng.randrange(1,30) for _ in range(K)])
            q,t=apply(model['M'],p),apply(model['M'],r)
            original=sum(float(x)*math.log(float(x/y)) for x,y in zip(p,r,strict=True))
            final=sum(float(x)*math.log(float(x/y)) for x,y in zip(q,t,strict=True))
            bound=float(model['rho'])*original
            assert final<=bound+2e-14
            largest_ratio=max(largest_ratio,final/bound)
            assert sum(abs(x-y) for x,y in zip(q,t,strict=True))<=model['rho']*sum(abs(x-y) for x,y in zip(p,r,strict=True))
            kl_checks+=1
    report=dict(schema='hepta.wsp.probability-transport-synthetic.v1',synthetic_only=True,N=200,alpha=1,
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        exact_random_models=len(checks),exact_total_models=len(models),random_model_checks=checks,
        all_column_simplex_mean_floor_KKT_rank_and_covariance_identities=True,
        scalar_trace_identity='numerator=N*trace(Gamma); zero scalar does not imply Gamma=0',
        anti_correlated=dict(scalar_Brier_numerator=ac['scalar_Brier_numerator'],scalar_weight=0,
            raw_first=anti['p'][0],raw_second=anti['p'][-1],true_probability=q0[0],prior=anti['prior'][0],
            marker_affinity=marker_affinity(marker_pullback(anti['M'])),
            raw_and_transport_direction=[dot(MARKERS,anti['p'][0]),dot(MARKERS,q0)]),
        marker_collision=dict(scalar_Brier_numerator=cc['scalar_Brier_numerator'],scalar_weight=0,
            raw_first=collision['p'][0],raw_second=collision['p'][-1],raw_scores=raw_scores,transport_scores=new_scores,
            marker_affinity=marker_affinity(marker_pullback(collision['M']))),
        hard_label_CE_not_optimized=dict(constructed_joint_optimum_true_probability=q0[0],
            alternative_true_probability=sharper,alternative_preserves_mean_and_floor=True,
            alternative_constructed_joint_CE_increase=joint_gap),
        constant_probability=dict(all_columns_equal_prior=True,all_future_inputs_return_prior=True),
        zero_latent_columns=dict(count=6,frozen_fallback='Laplace prior pi',
            alternative_same_joint_objective=True,unseen_input_prediction_not_identified=True),
        nonlinear_information=dict(rank_Gamma=0,rank_M=1,all_transport_outputs_equal_prior=True,
            probability_vectors=[nonlinear['p'][i] for i in [0,50,100,150]],
            nonlinear_rule='class0 if abs(p0-p6)>3/8, else class6',
            nonlinear_exact_hits=200,constant_prior_argmax_hits=100),
        information_alias=dict(K=4,last_slot_payoffs=payoffs,
            state_probability=[F(1,2),F(1,2)],identical_probability_input=True,
            best_probability_only_NDU=aliased,full_state_optimal_NDU=informed,irreducible_regret=informed-aliased),
        numerical_diagnostics=dict(KL_channel_checks=kl_checks,largest_KL_to_rho_ratio=largest_ratio,
            maximum_objective_gap_identity_error=max_gap_identity,
            training_CE_improvement_identity_checks=len(models),
            strict_training_improvements=strict_training_improvements,
            constant_training_equalities=constant_training_equalities,
            maximum_training_gain_identity_error=max_training_identity),
        actual_source_fit_subset=source_probe(args.actual_source,models),
        limits=['Only the constructed joint conditional cross-entropy is globally optimized.',
                'Rank identities are for exact arithmetic; numerical singular values do not prove stored F64 rank.',
                'A changed direction cell requires separately refitting its conditional event law on allowed B data.',
                'No actual C/F label, checkpoint, payoff, profile or market result was loaded.',
                'No production schema, 16--32-row contract or option ordering was changed.'])
    args.output.write_text(json.dumps(encode(report),indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),exact_models=len(models),KL_checks=kl_checks,
                         fit_subset=report['actual_source_fit_subset'])))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actual-source',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path(__file__).with_suffix('.json'))
    main(p.parse_args())
