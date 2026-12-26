"""Independent saved-result verification; never imports the optimizer."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import sys
import time


def main():
    sys.set_int_max_str_digits(30000)
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    source = Path(__file__).resolve().parent
    run = Path('/tmp/wsp-two-law-risk-7b12-v1/run')
    freeze = json.loads((source/'SOURCE_FREEZE.json').read_bytes())
    for name, expected in freeze['files'].items():
        raw = (source/name).read_bytes()
        assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} == expected
    raw = (run/'RESULT.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == 'b3bf7c99162945c5472ddd204274ae6405948f7458189b5a246db303f9aff837'
    terminal = json.loads(raw)
    assert terminal['status'] == 'completed' and terminal['error'] is None
    result = terminal['result']
    raw = (run/'QUALIFICATION.json').read_bytes()
    assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} == result['qualification']
    qualification = json.loads(raw)
    groups = {x['name']:x for x in qualification['analytical_groups']}
    assert len(groups) == 6 and len(qualification['invalid_inputs']) == 3
    assert all(x['status']=='passed' for x in groups.values())
    assert all(x['status']=='refused' for x in qualification['invalid_inputs'])
    a = groups['weighted_hull_vs_pure_minimax']['answer']
    assert F(a['value']) == F(1,2) and list(map(F,a['weights'])) == [F(1,2),F(1,2),F()]
    targets = {'identical_three_controller_catalog':F(-13,50),
               'constant_loss_with_inclusive_call_cost':F(-8,25),
               'interior_worst_prior_and_common_eta':F(-23,20),
               'nondegenerate_exact_root_lottery':F(1,2)}
    for name, target in targets.items():
        answer = groups[name]['answer']
        assert F(answer['lower']) == F(answer['upper']) == target
    a = groups['interior_worst_prior_and_common_eta']['answer']['worst_prior']
    assert F(a['theta']) == F(1,2) and F(a['eta']) == F(43,5)
    a = groups['irrational_joint_global_optimum']['answer']
    lower, upper = F(a['lower']), F(a['upper'])
    # V = 2 - 2 sqrt(2). Squaring positive rationals directly proves
    # lower <= V <= upper, without the optimizer's quadratic-root helper.
    left, right = (2-lower)/2, (2-upper)/2
    assert left >= 0 and left*left >= 2
    assert right <= 0 or right*right <= 2
    assert upper-lower == F(a['gap']) <= F(1,10**18)
    assert any(x['kind']=='quadratic_root' for x in a['candidates'])
    for name in ('nondegenerate_exact_root_lottery','irrational_joint_global_optimum'):
        q = groups[name]['Q48']
        assert 0 <= F(q['probability_error']) <= F(1,1<<49)
        assert sum(map(F,q['weights']),F()) == 1 and min(map(F,q['weights'])) >= 0
        assert F(q['worst_prior']['value']) >= F(groups[name]['answer']['lower'])-F(q['uniform_J_error_bound'])

    input_path = source.parent.parent/'math/joint_law_history_v2/ROOT_POLICY_CATALOG.private.json'
    raw = input_path.read_bytes()
    assert len(raw)==86547 and hashlib.sha256(raw).hexdigest()==freeze['input_catalog']['sha256']
    document = json.loads(raw)
    checked = []
    def transformed(pmf, eta):
        return sum((r-F(n,100)-5*max(-r-eta,F()))*p for (r,n),p in pmf.items())-eta/4
    for row in result['profiles']:
        root = row['profile_node']
        source_rows = [x for x in document['policies'] if x['profile_node']==root]
        assert len(source_rows)==3
        catalog = [[{(F(r),n):F(p) for r,n,p in law}
                    for law in x['component_PMFS_including_prefix_calls']] for x in source_rows]
        assert catalog[0]==catalog[1]==catalog[2]
        assert all(sum(pmf.values(),F())==1 and min(pmf.values())>0 for pair in catalog for pmf in pair)
        answer = row['answer'];w=answer['worst_prior']
        assert answer['distribution_degeneracy_proved'] and answer['root_lottery_search_skipped']
        assert answer['stats']=={'exact_tail_CVaR_evaluations':1,'fixed_policy_worst_prior_solves':1}
        assert list(map(F,answer['weights']))==[F(1),F(),F()]
        eta,theta,V=F(w['eta']),F(w['theta']),F(answer['lower'])
        assert F(answer['upper'])==V and F(answer['gap'])==0 and 0<=theta<=1
        pmfs=catalog[0]
        assert min(transformed(pmf,eta) for pmf in pmfs)==V
        knots={-r for pmf in pmfs for r,n in pmf}
        dual_values=[theta*transformed(pmfs[0],t)+(1-theta)*transformed(pmfs[1],t) for t in knots]
        assert max(dual_values)==V
        combined={}
        for pmf,weight in zip(pmfs,(theta,1-theta)):
            for atom,p in pmf.items():combined[atom]=combined.get(atom,F())+weight*p
        combined={atom:p for atom,p in combined.items() if p}
        assert sum(combined.values(),F())==1
        # This independent CVaR implementation minimizes over support knots,
        # whereas risk_core fills the upper tail by probability mass.
        cvar=min(t+20*sum(p*max(-r-t,F()) for (r,n),p in combined.items())
                 for t in {-r for r,n in combined})
        mean=sum(r*p for (r,n),p in combined.items())
        calls=sum(n*p for (r,n),p in combined.items())
        assert mean-cvar/4-calls/100==V
        assert {k:F(v) for k,v in w['metrics'].items()}=={
            'mean':mean,'calls':calls,'CVaR':cvar,'J':V}
        checked.append({'profile_node':root,'prior':str(theta),'value':str(V),
                        'value_display':float(V),'complete_catalog_PMF_equality':True,
                        'independent_primal_dual_and_CVaR_identity':True,
                        'actual_q_search_skipped':True})
    events=[json.loads(line) for line in (run/'events.jsonl').read_text().splitlines()]
    assert [e['sequence'] for e in events]==list(range(len(events)))
    assert len(events)==terminal['events_returned']
    assert len([e for e in events if e['body'].get('kind')=='fixed_policy_complete'])==2
    receipt={'schema':'two-law-risk-independent-saved-audit-v1','status':'passed',
             'source_files_verified':6,'analytical_groups_checked':6,'negative_inputs_checked':3,
             'irrational_global_interval_verified_by_exact_squaring':True,
             'irrational_gap':str(upper-lower),'actual_profiles':checked,
             'events_verified':len(events),'new_optimizer_calls':0,'new_graph_DP_calls':0,
             'new_model_calls':0,'new_native_calls':0,'new_random_draws':0,
             'independent_actual_CVaR_verifications':2,
             'CPU_seconds_preterminal':time.process_time()-start_cpu,
             'wall_seconds_preterminal':time.perf_counter()-start_wall}
    out=Path('/tmp/wsp-two-law-risk-7b12-v1/INDEPENDENT_AUDIT.json')
    with out.open('x') as stream:json.dump(receipt,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps({k:v for k,v in receipt.items() if k!='actual_profiles'},sort_keys=True))


if __name__=='__main__':
    main()
