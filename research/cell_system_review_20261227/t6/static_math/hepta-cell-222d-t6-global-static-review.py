"""Bounded global verification of three saved T6 one-dimensional polynomials.

This is static directed-interval mathematics only. No experiment module, RNG,
training loop, native function, world generation, or policy-state adoption.
The prior independent Decimal AD primitives are reused without modification.
"""
from collections import deque
from decimal import Decimal as D
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys
import time

PREFIX=Path('/tmp/hepta-cell-222d-t6-global-static-review')
PLAN=Path(str(PREFIX)+'.plan.json')
OUT=Path(str(PREFIX)+'.json')
HELPER=Path('/tmp/hepta-cell-222d-t6-stationarity-review.py')
LOCAL=Path('/tmp/hepta-cell-222d-t6-stationarity-review.json')
SOURCE=Path('/tmp/hepta-cell-222d/repo/research/cell_system_review_20261227/t6')
SEEDS=[275001,275005,275024]
BOUND=F(3865470566,1<<32)
LIMITS={'interval_evaluations':4096,'cpu_seconds':300,'wall_seconds':400,
        'internal_cpu_stop_seconds':280,'internal_wall_stop_seconds':380,
        'saved_world_evaluations':49152}
START_CPU=time.process_time()
START_WALL=time.monotonic()


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def require(condition,message):
    if not condition:raise AssertionError(message)


spec=importlib.util.spec_from_file_location('prior_independent_decimal_ad',HELPER)
ad=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ad)


def elapsed():
    return time.process_time()-START_CPU,time.monotonic()-START_WALL


def covers(leaves,left,right):
    """Check an exact rational partition, including both boundary points."""
    intervals=sorted((F(x['left']),F(x['right'])) for x in leaves)
    if not intervals:return False
    cursor=left
    for a,b in intervals:
        if a!=cursor or b<=a:return False
        cursor=b
    return cursor==right


class GlobalPolynomial(ad.KnownPolynomial):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.cache_hits=0

    def available(self,stage_limit=4096):
        cpu,wall=elapsed()
        return (len(self.rows)<min(stage_limit,LIMITS['interval_evaluations'])
                and cpu<LIMITS['internal_cpu_stop_seconds']
                and wall<LIMITS['internal_wall_stop_seconds'])

    def evaluate(self,seed,left,right,phase,depth):
        left,right=F(left),F(right)
        require(-BOUND<=left<right<=BOUND,'Exact interval stays within frozen feasible domain')
        key=(seed,left,right)
        if key in self.cache:
            self.cache_hits+=1
            return self.cache[key]
        require(self.available(),'Static diagnostic budget has capacity')
        interval=(ad.rational(left)[0],ad.rational(right)[1])
        probabilities=[(ad.divide(ad.sub(ad.ONE,interval),2),ad.point('-0.5'),ad.ZERO),
                       (ad.divide(ad.add(ad.ONE,interval),2),ad.point('0.5'),ad.ZERO)]
        results=[]
        for world in self.worlds[('old',seed)]:
            rewards=[];branches=[]
            for state in range(2):
                reward=(ad.ZERO,ad.ZERO,ad.ZERO);branch=[]
                for action in range(2):
                    reward=ad.dadd(reward,ad.dmul(probabilities[action],world['r'][state][action]))
                    for next_state in range(2):
                        branch.append((next_state,ad.dmul(probabilities[action],world['p'][state][action][next_state])))
                rewards.append(reward);branches.append(branch)
            values=world['terminal']
            for _ in range(10):
                following=[]
                for state in range(2):
                    z=(ad.ZERO,ad.ZERO,ad.ZERO)
                    for next_state,weight in branches[state]:
                        z=ad.dadd(z,ad.dmul(weight,values[next_state]))
                    following.append(ad.dadd(rewards[state],ad.dadd(ad.dmul(world['beta'],z),
                                     ad.dmul(world['gamma'],ad.dmul(z,z)))))
                values=following
            value=(ad.ZERO,ad.ZERO,ad.ZERO)
            for state in range(2):
                value=ad.dadd(value,ad.dmul(world['initial'][state],values[state]))
            results.append(value)
        answer=tuple(ad.divide(ad.total(row[j] for row in results),len(results)) for j in range(3))
        require(all(x.is_finite() for pair in answer for x in pair),'All outward interval endpoints finite')
        row={'id':len(self.rows),'seed':seed,'left':str(left),'right':str(right),
             'phase':phase,'depth':depth,'utility':ad.encoded(answer[0]),
             'first_derivative':ad.encoded(answer[1]),'second_derivative':ad.encoded(answer[2])}
        self.rows.append(row)
        self.cache[key]=row
        self.world_evaluations+=len(results)
        require(self.world_evaluations<=LIMITS['saved_world_evaluations'],'Saved-world budget respected')
        if len(self.rows)%128==0:
            cpu,wall=elapsed()
            print(json.dumps({'progress_intervals':len(self.rows),'phase':phase,
                              'cpu_seconds':cpu,'wall_seconds':wall}),flush=True)
        return row


