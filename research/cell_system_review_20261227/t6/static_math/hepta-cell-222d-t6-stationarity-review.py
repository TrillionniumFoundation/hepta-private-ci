"""Bounded static residual diagnostics on saved T6 endpoints only.

No fitting, RNG, native calls, experiment imports, or policy-state adoption.
Independent 80-digit directed Decimal second-order dual intervals evaluate
the fixed known polynomial over predetermined points and interval covers.
"""
from collections import Counter
from decimal import Context, Decimal as D, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

BASE=Path('/tmp/hepta-cell-222d')
SOURCE=BASE/'repo/research/cell_system_review_20261227/t6'
SAVED=BASE/'t6-local/results'
OUT=Path('/tmp/hepta-cell-222d-t6-stationarity-review.json')
PLAN=Path('/tmp/hepta-cell-222d-t6-stationarity-review.plan.json')
S=1<<32
B=3865470566
LO=Context(prec=80,rounding=ROUND_FLOOR)
HI=Context(prec=80,rounding=ROUND_CEILING)
CHECKS=Counter()


def require(condition,message):
    if not condition:raise AssertionError(message)
    CHECKS['assertions']+=1


def exact(value):
    result=D.from_float(value) if isinstance(value,float) else D(value)
    if not result.is_finite():raise ArithmeticError('Nonfinite static-review input')
    return result


def point(value):
    value=exact(value)
    return value,value


ZERO=point(0)
ONE=point(1)
TWO=point(2)
FLOOR=point('1e-12')
QUARTER=point('0.25')


def rational(value):
    value=F(value)
    return (LO.divide(D(value.numerator),D(value.denominator)),
            HI.divide(D(value.numerator),D(value.denominator)))


def add(a,b):return LO.add(a[0],b[0]),HI.add(a[1],b[1])
def sub(a,b):return LO.subtract(a[0],b[1]),HI.subtract(a[1],b[0])


def mul(a,b):
    if b[0]==b[1]:
        if b[0]>=0:return LO.multiply(a[0],b[0]),HI.multiply(a[1],b[0])
        return LO.multiply(a[1],b[0]),HI.multiply(a[0],b[0])
    if a[0]==a[1]:return mul(b,a)
    endpoints=[(x,y) for x in a for y in b]
    return min(LO.multiply(x,y) for x,y in endpoints),max(HI.multiply(x,y) for x,y in endpoints)


def divide(a,n):return LO.divide(a[0],D(n)),HI.divide(a[1],D(n))


def total(values):
    result=ZERO
    for value in values:result=add(result,value)
    return result


def negate(interval):return interval[1].copy_negate(),interval[0].copy_negate()


def absolute(interval):
    if interval[0]>=0:return interval
    if interval[1]<=0:return negate(interval)
    return D(0),max(x.copy_abs() for x in interval)


def positive_divide(a,b):
    require(0<b[0]<=b[1],'positive interval denominator')
    return LO.divide(a[0],b[1]),HI.divide(a[1],b[0])


def encoded(interval):return [str(interval[0]),str(interval[1])]


def sign(interval):
    if interval[0]>0:return 1
    if interval[1]<0:return -1
    if interval==ZERO:return 0
    return None


def const(value):return point(value),ZERO,ZERO


def dadd(a,b):return tuple(add(a[j],b[j]) for j in range(3))


def dmul(a,b):
    value=mul(a[0],b[0])
    first=add(mul(a[1],b[0]),mul(a[0],b[1]))
    second=add(add(mul(a[2],b[0]),mul(TWO,mul(a[1],b[1]))),mul(a[0],b[2]))
    return value,first,second


def self_check():
    count=0
    for value in [F(-1,2),F(0),F(1,4)]:
        variable=(rational(value),ONE,ZERO)
        square=dmul(variable,variable)
        cube=dmul(square,variable)
        polynomial=dadd(dadd(cube,dmul(const(2),square)),dmul(const(-3),variable))
        expected=[value**3+2*value**2-3*value,3*value**2+4*value-3,6*value+4]
        for interval,truth in zip(polynomial,expected):
            require(F(interval[0])<=truth<=F(interval[1]),'fixed dual-order arithmetic check')
            count+=1
    return {'fixed_algebra_checks':count,'all_passed':True,'no_world_generation':True}


