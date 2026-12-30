"""Audit original completed records; do not import or rerun the qualification."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
checks = Counter()


def need(kind, ok, note=''):
    checks[kind] += 1
    if not ok:
        raise AssertionError(kind+': '+note)


def load(name):
    return json.loads((ROOT/name).read_bytes())


def identity(path):
    b = path.read_bytes()
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def fraction(value):
    x = F(int(value['numerator']),int(value['denominator']))
    need('fraction.canonical', str(x.numerator) == value['numerator']
         and str(x.denominator) == value['denominator'])
    return x


def cleanup(progress, maxima):
    pending = sum(a < b for a,b in zip(progress,maxima))
    return pending+int(pending>0)+1


def holding(problem, progress):
    if not problem['holding']:
        return 0
    rho, result = F(problem['rho']),0
    for i,maximum in enumerate(problem['maxima']):
        for position in range(progress[i],maximum):
            x = rho*(2+3*i+position)
            result += (x.numerator+x.denominator-1)//x.denominator+1
    return result


def audit_reported_path(problem, actions, stored, label):
    """Revalue only the already recorded path, without searching alternatives."""
    maxima, horizon = problem['maxima'],problem['horizon']
    d, rho = len(maxima),F(problem['rho'])
    progress, fees, balance, used = [0]*d,[],problem['budget'],1
    need('path.horizon',len(actions)==horizon,label)
    need('path.quota_declaration',problem['maximum_operations']==1+horizon+d+2+problem['quota_slack'],label)
    for t,action in enumerate(actions):
        need('path.action_range',type(action) is int and 0<=action<=d,label)
        fee = 1+holding(problem,progress)
        if action != d:
            need('path.legal_stage',progress[action]<maxima[action],label)
            price = 2+3*action+progress[action]
            need('path.resource',price<=balance,label)
            balance -= price
            fee += price
            progress[action] += 1
        used += 1+int(action!=d)
        need('path.cleanup_reserved',problem['maximum_operations']-used
             >= horizon-t-1+cleanup(progress,maxima),label)
        fees.append(F(fee,100))
    terminal = -F(cleanup(progress,maxima)+sum(20+5*i for i,(p,m) in enumerate(zip(progress,maxima)) if p<m),100)
    value = terminal
    for fee in reversed(fees):
        value = (value-fee)/(1+rho)
    need('path.exact_recorded_value',value==stored,label)
    return dict(progress=progress,fees=fees,terminal=terminal,value=value)


def polynomial(maxima):
    result = [1]
    for maximum in maxima:
        following = [0]*(len(result)+maximum)
        for i,value in enumerate(result):
            for j in range(maximum+1):
                following[i+j] += value
        result = following
    return result


def run():
    q,receipt = load('QUALIFICATION.json'),load('RUN_RECEIPT.json')
    rows = q['cases']
    need('source.qualification',identity(ROOT/'QUALIFICATION.json')==dict(bytes=55534,
        sha256='1ecc01540e2ccd437fb16ea8b87b4c95cab2d26945673f289fd516c540edb96e'))
    need('records.exact_count',len(rows)==51 and len({r['case'] for r in rows})==51
         and q['expected_cases']==51 and q['exact_positive_comparisons']==48)
    partial = [json.loads(line) for line in (ROOT/'CASES.partial.jsonl').read_bytes().splitlines()]
    need('records.persisted_partial_equal',partial==rows and receipt['partial_record_count']==51
         and receipt['partial_equals_final'] and receipt['partial_read_error'] is None)
    profiles = [([2,1],0),([1,2],2),([1,1,1],0),([2,1,1],2)]
    expected_names=[]
    for i,(maxima,slack) in enumerate(profiles):
        for horizon in (3,5):
            for rho in ('1/10','1/2'):
                for label in ('zero','partial','full'):
                    expected_names.append(f'p{i}-h{horizon}-rho{rho}-{label}')
    need('records.predeclared_order',[r['case'] for r in rows[:48]]==expected_names)
    for row in rows[:48]:
        p = row['problem'];d=len(p['maxima'])
        need('records.valid_profile',p['holding'] and p['lambda_value']==0 and p['scale']==100)
        original,reduced=fraction(row['exact_original_value']),fraction(row['exact_reduced_value'])
        need('records.exact_equality',original==reduced and row['passed'],row['case'])
        audit_reported_path(p,row['original_best_path'],original,row['case']+'/original')
        trace=audit_reported_path(p,row['reduced_best_path'],reduced,row['case']+'/reduced')
        actions=row['reduced_best_path'];stop=actions.index(d) if d in actions else len(actions)
        need('tail.no_service_after_wait',all(a==d for a in actions[stop:]),row['case'])
        n=p['horizon']-stop;rho=F(p['rho']);fee=F(1+holding(p,trace['progress']),100)
        discount=(1+rho)**(-n)
        closed=trace['terminal']*discount-fee*(1-discount)/rho
        value=trace['terminal']
        for _ in range(n):
            value=(value-fee)/(1+rho)
        need('tail.selected_closed_equals_recurrence',closed==value,row['case'])
        for price in reversed(trace['fees'][:stop]):
            closed=(closed-price)/(1+rho)
        need('tail.stop_has_no_extra_discount',closed==reduced,row['case'])
        need('records.exhaustion_totals',row['enumerated_strings']==(d+1)**p['horizon']
             and row['feasible_paths']+sum(row['rejection_counts'].values())==row['enumerated_strings'])
        need('records.original_tail_gate',not row['some_original_optimal_path_has_inversion']
             and row['exact_closed_tail_matches_iterated_value'])
    need('records.aggregate_strings',sum(r['enumerated_strings'] for r in rows[:48])==q['enumerated_action_strings']==16296)
    need('records.aggregate_feasible',sum(r['feasible_paths'] for r in rows[:48])==q['feasible_paths']==1484)
    counter,capacity,tail = rows[-3:]
    need('counter.case',counter['case']=='holding_condition_cannot_be_removed'
         and not counter['problem']['holding'] and counter['passed'])
    a,b=fraction(counter['exact_original_value']),fraction(counter['exact_reduced_value'])
    need('counter.strict_difference',a==-F(3,200) and b==-F(1,50) and a>b)
    need('counter.paths',counter['original_best_path']==[1,0] and counter['reduced_best_path']==[0,1])
    audit_reported_path(counter['problem'],counter['original_best_path'],a,'counter/original')
    audit_reported_path(counter['problem'],counter['reduced_best_path'],b,'counter/reduced')
    widths=polynomial((32,2,2,8))[:37]
    edge_total=0
    for i in range(4):
        maximum=[32,2,2,8];maximum[i]-=1
        edge_total+=sum(polynomial(maximum)[:36])
    derived=dict(states=sum(widths),layers=37,max_width=max(widths),service_edges=edge_total,
        tail_macros=sum(widths[:-1]),scalar_tail_steps_naive=sum((36-i)*count for i,count in enumerate(widths)))
    derived['total_edges']=derived['service_edges']+derived['tail_macros']
    need('capacity.coefficient_identity',capacity['observed']==capacity['expected']==derived
         and capacity['layer_widths']==widths and capacity['passed'])
    need('capacity.no_unproved_claim',not capacity['physical_budget_filter_applied']
         and not capacity['native_format_compatibility_claim'] and not capacity['native_work_gate_claim'])
    need('tail.reported_reachable_coverage',tail['passed'] and tail['compared_reachable_tail_states']==186
         ==sum(r['reduced_states'] for r in rows[:48]))
    need('source.unchanged',receipt['source_before']==receipt['source_after'] and receipt['source_unchanged']
         and q['source_unchanged'])
    source=Path('/tmp/ndu-ca8ebade3ce1-root/progress_tail_candidate_v1/source')
    packet=Path('/tmp/ca8ebade3ce1-natural-new-source/progress_tail_transport_v1')
    for name,declared in receipt['source_before'].items():
        local=source/name
        if not local.exists():
            local=packet/name
        need('source.exact_packet',identity(local)==declared,name)
    for name,value in q['source_sha256'].items():
        need('source.science_identity',receipt['source_before'][name]['sha256']==value,name)
    need('source.packet_count',len(receipt['source_before'])==11)
    need('source.run_freeze',identity(packet/'RUN_FREEZE.json')==receipt['run_freeze_identity'])
    need('source.transport',identity(packet/'TRANSPORT_DRIVER.py')==receipt['transport_driver'])
    supervision=load('SUPERVISOR_RECEIPT.json')
    need('resource.cpu_as',q['resources']['affinity']==receipt['affinity']==supervision['affinity']==[0]
         and q['resources']['per_process_rlimit_as']==receipt['per_process_rlimit_as']
         ==supervision['per_process_rlimit_as']==[134217728,134217728])
    need('resource.deadline',q['resources']['internal_boundary_seconds']==15
         and q['elapsed_seconds']<15 and q['within_internal_boundary']
         and supervision['scientific_deadline_seconds']==25 and supervision['scientific_seconds']<25)
    need('resource.tree_quiescence',supervision['subreaper_readback'] and supervision['complete_tree_quiescent']
         and supervision['cleanup']['complete'] and not supervision['leader_left_descendants']
         and receipt['artifacts_collected_after_confirmed_process_tree_quiescence'])
    need('resource.one_success',receipt['scientific_exit_code']==supervision['scientific_exit_code']==0
         and not receipt['scientific_timeout'] and not receipt['scientific_reexecution'])
    status=load('H_AUTHORITATIVE_STATUS_READBACK.json');final=load('FINAL_EXECUTION_RECEIPT.json')
    need('resource.authoritative',status['job_id']==final['job_id']=='1a2c2bdc264-49c7-183ae'
         and status['state']==final['state']=='succeeded' and status['exit_code']==final['exit_code']==0
         and status['output_complete'] and status['output_durable'] and not status['timed_out'])
    need('resource.times_distinct',final['scientific_seconds']==receipt['scientific_seconds']
         ==supervision['scientific_seconds'] and final['driver_through_archive_seconds']>=receipt['scientific_seconds'])
    plan,evaluate=load('PLAN_STDOUT.json'),load('EVALUATE_STDOUT.json')
    candidate=plan['error']['details']['evaluation']['candidates']
    need('route.real_plan_rejection',plan['ok'] is False and plan['error']['code']=='NO_READY_ACCOUNT'
         and len(candidate)==1 and candidate[0]['account']=='tomas'
         and candidate[0]['blockers']==['ACCOUNT_OR_REQUEST_BUSY'])
    observations=evaluate['result']['candidates']
    need('route.six_readonly_accounts',evaluate['ok'] and len(observations)==6
         and {(x['provider'],x['account']) for x in observations}
         =={(p,a) for p in ('colab','kaggle') for a in ('qiqian','sunfo','tomas')})
    for row in observations:
        need('route.actual_blocker',not row['ready'] and row['blockers']==
             (['HTTP_ERROR'] if row['provider']=='kaggle' else ['ACCOUNT_OR_REQUEST_BUSY']))
    need('route.no_cloud_execution',final['provider']=='rog' and final['cloud_plan_rejected']
         and not final['cloud_allocated'] and not final['cloud_execution'])
    archive=load('ARCHIVE_READBACK_V1.json');review=load('ARTIFACT_REVIEW.json')
    need('archive.exact_crc',archive['passed'] and archive['crc_passed']
         and archive['archive']==review['public_archive'] and archive['members']==review['public_members'])
    need('archive.exact_counts',len(archive['members'])==19 and review['source_count']==11
         and review['records']==51 and review['scientific_executions']==1 and not review['scientific_rerun'])
    for n,remote in [('QUALIFICATION.json','results/QUALIFICATION.json'),('CASES.partial.jsonl','results/CASES.partial.jsonl'),
                     ('RUN_RECEIPT.json','RUN_RECEIPT.json'),('SUPERVISOR_RECEIPT.json','SUPERVISOR_RECEIPT.json')]:
        need('archive.local_exact_original',identity(ROOT/n)==archive['members'][remote],n)
    need('claims.scope',q['passed'] and all(row['passed'] for row in rows)
         and q['all_comparisons_exact_fractions'] and q['model_calls']==q['native_calls']==q['training_updates']==0
         and not q['nonzero_lambda_numerical_qualification'] and not q['full_four_modal_controller_qualified']
         and not q['setup_cost_optimality_claim'])
    report=dict(schema='hepta.independent-progress-tail-actual-review.v1',passed=True,
        checks=sum(checks.values()),families=dict(checks),qualification=identity(ROOT/'QUALIFICATION.json'),
        run_receipt=identity(ROOT/'RUN_RECEIPT.json'),authoritative_job=final['job_id'],
        positive_exact_comparisons=48,independently_revalued_reported_paths=98,
        independent_selected_tail_comparisons=48,original_reported_all_reachable_tail_states=186,
        original_enumerated_strings=16296,original_feasible_paths=1484,
        original_exhaustive_search_rerun=False,original_qualification_imported=False,
        counterexample=dict(original='-3/200',reduced='-1/50',strictly_different=True),
        structural_capacity=derived,partial_records_exactly_equal_final=51,
        actual_scientific_seconds=final['scientific_seconds'],driver_through_archive_seconds=final['driver_through_archive_seconds'],
        route=dict(provider='rog',colab_plan='NO_READY_ACCOUNT',readonly_candidates=6,cloud_allocated=False),
        resources=dict(affinity=[0],per_process_address_space_bytes=134217728,
                       internal_boundary_seconds=15,whole_scientific_tree_seconds=25,
                       aggregate_memory_limit_claimed=False),
        boundaries=['Only the lambda=0 exact-rational numerical slice was executed; the nonlinear proof has a separate scope.',
            'The auditor revalues stored selected paths and checks polynomial count identities; it does not rerun the exhaustive scientific search.',
            'The original science reports 186 reachable tail-state comparisons; this audit independently checks the 48 selected suffixes and the published coverage/count consistency.',
            'The no-holding counterexample is retained: WAIT then service strictly beats service then WAIT.',
            'The 2478-state structural graph has no physical-budget filter and does not qualify a native tail-macro format or its work budget.',
            'Four complete service chains still require 44 physical actions; this is not four-output completion within 36 slots.',
            'The transport records per-process address space; no unobserved aggregate 128 MiB memory limit is claimed.',
            'No neural model, native solver, training, cloud allocation/collection/release or full setup-price optimality was established by this run.'],
        independent_scientific_executions=0,independent_model_calls=0,independent_native_calls=0,
        auditor=identity(Path(__file__)))
    target=ROOT/'INDEPENDENT_REVIEW_V1.json'
    with target.open('xb') as handle:
        handle.write((json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps(dict(path=str(target),**identity(target),checks=sum(checks.values())),sort_keys=True))


if __name__=='__main__':
    run()