def node(seed,left,right,depth,side=None):
    return {'seed':seed,'left':str(left),'right':str(right),'depth':depth,'side':side}


def children(item):
    a,b=F(item['left']),F(item['right']);middle=(a+b)/2
    return [node(item['seed'],a,middle,item['depth']+1,item['side']),
            node(item['seed'],middle,b,item['depth']+1,item['side'])]


def unresolved(item,reason,row=None):
    return dict(item,reason=reason,evaluation_id=None if row is None else row['id'])


def run(model):
    plan=read(PLAN)
    require(plan['limits']==LIMITS,'Frozen limits match executable')
    require(plan['hessian_stage_evaluation_limit']==3072,'Frozen Hessian-stage budget')
    require(plan['maximum_subdivision_depth']==40,'Frozen subdivision depth')
    require(plan['seeds']==SEEDS,'Exactly the three saved old families')
    require(plan['checker_sha256']==digest(Path(__file__)),'Frozen executable matches')
    require(plan['helper_sha256']==digest(HELPER),'Original executed AD helper unchanged')
    require(plan['local_results_sha256']==digest(LOCAL),'Original local numeric results unchanged')
    lock=read(SOURCE/'SOURCE_LOCK.json')
    require(digest(SOURCE/'SOURCE_LOCK.json')==plan['source_lock_sha256']==
            '79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010','Frozen T6 identity')
    require(all(digest(SOURCE/name)==sha for name,sha in lock['files'].items()),'All frozen T6 sources match')
    local=read(LOCAL)
    require(local['status']=='passed','Prior static local verification passed')
    require(local['checker_sha256']==digest(HELPER),'Prior numeric report bound to same AD helper')
    identities={str(path):digest(path) for path in [PLAN,LOCAL,HELPER,SOURCE/'SOURCE_LOCK.json',SOURCE/'REGRESSION_INPUTS.json']}
    regression=read(SOURCE/'REGRESSION_INPUTS.json')
    anchors={r['seed']:r for r in local['old_endpoint_diagnostics']}
    output={}
    for seed in SEEDS:
        worlds=regression['worlds'][str(seed)]
        require(len(worlds)==12,'Exactly twelve saved training worlds per old family')
        model.register('old',seed,worlds)
        anchor=anchors[seed]['local_certificate'];cover=anchors[seed]['local_cover']
        a,b=map(F,anchor['domain'])
        require(covers(cover,a,b),'Prior local negative-curvature cover is complete')
        require(all(D(x['second_derivative'][1])<0 for x in cover),'Prior local Hessians all strictly negative')
        require(D(anchor['left_derivative'][0])>0>D(anchor['right_derivative'][1]),'Prior local root bracket')
        refine=anchors[seed]['derived_interval_refinement']
        require(F(refine['local_maximum_utility_gap'][1])<F(1,10**12),'Prior refined gap below exact floor')
        output[seed]={'seed':seed,'saved_q32':anchors[seed]['q32'],'local_root_domain':anchor['domain'],
                      'hessian_leaves':[],'hessian_unresolved':[],'positive_curvature_witnesses':[],
                      'derivative_leaves':{'left':[],'right':[]},'derivative_unresolved':[],
                      'opposite_derivative_witnesses':[]}

    queue=deque(node(seed,-BOUND,BOUND,0) for seed in SEEDS)
    failed_curvature=set()
    while queue and model.available(3072):
        item=queue.popleft();seed=item['seed'];result=output[seed]
        if seed in failed_curvature:
            result['hessian_unresolved'].append(unresolved(item,'Global strict concavity already contradicted by positive curvature'))
            continue
        row=model.evaluate(seed,F(item['left']),F(item['right']),'hessian',item['depth'])
        lo,hi=map(D,row['second_derivative'])
        if hi<0:
            result['hessian_leaves'].append(row)
        elif lo>0:
            result['positive_curvature_witnesses'].append(row)
            result['hessian_unresolved'].append(unresolved(item,'Strict positive curvature witness',row))
            failed_curvature.add(seed)
        elif item['depth']>=40:
            result['hessian_unresolved'].append(unresolved(item,'Subdivision depth limit',row))
        else:
            queue.extend(children(item))
    for item in queue:
        output[item['seed']]['hessian_unresolved'].append(unresolved(item,'Hessian stage budget or time reserve reached'))
    stage_a_count=len(model.rows)

    queue=deque()
    for seed in SEEDS:
        result=output[seed]
        concave=(not result['hessian_unresolved'] and covers(result['hessian_leaves'],-BOUND,BOUND))
        result['global_strict_concavity_proved']=concave
        if concave:
            result['global_second_derivative_hull']=[
                str(min(D(row['second_derivative'][0]) for row in result['hessian_leaves'])),
                str(max(D(row['second_derivative'][1]) for row in result['hessian_leaves']))]
        else:
            a,b=map(F,result['local_root_domain'])
            queue.append(node(seed,-BOUND,a,0,'left'))
            queue.append(node(seed,b,BOUND,0,'right'))
    failed_sides=set()
    while queue and model.available():
        item=queue.popleft();seed=item['seed'];side=item['side'];result=output[seed]
        if (seed,side) in failed_sides:
            result['derivative_unresolved'].append(unresolved(item,'Opposite derivative sign already witnessed on this side'))
            continue
        row=model.evaluate(seed,F(item['left']),F(item['right']),'derivative_'+side,item['depth'])
        lo,hi=map(D,row['first_derivative'])
        if (side=='left' and lo>0) or (side=='right' and hi<0):
            result['derivative_leaves'][side].append(row)
        elif (side=='left' and hi<0) or (side=='right' and lo>0):
            result['opposite_derivative_witnesses'].append(row)
            result['derivative_unresolved'].append(unresolved(item,'Strict opposite derivative witness',row))
            failed_sides.add((seed,side))
        elif item['depth']>=40:
            result['derivative_unresolved'].append(unresolved(item,'Subdivision depth limit',row))
        else:
            queue.extend(children(item))
    for item in queue:
        output[item['seed']]['derivative_unresolved'].append(unresolved(item,'Total budget or time reserve reached'))

    for seed in SEEDS:
        result=output[seed];a,b=map(F,result['local_root_domain'])
        derivative_proof=(not result['derivative_unresolved'] and
                          covers(result['derivative_leaves']['left'],-BOUND,a) and
                          covers(result['derivative_leaves']['right'],b,BOUND))
        result['global_monotonic_sides_proved']=derivative_proof
        proved=result['global_strict_concavity_proved'] or derivative_proof
        result['unique_global_continuous_maximum_proved']=proved
        result['proof_route']='strict_concavity_and_local_root' if result['global_strict_concavity_proved'] else (
                              'strict_derivative_sides_and_local_root' if derivative_proof else 'unresolved')
        result['unique_global_Q32_argmax_claimed']=False
        if proved:
            result['global_continuous_maximum_gap']=anchors[seed]['derived_interval_refinement']['local_maximum_utility_gap']
            result['all_feasible_Q32_improvements_below_exact_T6_floor']=True
        result['interval_evaluations']=sum(row['seed']==seed for row in model.rows)
        result['saved_world_evaluations']=12*result['interval_evaluations']
    require(all(digest(Path(path))==sha for path,sha in identities.items()),'All prior and current frozen inputs unchanged')
    require(all(digest(SOURCE/name)==sha for name,sha in lock['files'].items()),'All 24 frozen source files unchanged')
    return {'status':'proved' if all(x['unique_global_continuous_maximum_proved'] for x in output.values()) else 'partially_proved_or_unresolved',
            'scope':'Post-hoc static global verification of three saved tied training polynomials only',
            'source_identities':identities,'source_lock_files_verified':len(lock['files']),
            'phase_evaluation_counts':{'hessian':stage_a_count,'derivative_fallback':len(model.rows)-stage_a_count},
            'results':list(output.values()),'all_interval_evaluations':model.rows,
            'evaluation_cost':{'interval_evaluations':len(model.rows),'saved_world_evaluations':model.world_evaluations,
                               'cache_hits':model.cache_hits},
            'new_worlds_generated':0,'training_updates':0,'native_calls':0,
            'changes_to_T6_or_prior_numeric_results':False,'unique_Q32_argmax_claimed':False}