class KnownPolynomial:
    def __init__(self):
        self.worlds={};self.cache={};self.world_evaluations=0

    def register(self,domain,seed,worlds):
        self.worlds[(domain,seed)]=[{
            'r':[[const(x) for x in row] for row in w['reward']],
            'p':[[[const(x) for x in row] for row in state] for state in w['transition']],
            'terminal':[const(x) for x in w['terminal']],
            'initial':[const(x) for x in w['initial']],
            'beta':const(w['beta']),'gamma':const(w['gamma'])} for w in worlds]

    def evaluate(self,domain,seed,left,right=None):
        left=F(left);right=left if right is None else F(right)
        require(-F(B,S)<=left<=right<=F(B,S),'diagnostic stays inside frozen feasible domain')
        key=(domain,seed,left,right)
        if key in self.cache:
            CHECKS['cache_hits']+=1
            return self.cache[key]
        require(len(self.cache)<465,'predeclared maximum 465 interval/point evaluations')
        interval=(rational(left)[0],rational(right)[1])
        probabilities=[(divide(sub(ONE,interval),2),point('-0.5'),ZERO),
                       (divide(add(ONE,interval),2),point('0.5'),ZERO)]
        results=[]
        for world in self.worlds[(domain,seed)]:
            rewards=[];branches=[]
            for state in range(2):
                reward=(ZERO,ZERO,ZERO);branch=[]
                for action in range(2):
                    reward=dadd(reward,dmul(probabilities[action],world['r'][state][action]))
                    for next_state in range(2):
                        branch.append((next_state,dmul(probabilities[action],world['p'][state][action][next_state])))
                rewards.append(reward);branches.append(branch)
            values=world['terminal']
            for _ in range(10):
                following=[]
                for state in range(2):
                    z=(ZERO,ZERO,ZERO)
                    for next_state,weight in branches[state]:z=dadd(z,dmul(weight,values[next_state]))
                    following.append(dadd(rewards[state],dadd(dmul(world['beta'],z),dmul(world['gamma'],dmul(z,z)))))
                values=following
            value=(ZERO,ZERO,ZERO)
            for state in range(2):value=dadd(value,dmul(world['initial'][state],values[state]))
            results.append(value)
        answer=tuple(divide(total(row[j] for row in results),len(results)) for j in range(3))
        require(all(x.is_finite() for interval in answer for x in interval),'finite interval output')
        self.cache[key]=answer
        self.world_evaluations+=len(results)
        require(self.world_evaluations<=5580,'predeclared maximum saved-world evaluations')
        return answer


