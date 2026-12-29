"""Offline replay of the published HIA and budget-owner evidence. Python >= 3.11."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import base64,itertools,json,lzma,os,sys
MANIFESTS={
    "HELPER_PUBLICATION_MANIFEST.json": "798a8ca12e6bd734ae0e1956164b6f5a84bab8f5116c347963676a01f50a1adc",
    "PROVIDER_PUBLICATION_MANIFEST.json": "561cc84237c38ae0b6e8ea43fc11fe343ca22b22a7ce90905e5cf80ef964ac00",
    "BUDGET_PUBLICATION_MANIFEST.json": "fb169b1d458181175489ec1d86e3835a3c04238ec5cab9c6337d0ee404748907"
}
UMAX=2**32-1
ELF='e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d'
U28='5dfa4357d5521790e47c00e32407e5309eb74708'
U29='a8119162d689c9b5ee950ff85bad29226a501c78'
def check(q,msg):
    if not q:raise ValueError(msg)
def sha(b):return sha256(b).hexdigest()
def blob(p):
    check(p.resolve()==p and p.is_file() and p.stat().st_size<=2<<20,'file')
    return p.read_bytes()
def read(p):return json.loads(blob(p))
def digest(obj):return sha(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def fixed(x):return type(x) is int and 0<=x<=UMAX
def files(root,manifest):
    raw=blob(root/manifest)
    check(sha(raw)==MANIFESTS[manifest],'publication manifest')
    rows=json.loads(raw)['files']
    used=set()
    for r in rows:
        path=Path(r['path'].split(root.name+'/')[-1])
        check(not path.is_absolute() and '..' not in path.parts and path not in used,'manifest path')
        data=blob(root/path)
        check(len(data)==r['bytes'] and sha(data)==r['sha256'],'manifest item')
        used.add(path)
    return len(used)
def remaining(a):
    check(len(a)==5 and all(map(fixed,a)) and a[0]>=sum(a[1:]),'u32 budget or overdraw')
    return a[0]-sum(a[1:])
def measured(root,stage,cases,result):
    p=root/'provider'/stage
    record=lambda k:read(p/(k+'.json'))
    image=record('MEASUREMENT')
    token=record('MEASUREMENT_ARTIFACT')
    context=record('CONTEXT_RESPONSE')
    config=record('CONTEXT_MANIFEST')
    workload=record('WORKLOAD_ARTIFACT_REF')
    proof=record('PROOF_RECEIPTS_SUMMARY')
    receipt=record('EVALUATION_RECEIPT_ARTIFACT')
    status=record('EVALUATE_RESPONSE')
    sample=result[stage+'_measurement']
    expected=root/'actual/chain'/(stage.upper()+'_WORKLOAD.json')
    submitted=read(expected)
    check(submitted==dict(schema='hepta.hia.agent.workload.v1',warmup_iterations=0,repetitions=1,cases=cases),'submitted cases')
    check(sha(blob(expected))==result[stage+'_workload']['sha256']==workload['sha256'] and
          workload==config['workload']==image['workload'],'workload binding')
    check(token==sample['official_artifact']==receipt['measurements']==status['result']['measurements'] and
          sha(blob(p/'MEASUREMENT.json'))==token['sha256']==sample['measurement']['sha256'],'measurement binding')
    check(status['status']==context['status']=='completed' and
          context['result']['context']==image['context']==sample['context']==receipt['context'] and
          context['result']['manifest']['sha256']==sha(blob(p/'CONTEXT_MANIFEST.json')) and
          status['result']['evaluation_receipt']['sha256']==sha(blob(p/'EVALUATION_RECEIPT_ARTIFACT.json')),'context')
    check(all(receipt[k] is True for k in ('planned_workload_complete','report_complete','termination_confirmed'))
          and receipt['net_optimization_benefit_proved'] is False and receipt['adopted'] is False,'scope')
    check([r['claim'] for r in proof]==['core_admission','behavior_equivalence','encoding_check','lowering_refinement']
          and all(r['status']=='proved' for r in proof),'reported gates')
    check(image['planned_cases']==len(cases)==len(image['observations']) and image['planned_workload_complete'] is True,
          'count')
    observed={}
    for arm in ('baseline','candidate'):
        run=image['native_runs'][arm]['normal']
        report=run['report']
        check(run['returncode']==0 and run['status']=='returned' and run['termination_confirmed'] is True
              and run['started'] is True and report['complete'] is True,'native status')
        check(image[arm+'_artifact']==receipt[arm+'_artifact'] and
              image[arm+'_artifact']['sha256']==report['artifact_sha256']==ELF,'ELF')
        check(report['warmup']==0 and report['repetitions']==1 and
              all(report[k]==len(cases) for k in ('completed_cases','planned_cases','measured_calls')),'calls')
        actual=[]
        for i,(inp,row,trace) in enumerate(zip(cases,report['observations'],image['observations'],strict=True)):
            check(trace['index']==i and inp['function']==trace['function']=='remaining' and
                  inp['arguments']==trace['arguments'],'trace inputs')
            n=remaining(inp['arguments'])
            check(row==trace[arm+'_native'] and row['mismatch'] is False,'observation')
            for z in (row,inp['expected'],trace[arm+'_vm'],trace[arm+'_vm']['ledger']):
                check(z['status']=='returned' and z['values']==[n] and fixed(z['values'][0]),'return')
            actual.append(row['values'][0])
        check(result[stage+'_values'][arm]==actual,'measurement summary')
        observed[arm]=actual
    return observed
def carry(root):
    count=files(root,'HELPER_PUBLICATION_MANIFEST.json')+files(root,'PROVIDER_PUBLICATION_MANIFEST.json')
    check(count==63,'U28 coverage')
    source=read(root/'SOURCE_FREEZE.json')
    get=lambda file:read(root/'actual/chain'/(file+'.json'))
    verify=get('CHAIN_RESULT')
    inp=get('EARLY_PLAN')
    by=get('DERIVATION')
    check(sha(blob(root/'SOURCE_FREEZE.json'))=='6d94b9da1a98bca1577e5a8ea49c7b7ba53157f85bf31c7a4a486e4d58e7c752','source')
    check(source['preselected_carry_lane']==verify['carry_lane']==by['carry_lane']=='baseline'
          and source['native_artifact_sha256']==ELF==verify['elf_sha256'],'contract')
    for k,h in source['fixed_inputs'].items():
        check(sha(blob(root/'inputs'/k))==h,'inputs')
    plans=read(root/'inputs/HIA_CASE_MAP.json')
    cases=read(root/'inputs/HIA_WORKLOAD.json')['cases']
    check(len(cases)==100 and plans==inp['plans'] and len(plans)==20 and by['actual_returned_values_used'] is True,'plans')
    early=measured(root,'early',cases[::5],verify)
    check(early['candidate']==by['candidate_early_returns'],'candidate carry')
    records=[]
    late=[]
    for i,x in enumerate(plans):
        k=(1,12,24,UMAX)[i%4]
        policy=(0,4,32,55,59)[i//4]
        seen=early['baseline'][i]
        check((x['case_start'],x['case_count'],x['policy_index'],x['units'],x['early_returned_carry'])==
              (5*i,5,policy,k,seen) and cases[5*i]['arguments'][0]==k,'case order')
        for slot in range(4):
            source=5*i+slot+1
            cost=cases[source]['arguments'][1:]
            args=[seen,*cost]
            value=remaining(args)
            check(x['late_returned'][slot]==value,'disjoint branch')
            late.append(dict(function='remaining',arguments=args,expected=dict(status='returned',values=[value])))
            records.append(dict(plan_index=i,policy_index=policy,units=k,target=slot,original_case_index=source,
                         actual_early_observation_index=i,actual_early_returned=seen,late_budget_input=seen,
                         late_spend=cost,independently_expected_return=value))
    check(records==by['records'] and late==[c for n,c in enumerate(cases) if n%5],'derivation replay')
    late_result=measured(root,'late',late,verify)
    check(verify['all_passed'] and verify['logical_calls']==100 and verify['observed_native_calls']==200 and
          verify['contingent_late_cases']==80 and verify['training_steps']==0 and
          not verify['natural_output_controller'] and not verify['full_machine_refinement_proved'],'scope')
    return dict(commit=U28,manifest_records=count,policies=5,plans=20,logical_cases=100,native_returns=200,
                vm_observations=200,early_debits=sum(k['units']!=k['early_returned_carry'] for k in plans),
                late_nonzero_debits=sum(sum(r['late_spend'])>0 for r in records),alternate_targets_per_plan=4,
                source_elf_sha256=ELF,verified_records=digest(records),provider_gates_per_stage=4,
                budget_selection_compared=False,full_service_cost_established=False)
AXES={'dense_macs','events','neural_calls','output_bytes'}
def resource(value):
    check(set(value)==AXES and all(type(x) is int and 0<=x<1<<63 for x in value.values()),'cost')
    return value.copy()
def ledger(o):
    run=o['run']
    used={}
    rem=resource(run['initial'])
    states={}
    entries={r['process_id']:r for r in o['processes']}
    check(len(entries)==len(o['processes']),'duplicate registration')
    for j,e in enumerate(o['events'],1):
        p=e['process_id']
        v=e['payload']
        event=e['kind']
        check(e['run_id']==run['run_id'] and e['sequence']==j,'event order')
        if j==1:
            check(event=='create_run' and p is None and v=={'limits':rem},'run')
            continue
        if event=='register':
            b=entries[p]['binding']
            acts=entries[p]['actions']
            check(b['objective_digest']==run['objective'] and digest(sorted(acts))==b['legal_actions_digest']
                  and len(acts)==len(set(acts))>0,'binding')
            check(p not in states and v['process_id']==p and v['run_id']==run['run_id'] and
                  v['epoch']==v['revision']==0,'registration')
            states[p]=[v.copy(),'active',None]
            continue
        mark,status,op=states[p]
        if event=='admit':
            check(status=='active' and v['operation_id'] not in used and v['action'] in entries[p]['actions'],'admit')
            mark['revision']+=1
            check(mark==v['frontier'],'pending frontier')
            costs=resource(v['cost'])
            rem=resource({k:rem[k]-costs[k] for k in rem})
            key=v['operation_id']
            used[key]=dict(run_id=run['run_id'],operation_id=key,process_id=p,ticket=v,outcome='pending',result_digest=None)
            states[p]=[mark,'pending',key]
        elif event=='restore':
            check(status=='active','inactive restore')
            mark['epoch']+=1
            check(mark==v,'restored frontier')
        elif event=='complete':
            check(status=='pending' and op==v['operation_id'] and v['outcome'] in ('failed','succeeded','stopped'),'terminal')
            mark['state_digest']=v['frontier']['state_digest']
            check(v['frontier']==mark,'completion frontier')
            used[op].update(outcome=v['outcome'],result_digest=mark['state_digest'])
            states[p]=[mark,'active' if v['outcome']=='succeeded' else v['outcome'],None]
        else:raise ValueError('unknown event')
    check(len(used)==len(o['operations'])==run['used_operations']<=run['maximum_operations'] and
          set(entries)==set(states) and rem==resource(run['remaining']),'owner totals')
    check({t['operation_id']:t for t in o['operations']}==used,'ticket outcomes')
    for p,(mark,status,pending) in states.items():
        proc=entries[p]
        check(all(proc[k]==v for k,v in mark.items()) and
              (status,pending)==(proc['status'],proc['pending_operation']),'final frontier')
    return dict(remaining=rem,operations=len(used),outcomes={s:sum(t['outcome']==s for t in used.values())
                for s in ('pending','failed','stopped','succeeded')})
def audit_owner(root):
    count=files(root,'BUDGET_PUBLICATION_MANIFEST.json')
    freeze=root/'BUDGET_SOURCE_FREEZE.json'
    check(count==16 and sha(blob(freeze))=='f5a3a6bd67edb299f5b670fedb423996c71cfd5b2b1103482f2d9e0bc344146d','U29')
    for item in read(freeze)['files']:
        check(sha(blob(root/item['path']))==item['sha256'],'scientific code')
    folder=root/'actual_budget_rog_v1'
    q=folder/'QUALIFICATION.json'
    data=read(q)
    agg=read(folder/'INDEPENDENT_AGGREGATE.json')
    receipt=read(folder/'RUN_RECEIPT.json')
    check(sha(blob(q))==receipt['qualification']['sha256']==agg['qualification']['sha256']
          and receipt['source_freeze_sha256']==sha(blob(freeze)) and receipt['exit_code']==0
          and receipt['timed_out'] is False and receipt['sources_before']==receipt['sources_after'],'qualifier')
    check(all(t['training_steps']==t['actual_model_calls']==0 and t['all_passed'] is True and
              t['source_unchanged'] is True for t in (data,receipt,agg)),'scope')
    outcomes=Counter()
    workers=events=0
    expected=['successful_sequence','failure_and_peer','invalid_and_bindings','replay_and_tamper',
               'zero_cost_limit','crash_after_admit']+[k+'_'+str(i) for k,n in
               (('concurrent_spend',4),('same_process',2),('concurrent_restore',2)) for i in range(n)]
    for name,group,summary in zip(expected,data['cases'],agg['cases'],strict=True):
        check(name==group['name']==summary['name'] and group['passed'] is summary['passed'] is True,'case')
        d=group['details']
        owner=d.get('owner',d)
        result=ledger(owner)
        check(result=={k:summary[k] for k in result},'aggregate')
        outcomes.update(result['outcomes'])
        events+=len(owner['events'])
        if name=='crash_after_admit':
            check(d['injected_exit_code']==23 and result['outcomes']['pending']==1,'pending crash')
        if 'workers' in d:
            ww=d['workers']
            check(len(ww)==len({w['pid'] for w in ww})==2 and sum(w['accepted'] is True for w in ww)==1,'race')
            winner=next(w for w in ww if w['accepted'])['value']
            chosen=[e['payload'] for e in owner['events'] if e['kind'] in ('admit','restore')]
            check(chosen==[winner],'winner binding')
            workers+=len(ww)
    check(outcomes==Counter(succeeded=8,failed=1,stopped=1,pending=3) and workers==16,'owner checks')
    return dict(commit=U29,manifest_records=count,cases=len(expected),events=events,crash_exit=23,
                workers=workers,admissions=sum(outcomes.values()),outcomes=dict(outcomes),
                model_calls=0,balance_checked_after_each_admission=True)
def profiles(cell,protocol):
    # Parameter grid provenance is external to the chain's policy indices.
    check(sha(blob(protocol))=='1fad38504b1de895edc7d44f677744823fd8df6e9249fba4312c4b667deadab4','profiles')
    spec=read(protocol)['qualification']
    grid=list(itertools.product(*(spec[k] for k in ('budget','deadline','price'))))
    cases=[grid[i] for i in (0,4,32,55,59)]
    check(len(grid)==60 and len(set(cases))==5,'policy rows')
    early=cell/'experiments/multimodal_output_portfolio/residual_controller_20261229/PRE_RUN_PROTOCOL.json'
    fresh=cell/'research/hcsn_cell_balanced_integer_20261229/PRE_RUN.json'
    check(sha(blob(early))=='3b500b7edc774485cf5cd5aeba456d1ea94327577c9099332c7ffa0fe18cdd9c'
          and sha(blob(fresh))=='5194dd7d98a90055ed4bd22c90c590791e48f4e8568795a15303df08824b6f5f','old grid')
    a=read(early)['heldout_cartesian']
    b=read(fresh)
    original=list(itertools.product(a['budget'],a['deadline_probability'],a['service_cost']))+[(1.,.35,.15)]
    prior=original+list(itertools.product(b['budget'],b['deadline'],b['cost']))
    receipt=cell/'U32_HIA_RECEIPT.json'
    check(sha(blob(receipt))=='689a24f3874d4266251e7102f40fb6e592d72f229e72d4987e24143d54b4c53c','522 receipt')
    record=read(receipt)
    rows=lzma.decompress(base64.b85decode(record['rows_b85']))
    check(sha(rows)==record['report']['rows_sha256'] and record['report']['ok'] is True and
          record['report']['build']['artifact']['artifact_sha256']==ELF,'522 provenance')
    table=json.loads(rows)
    check(len(set(prior))==85 and len(table)==len(set((r['i'],r['k']) for r in table))==522,'table')
    saved=[]
    for r in table:
        sol=r['solution']
        x=sol['early']
        ys=[[v if i==j else 0 for j in range(4)] for i,v in enumerate(sol['add_target'])]
        check(len(x)==len(ys)==4 and fixed(r['k']) and 0<=r['i']<85,'plan')
        carry=remaining([r['k'],*x])
        for y in ys:remaining([carry,*y])
        saved.append([r['i'],r['k'],[x,*ys]])
    check(sha(json.dumps(saved,separators=(',',':')).encode())==record['report']['plans_sha256'],'plan seal')
    check(not set(grid)&set(prior),'intersection')
    return dict(guard_matches=True,feasible_integer_plans=522,prior_profiles=len(prior),source_profiles=len(grid),
                source_subset=cases,matching_profiles=0,direct_lookup_valid=False)
def run(u,v,cell,protocol):
    return dict(chain=carry(u),shared_owner=audit_owner(v),overlap=profiles(cell,protocol),
                new_workload_runs=0,model_training=False,qualification=False)
if __name__=='__main__':
    os.nice(15)
    print(json.dumps(run(*[Path(x).absolute() for x in sys.argv[1:]]),sort_keys=True,indent=2))