def main():
    resource.setrlimit(resource.RLIMIT_CPU,(300,300))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
    require(not OUT.exists(),'Single static attempt; never overwrite an earlier global result')
    model=GlobalPolynomial();result={}
    try:
        result=run(model)
    except Exception as error:
        result={'status':'failed','error':repr(error),'all_interval_evaluations':model.rows,
                'evaluation_cost':{'interval_evaluations':len(model.rows),'saved_world_evaluations':model.world_evaluations},
                'new_worlds_generated':0,'training_updates':0,'native_calls':0}
        raise
    finally:
        cpu,wall=elapsed()
        result.update(checker_sha256=digest(Path(__file__)),plan_sha256=digest(PLAN),limits=LIMITS,
                      diagnostic_cost={'cpu_seconds':cpu,'wall_seconds':wall,'included_in_original_T6_budget':False,
                                       'included_in_prior_local_diagnostic_budget':False},python=sys.version)
        with OUT.open('x') as handle:json.dump(result,handle,indent=2,sort_keys=True)
    print(json.dumps({'status':result['status'],'evaluation_cost':result['evaluation_cost'],
                      'diagnostic_cost':result['diagnostic_cost'],
                      'results':[{k:r[k] for k in ['seed','proof_route','interval_evaluations','unique_global_continuous_maximum_proved']}
                                 for r in result['results']]}),flush=True)


if __name__=='__main__':main()