def read(path):return json.loads(path.read_text())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    fits=read(SAVED/'FIT_RESULTS.json')
    regression=read(SOURCE/'REGRESSION_INPUTS.json')
    training=read(SAVED/'TRAINING_INPUTS.json')
    curves=[json.loads(x) for x in (SAVED/'CANDIDATE_CURVES.jsonl').read_text().splitlines()]
    lock=read(SOURCE/'SOURCE_LOCK.json')
    require(digest(SOURCE/'SOURCE_LOCK.json')=='79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010','same frozen T6 lock')
    require(all(digest(SOURCE/name)==sha for name,sha in lock['files'].items()),'all frozen sources match')
    input_paths=[SAVED/'FIT_RESULTS.json',SAVED/'TRAINING_INPUTS.json',SAVED/'CANDIDATE_CURVES.jsonl',
                 SOURCE/'REGRESSION_INPUTS.json',SOURCE/'PROTOCOL.json',SOURCE/'SOURCE_LOCK.json']
    identities={str(path):digest(path) for path in input_paths}
    model=KnownPolynomial()
    for seed in [275001,275005,275024]:model.register('old',seed,regression['worlds'][str(seed)])
    for seed in range(276001,276025):model.register('new',seed,training['worlds'][str(seed)])
    records=[]
    for seed in [275001,275005,275024]:
        fit=next(f for f in fits if f['domain']=='old_T5_regression' and f['seed']==seed)
        last=next(row for row in reversed(curves) if row['domain']=='old_T5_regression' and row['seed']==seed)
        q=fit['parameters_q32'][0];t=F(q,S)
        require(abs(q)<B,'old endpoint is strictly interior')
        base=model.evaluate('old',seed,t)
        residual=absolute(base[1])
        require(sign(base[1]) in [-1,1],'strict nonzero old endpoint derivative')
        global_cells=[]
        for index in range(64):
            left=F(-B,S)+F(2*B*index,64*S)
            right=F(-B,S)+F(2*B*(index+1),64*S)
            value=model.evaluate('old',seed,left,right)
            global_cells.append({'left':str(left),'right':str(right),'second_derivative':encoded(value[2])})
        global_lower=min(D(cell['second_derivative'][0]) for cell in global_cells)
        global_upper=max(D(cell['second_derivative'][1]) for cell in global_cells)
        lipschitz=max(global_lower.copy_abs(),global_upper.copy_abs())
        local_left=max(F(-B,S),t-F(1,32));local_right=min(F(B,S),t+F(1,32))
        local_cells=[]
        for index in range(16):
            left=local_left+(local_right-local_left)*F(index,16)
            right=local_left+(local_right-local_left)*F(index+1,16)
            value=model.evaluate('old',seed,left,right)
            local_cells.append({'left':str(left),'right':str(right),'second_derivative':encoded(value[2])})
        local_lower=min(D(cell['second_derivative'][0]) for cell in local_cells)
        local_upper=max(D(cell['second_derivative'][1]) for cell in local_cells)
        left_value=model.evaluate('old',seed,local_left)
        right_value=model.evaluate('old',seed,local_right)
        local_certificate={'domain':[str(local_left),str(local_right)],
            'second_derivative_hull':encoded((local_lower,local_upper)),
            'left_derivative':encoded(left_value[1]),'right_derivative':encoded(right_value[1]),
            'strict_concavity_certified':local_upper<0,
            'unique_interior_stationary_point_certified':local_upper<0 and left_value[1][0]>0 and right_value[1][1]<0}
        if local_certificate['unique_interior_stationary_point_certified']:
            mu=local_upper.copy_negate();local_l=local_lower.copy_negate()
            distance=(LO.divide(residual[0],local_l),HI.divide(residual[1],mu))
            gap=(LO.divide(LO.multiply(residual[0],residual[0]),HI.multiply(D(2),local_l)),
                 HI.divide(HI.multiply(residual[1],residual[1]),LO.multiply(D(2),mu)))
            local_certificate.update(mu_lower=str(mu),L_upper=str(local_l),
                distance_to_unique_local_maximum=encoded(distance),local_maximum_utility_gap=encoded(gap),
                maximum_possible_improvement_in_local_domain_below_floor=gap[1]<FLOOR[0])
        candidates=[]
        for exponent in range(28):
            for direction in [-1,1]:
                target=max(-B,min(B,q+direction*(1<<exponent)))
                evaluation=model.evaluate('old',seed,F(target,S))
                delta=rational(F(target-q,S))
                gain=sub(evaluation[0],base[0])
                directional=mul(base[1],delta)
                slack=sub(gain,add(mul(QUARTER,directional),FLOOR))
                armijo=directional[0]>0 and slack[0]>=0
                definitely_fails=directional[1]<=0 or slack[1]<0
                require(armijo or definitely_fails,'static enumerated Armijo decision resolved')
                candidates.append({'step_exponent':exponent,'direction':direction,'target_q32':target,
                    'actual_delta_q32':target-q,'gain':encoded(gain),'directional':encoded(directional),
                    'armijo_slack':encoded(slack),'true_armijo_passes':armijo,
                    'gain_sign':sign(gain)})
        neighbors=[row for row in candidates if row['step_exponent']==0]
        lattice=(max([D(0)]+[LO.multiply(D(row['gain'][0]),D(S)) for row in neighbors]),
                 max([D(0)]+[HI.multiply(D(row['gain'][1]),D(S)) for row in neighbors]))
        require(lattice[0]>0,'old endpoint has a strictly improving Q32 nearest neighbor')
        stop_analysis={'recorded_stop_reason':fit['stop_reason'],'last_candidate_accepted':last['accepted'],
                       'last_tested_step_q32':last['step_q32'],'next_stored_step_q32':fit['final_step_q32']}
        if fit['stop_reason']=='minimum_step_rejected':
            cert=last['certificate'];directional=cert['directional_derivative_interval'];improvement=cert['training_improvement_interval']
            threshold=cert['armijo_plus_floor_interval']
            applicable=directional[0]>0 and improvement[0]<threshold[1] and abs(last['candidate_parameters_q32'][0]-q)==1
            require(applicable,'minimum-step rejection theorem hypotheses')
            width_i=F(improvement[1])-F(improvement[0]);width_d=F(directional[1])-F(directional[0])
            rounding_slack=F(threshold[1])-(F(1,4)*F(directional[1])+F(1,10**12))
            require(rounding_slack>=0,'outward threshold slack nonnegative')
            noise=F(1,10**12)+width_i+F(1,4)*width_d+rounding_slack
            numerator=add(rational(noise),divide(mul(point(lipschitz),mul(rational(F(1,S)),rational(F(1,S)))),2))
            coarse=positive_divide(numerator,rational(F(3,4*S)))[1]
            require(residual[1]<coarse,'direct residual obeys rejected-step upper bound')
            stop_analysis.update(rejection_theorem_applies=True,
                certificate_widths={'gain':str(width_i),'directional':str(width_d),'threshold_slack':str(rounding_slack)},
                coarse_rejection_residual_upper=str(coarse),
                floor_only_residual_scale=str(positive_divide(FLOOR,rational(F(3,4*S)))[1]))
        record={'seed':seed,'q32':q,'parameter':str(t),'value':encoded(base[0]),'first_derivative':encoded(base[1]),
                'second_derivative_at_endpoint':encoded(base[2]),'tied_KKT_residual':encoded(residual),
                'nearest_neighbor_lattice_residual':encoded(lattice),'neighbors':neighbors,
                'global_second_derivative_hull':encoded((global_lower,global_upper)),'global_gradient_lipschitz_upper':str(lipschitz),
                'global_strict_concavity_certified':global_upper<0,'global_cover':global_cells,
                'local_certificate':local_certificate,'local_cover':local_cells,'stopping':stop_analysis,
                'fixed_scale_enumeration':{'count':len(candidates),'true_armijo_pass_count':sum(x['true_armijo_passes'] for x in candidates),
                    'positive_gain_count':sum(x['gain_sign']==1 for x in candidates),'candidates':candidates}}
        records.append(record)
        print('completed_saved_endpoint',seed,'unique_evaluations',len(model.cache),'derivative',encoded(base[1]),flush=True)
    boundary=[]
    for seed in range(276001,276025):
        fit=next(f for f in fits if f['domain']=='new_families' and f['seed']==seed and f['arm']=='monotone_backtracking')
        q=fit['parameters_q32'][0];require(abs(q)==B,'new endpoint is on specified box boundary')
        value=model.evaluate('new',seed,F(q,S))
        inward_q=q-1 if q>0 else q+1
        inward=model.evaluate('new',seed,F(inward_q,S))
        gain=sub(inward[0],value[0])
        outward=value[1][0]>0 if q>0 else value[1][1]<0
        require(outward and gain[1]<0,'new training endpoint has outward derivative and decreasing sole lattice neighbor')
        boundary.append({'seed':seed,'q32':q,'tied_derivative':encoded(value[1]),
                         'constrained_tied_KKT_residual':['0','0'],'inward_one_LSB_gain':encoded(gain),
                         'one_step_lattice_local_maximum':True,'global_optimum_claimed':False})
    require(all(digest(path)==identities[str(path)] for path in input_paths),'saved inputs unchanged')
    require(all(digest(SOURCE/name)==sha for name,sha in lock['files'].items()),'frozen sources unchanged')
    return {'status':'passed','old_endpoint_diagnostics':records,'new_boundary_diagnostics':boundary,
            'all_new_training_endpoints_tied_KKT_stationary':True,
            'evaluation_cost':{'unique_point_or_interval_evaluations':len(model.cache),'saved_world_evaluations':model.world_evaluations},
            'source_identity':identities,'source_lock_sha256':digest(SOURCE/'SOURCE_LOCK.json'),'checks':dict(CHECKS),
            'no_new_scientific_data':True,'no_training_updates':True,'native_calls':0,
            'scope':'Post-hoc static mathematical diagnostics of saved T6 known one-dimensional training polynomials'}


