"""One bounded artificial qualification of the global eta upper envelope."""
from fractions import Fraction as F
from functools import lru_cache
import hashlib,itertools,json,resource,signal,time
from pathlib import Path
import eta_upper_envelope as env
import paired_ndu_bounds as nd


def main():
    resource.setrlimit(resource.RLIMIT_CPU,(8,9))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    signal.alarm(15);started,cpu=time.monotonic(),time.process_time()
    atoms=[F(-1),F(-19,20),F(0),F(1),F(3)];policies=[]
    for counts in itertools.product(range(5),repeat=5):
        if sum(counts)==4:
            policies.append({'payoff':{-x:F(k,4) for x,k in zip(atoms,counts) if k},'calls':F(1)})
    @lru_cache(None)
    def val(index,eta):return nd.score(policies[index],eta)
    objectives=[nd.objective(p) for p in policies]
    grids=[(F(-1),F(3)),(F(-1),F(0),F(3)),tuple(F(i,4) for i in range(-4,13))]
    cases=checks=0
    for k in range(32):
        family=tuple((k+d)%len(policies) for d in (0,17,41))
        target=max(objectives[i] for i in family)
        for grid in grids:
            exact=[max(val(i,eta) for i in family) for eta in grid]
            loose=[x+F((j+k)%5,32) for j,x in enumerate(exact)]
            for supplied in (exact,loose):
                result=env.envelope(grid,supplied);assert result['upper']>=target
                for j in range(81):
                    eta=F(-1)+F(j,20);actual=max(val(i,eta) for i in family)
                    upper=env.point_bound(result,eta)
                    assert actual<=upper<=result['upper'];checks+=1
                middle=result['cells'][result['refinement_order'][0]]['next_midpoint']
                new_grid=sorted((*grid,middle));values=dict(zip(grid,supplied))
                values[middle]=max(val(i,middle) for i in family)
                refined=env.envelope(new_grid,[values[x] for x in new_grid])
                assert target<=refined['upper']<=result['upper'];cases+=1
    constant={'payoff':{F(0):F(1)},'calls':F(1)}
    risky={'payoff':{F(1):F(9,10),F(-3):F(1,10)},'calls':F(1)}
    curve=[max(nd.score(p,eta) for p in (constant,risky)) for eta in (F(0),F(3,2),F(3))]
    assert curve[1]<(curve[0]+curve[2])/2
    root=Path(__file__).resolve().parent
    result={'schema':'hepta-eta-upper-envelope-artificial-qualification-v1',
        'artificial_only':True,'checkpoints_read':0,'Actor_calls':0,'worlds_generated':0,
        'fit_calls':0,'LP_solver_calls':0,'policy_PMFS':len(policies),
        'family_envelope_cases':cases,'point_inequalities':checks,
        'refinement_monotonicity_cases':cases,
        'nonconcave_supremum_witness':{'etas':['0','3/2','3'],'values':curve,
            'midpoint_below_endpoint_average':True},
        'source_sha256':{name:hashlib.sha256((root/name).read_bytes()).hexdigest()
            for name in ['eta_upper_envelope.py','paired_ndu_bounds.py',Path(__file__).name]},
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
        'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    signal.alarm(0);print(json.dumps(result,indent=2,default=str))


if __name__=='__main__':main()
