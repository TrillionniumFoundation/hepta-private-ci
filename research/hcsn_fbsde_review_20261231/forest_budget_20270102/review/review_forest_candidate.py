from pathlib import Path
from fractions import Fraction
import hashlib, itertools, json, math, sys
sys.dont_write_bytecode = True
ROOT=Path('/tmp/hcsn_4ef88f28/repo/tools/hcsn/stateful_linear_operator_20261231_r19')
sys.path.insert(0,str(ROOT))
import mpmath as mp
from count_potential import CountPotential
from budget_messages import ForestPartition,cost_extrema,forest_layout
import forest_budget_feedback as forest
import fixed_budget_feedback as direct

def M(v):
    return mp.mpf(v.numerator)/v.denominator if isinstance(v,Fraction) else mp.mpf(v)

def check_engine():
    checks=cases=0
    maximum=mp.mpf(0)
    for size in range(1,5):
        graphs=[(),tuple((i,i+1) for i in range(size-1)),tuple((0,i) for i in range(1,size))]
        if size==4: graphs.append(((0,1),(2,3)))
        p=[[.25,.75] if i%2==0 else [.25,.5,.25] for i in range(size)]
        axes=[range(len(row)) for row in p]
        grid=list(itertools.product(*axes))
        for graph in set(graphs):
            potential=CountPotential([(-1)**i*.125*(i+1) for i in range(size)],
                [(i,j,(-1)**(i+j)*.0625) for i,j in graph],[i%3 for i in range(size)],1.)
            neighbors,components=forest_layout(size,potential.pairs)
            costs=[potential.delta(row) for row in grid]
            assert cost_extrema(potential,[len(row)-1 for row in p],neighbors,components)==(min(costs),max(costs))
            checks+=1
            for weights in ([0]*size,[2*(i+1) for i in range(size)],[i%3 for i in range(size)]):
                for cap in (0,1,2,3):
                    engine=ForestPartition(p,potential,weights,cap,neighbors,components,
                        max_work=10_000_000,max_coefficients=200_000)
                    expected={}
                    cavities=[[{} for k in axis] for axis in axes]
                    for row,cost in zip(grid,costs):
                        slot=min(cap,sum(w*n for w,n in zip(weights,row)))
                        scale=mp.exp(-M(cost))
                        factors=[M(p[i][n]) for i,n in enumerate(row)]
                        expected[slot]=expected.get(slot,mp.mpf(0))+mp.fprod(factors)*scale
                        for i,n in enumerate(row):
                            c=cavities[i][n]
                            c[slot]=c.get(slot,mp.mpf(0))+mp.fprod(factors[:i]+factors[i+1:])*scale
                    pairs=[(engine.distribution,expected)]
                    for i in range(size): pairs.extend(zip(engine.cavities(i),cavities[i]))
                    for got,want in pairs:
                        assert set(got)==set(want)
                        checks+=1
                        for slot,value in want.items():
                            error=abs(mp.exp(got[slot])-value)/max(1,abs(value))
                            assert error<mp.mpf('3e-13')
                            maximum=max(maximum,error)
                            checks+=1
                    cases+=1
    return dict(cases=cases,checks=checks,max_scaled_error=mp.nstr(maximum,30))

def problem(size=1):
    return dict(id='independent-forest-review',origin_time=2**53,duration=.5,temperature=1.,terminal_cost=0.,
        cells=[dict(beta=.4+.1*i,diffusion=.3,reset=.5,refractory=1.,kind='active',coordinate=.4+.1*i,count=i) for i in range(size)],
        hit_costs=[.125*(-1)**i for i in range(size)],pair_costs=[[i,i+1,.0625*(-1)**i] for i in range(size-1)],
        resource_weights=[2*(i+1) for i in range(size)],resource_initial=0,resource_budget=2)

def check_facade():
    checks=0
    maximum=0.
    for size in range(1,5):
        for mode in ('mixed','safe','overflow','disconnected'):
            p=problem(size)
            if mode=='safe': p['resource_budget']=100
            elif mode=='overflow': p['resource_initial']=3
            elif mode=='disconnected': p['pair_costs']=[]
            s=forest.initial_forest_state(p)
            a=forest.evaluate_forest_feedback(p,s,.7)
            b=direct.evaluate_fixed_feedback(p,s,.7)
            pairs=[(a[k],b[k]) for k in ('log_h','unpenalized_log_h','conditional_risk','conditional_feasible',
                'penalized_value','original_policy_value','h_horizon_over_h','risk_horizon',
                'linear_residual_ratio','hjb_residual','risk_martingale_residual')]
            for ac,bc in zip(a['cells'],b['cells']):
                pairs.extend((ac[k],bc[k]) for k in ('log_h_x','h_xx_over_h','V_x','V_xx','risk_x','risk_xx','u_star','Z'))
            for got,want in pairs:
                error=abs(got-want)/(1+abs(want))
                assert error<3e-12,(size,mode,got,want)
                maximum=max(maximum,error)
                checks+=1
    return dict(cases=16,checks=checks,max_scaled_error=maximum)