def main():
    plan={'schema':'hepta.T6.stationarity-static-plan.v1','precision':80,'rounding':['ROUND_FLOOR','ROUND_CEILING'],
          'old_seeds':[275001,275005,275024],'old_points':'Only frozen final endpoints, local bracket endpoints, and 56 fixed signed power-of-two Q32 moves per endpoint',
          'global_interval_cells_per_old_fit':64,'local_interval_cells_per_old_fit':16,'local_radius':'1/32',
          'power_of_two_exponents':list(range(28)),'new_boundary_seeds':list(range(276001,276025)),
          'new_boundary_queries':'Frozen endpoint and its sole feasible one-LSB neighbor',
          'maximum_unique_evaluations':465,'maximum_saved_world_evaluations':5580,
          'limits':{'cpu_seconds':60,'wall_seconds':180,'address_space_bytes':805306368,'file_bytes':8388608},
          'new_seed_selection':False,'random_generation':False,'new_training':False,'native_calls':0,
          'analysis_is_post_hoc':True,'results_must_not_be_adopted_as_new_fits':True}
    PLAN.write_text(json.dumps(plan,indent=2,sort_keys=True)+'\n')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    start_cpu,start_wall=time.process_time(),time.perf_counter();record={'status':'failed'}
    try:
        algebra=self_check();record=run();record['fixed_algebra_checks']=algebra
    except Exception as error:
        record.update(error_type=type(error).__name__,error=str(error),checks=dict(CHECKS));raise
    finally:
        record['diagnostic_cost']={'cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.perf_counter()-start_wall,
                                   'included_in_original_T6_budget':False,'native_calls':0,'new_training_updates':0}
        record['checker_sha256']=digest(Path(__file__))
        record['plan_sha256']=digest(PLAN)
        record['python']=sys.version
        OUT.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'status':record['status'],'evaluation_cost':record['evaluation_cost'],'diagnostic_cost':record['diagnostic_cost'],
                      'all_new_training_endpoints_tied_KKT_stationary':True},indent=2),flush=True)


if __name__=='__main__':main()
