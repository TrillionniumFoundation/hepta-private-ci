"""Analytically specified rational problems and refusals; no model/data test."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,resource,signal,os,time,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from exact_policy_lp import Problem,Constraint,solve,robust_bounds

def plain(v):
    if type(v) is F:return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
    if type(v) in (tuple,list):return [plain(x) for x in v]
    if type(v) is dict:return {k:plain(x) for k,x in v.items()}
    return v

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(100,110));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    signal.signal(signal.SIGALRM,lambda *unused:os._exit(124));signal.alarm(120)
    began=time.monotonic();checks=[]
    def check(name,result,assertion):
        passed=bool(assertion(result));checks.append({'name':name,'passed':passed,'result':plain(result)})
        if not passed:raise AssertionError(name)
    check('unconstrained_pure_per_context',
        solve(Problem((F(1,3),F(2,3)),((F(1,4),F(1,2)),(F(3,4),F(1,8))))),
        lambda x:x['value']==F(1,6) and x['policy']==((1,0),(0,1)))
    costs=((F(1,2),)+(F(3,4),)*4,)
    floors=tuple(Constraint('modality_'+str(m),tuple(F(1,2) if a==m else F(1) for a in range(5)),F(15,16)) for m in range(1,5))
    check('four_floors_force_five_way_mixture',solve(Problem((F(1),),costs,floors)),
        lambda x:x['value']==F(5,8) and x['policy']==((F(1,2),)+(F(1,8),)*4,))
    global_floor=Constraint('global_quality',(F(1),F(1,4),F(1),F(1,4)),F(3,8))
    check('global_floor_couples_contexts',
        solve(Problem((F(1,3),F(2,3)),((F(1,4),F(1,2)),(F(1,2),F(1,4))),(global_floor,))),
        lambda x:x['value']==F(7,24) and x['policy']==((F(1,2),F(1,2)),(0,1)))
    check('incompatible_floor',solve(Problem((F(1),),((F(1,2),F(1,4)),),
        (Constraint('impossible',(F(1,2),F(3,4)),F(1,4)),))),lambda x:x['status']=='INFEASIBLE')
    check('degenerate_equal_cost_redundant_floor',solve(Problem((F(1),),((F(1,2),F(1,2)),),
        (Constraint('equal',(F(1),F(1)),F(1)),))),lambda x:x['value']==F(1,2) and x['dual']['lower_bound']==F(1,2))
    check('single_action_no_active_inequality',solve(Problem((F(1,4),F(3,4)),((F(1,4),),(F(3,4),)))),
        lambda x:x['value']==F(5,8) and x['stats']['bases']==1)
    check('interval_feasible_cost_bracket',robust_bounds((F(1),),((F(1,4),F(1,2)),),((F(3,8),F(5,8)),),
        (('floor',(F(1,4),F(1,2)),(F(3,8),F(5,8)),F(1,2),F(3,4)),)),
        lambda x:x['status']=='BOUNDED_FEASIBLE' and x['cost_lower']==F(1,4) and x['cost_upper']==F(3,8) and x['gap_exponential_ratio']==F(3,2))
    check('conservatism_is_not_real_infeasibility',robust_bounds((F(1),),((F(1,2),),),((F(1,2),),),
        (('touching',(F(3,8),),(F(5,8),),F(1,2),F(1,2)),)),
        lambda x:x['status']=='CONSERVATIVE_INFEASIBLE_REAL_FEASIBILITY_UNRESOLVED')
    check('relaxed_infeasibility_implies_real_infeasibility',robust_bounds((F(1),),((F(1,2),),),((F(1,2),),),
        (('separated',(F(3,4),),(F(1),),F(1,4),F(1,2)),)),
        lambda x:x['status']=='REAL_PROBLEM_INFEASIBLE_WITHIN_INPUT_INTERVALS')
    widest=Problem((F(1,2),F(1,2)),(costs[0],costs[0]),tuple(Constraint(g.name,g.coefficients*2,g.upper) for g in floors))
    check('complete_3003_basis_enumeration',solve(widest),lambda x:x['value']==F(5,8) and x['stats']['bases']==3003)
    refusals=(
        ('float_input',lambda:solve(Problem((F(1),),((0.5,),)))),
        ('zero_exponential_cost',lambda:solve(Problem((F(1),),((F(0),),)))),
        ('reversed_interval',lambda:robust_bounds((F(1),),((F(1),),),((F(1,2),),),())),
        ('unnormalized_context',lambda:solve(Problem((F(1,2),),((F(1),),)))),
    )
    for name,operation in refusals:
        try:operation()
        except (TypeError,ValueError) as e:checks.append({'name':name,'passed':True,'expected_refusal':type(e).__name__,'message':str(e)})
        else:raise AssertionError('Missing refusal '+name)
    result={'schema':'ndu.fixed-output-policy-lp.exact-qualification.v1','passed':True,'checks':checks,'count':len(checks),
        'wall_seconds':time.monotonic()-began,'scope':'Analytically specified rational LP examples; no model/data result or exponential evaluation',
        'model_calls':0,'target_reads':0,'native_calls':0,
        'source_sha256':hashlib.sha256(Path(__file__).with_name('exact_policy_lp.py').read_bytes()).hexdigest()}
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode();out=Path(__file__).with_name('EXACT_QUALIFICATION.original.json')
    with out.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({'passed':True,'checks':len(checks),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'wall_seconds':result['wall_seconds']}))

if __name__=='__main__':main()