def reproduce_issues():
    p=problem()
    p.update(origin_time=0.,hit_costs=[0.],resource_weights=[1],resource_budget=0)
    s=forest.initial_forest_state(p)
    tiny=[]
    for fee,dual in ((0.,0.),(1e-30,0.),(1e-20,0.),(1e-12,0.),(0.,1e-20),(0.,1e-12)):
        p['hit_costs']=[fee]
        a=forest.evaluate_forest_feedback(p,s,dual)
        b=direct.evaluate_fixed_feedback(p,s,dual)
        tiny.append(dict(hit_cost=fee,dual=dual,forest_log_h=a['log_h'],existing_log_h=b['log_h'],
            forest_original_value=a['original_policy_value'],existing_original_value=b['original_policy_value'],
            existing_entropy_objective=b['original_objective_via_entropy'],
            forest_control=a['cells'][0]['u_star'],existing_control=b['cells'][0]['u_star']))
    potential=CountPotential([0.],[],[0],1.)
    neighbors,components=forest_layout(1,[])
    engine=ForestPartition([[.5,.5]],potential,[1],0,neighbors,components,max_work=100,max_coefficients=1)
    memory=dict(max_coefficients=1,reported_stored=engine.stored,
        live_cache_coefficients=sum(len(row) for table in engine.cache.values() for row in table),
        live_distribution_coefficients=len(engine.distribution),live_outside_coefficients=sum(len(row) for row in engine.outside))
    stars=[]
    for size in (8,16,32,64):
        pairs=[(0,i,.125) for i in range(1,size)]
        potential=CountPotential([0.]*size,pairs,[0]*size,1.)
        neighbors,components=forest_layout(size,pairs)
        engine=ForestPartition([[.5,.5]]*size,potential,[1]*size,1,neighbors,components,max_work=10_000_000,max_coefficients=200_000)
        for node in range(size): engine.cavities(node)
        stars.append(dict(nodes=size,work=engine.work,messages=len(engine.cache)))
    return dict(tiny_fees_and_duals=tiny,memory_budget_scope=memory,star_work=stars)

def check_history_and_boundaries():
    p=problem(2)
    p.update(origin_time=0.,duration=1.5,resource_budget=4)
    p['cells'][0]['count']=64
    states=[
        dict(elapsed=.25,cells=[dict(kind='refractory',coordinate=.125,added_count=1),
                               dict(kind='active',coordinate=.5,added_count=0)]),
        dict(elapsed=1.25,cells=[dict(kind='active',coordinate=.375,added_count=1),
                                dict(kind='active',coordinate=.5,added_count=0)]),
        dict(elapsed=1.5,cells=[dict(kind='active',coordinate=.375,added_count=1),
                               dict(kind='active',coordinate=.5,added_count=0)])]
    records=[]
    for state in states:
        a=forest.evaluate_forest_feedback(p,state,.7)
        b=direct.evaluate_fixed_feedback(p,state,.7)
        keys=('log_h','conditional_risk','original_policy_value','h_horizon_over_h','risk_horizon')
        errors={k:abs(a[k]-b[k])/(1+abs(b[k])) for k in keys}
        assert max(errors.values())<3e-12
        assert a['cells'][0]['history_count']==65
        records.append(dict(elapsed=state['elapsed'],phase=state['cells'][0]['kind'],
            history_count=a['cells'][0]['history_count'],max_reference_error=max(errors.values())))
    # At a new hit, old remaining value = event fee + new remaining value.
    post=dict(elapsed=.25,cells=[dict(kind='refractory',coordinate=0.,added_count=1),
                                dict(kind='active',coordinate=.5,added_count=0)])
    post_result=forest.evaluate_forest_feedback(p,post,.7)
    fee=p['hit_costs'][0]+p['pair_costs'][0][2]*p['cells'][1]['count']
    hit_errors=[]
    for gap in (2**-7,2**-8,2**-9,2**-10):
        pre=dict(elapsed=.25,cells=[dict(kind='active',coordinate=gap,added_count=0),
                                   dict(kind='active',coordinate=.5,added_count=0)])
        r=forest.evaluate_forest_feedback(p,pre,.7)
        hit_errors.append(dict(gap=gap,value_gluing_error=abs(r['penalized_value']-fee-post_result['penalized_value']),
                               risk_gluing_error=abs(r['conditional_risk']-post_result['conditional_risk'])))
    assert all(a['value_gluing_error']>b['value_gluing_error'] for a,b in zip(hit_errors,hit_errors[1:]))
    assert all(a['risk_gluing_error']>b['risk_gluing_error'] for a,b in zip(hit_errors,hit_errors[1:]))
    # The deterministic release changes no fee; approach its age-side trace.
    p['duration']=2.5
    release=dict(elapsed=1.5,cells=[dict(kind='active',coordinate=.5,added_count=1),
                                  dict(kind='active',coordinate=.5,added_count=0)])
    released=forest.evaluate_forest_feedback(p,release,.7)
    release_errors=[]
    for gap in (2**-7,2**-8,2**-9,2**-10):
        before=dict(elapsed=1.5,cells=[dict(kind='refractory',coordinate=1.-gap,added_count=1),
                                     dict(kind='active',coordinate=.5,added_count=0)])
        r=forest.evaluate_forest_feedback(p,before,.7)
        release_errors.append(dict(gap=gap,value_gluing_error=abs(r['penalized_value']-released['penalized_value']),
                                   risk_gluing_error=abs(r['conditional_risk']-released['conditional_risk'])))
    assert all(a['value_gluing_error']>b['value_gluing_error'] for a,b in zip(release_errors,release_errors[1:]))
    assert all(a['risk_gluing_error']>b['risk_gluing_error'] for a,b in zip(release_errors,release_errors[1:]))
    return dict(history_checks=records,hit_boundary_approach=hit_errors,release_boundary_approach=release_errors)

def main():
    mp.mp.dps=80
    hashes={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ('budget_messages.py','forest_budget_feedback.py')}
    data=dict(candidate_sha256=hashes,engine_independent_enumeration=check_engine(),
              facade_existing_reference=check_facade(),history_boundaries=check_history_and_boundaries(),
              issues=reproduce_issues())
    assert hashes=={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in hashes},'Source changed during review'
    Path(__file__).with_name('FOREST_CANDIDATE_REVIEW_RESULTS.json').write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(data,indent=2))

if __name__=='__main__': main()
