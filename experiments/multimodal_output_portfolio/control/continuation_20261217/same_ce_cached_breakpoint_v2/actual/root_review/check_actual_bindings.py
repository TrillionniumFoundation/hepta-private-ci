"""Read actual originals and rational summaries; never import/re-execute scientific code."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
R=Path('/workspace/scratch/722d298732ac/.audit_tmp/same_ce_cached_breakpoint_v2')
O=R/'root_actual_review'
checks=[];identities=[];display={}
def check(label,v):
    checks.append({'label':label,'passed':bool(v)})
    if not v:raise AssertionError(label)
def j(path):return json.loads(path.read_text())
def frac(x):return F(int(x[0]),int(x[1]))
def identity(p):
    raw=p.read_bytes()
    return {'name':p.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'computed_git_object':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
def outward(v,upper=False,digits=18):
    scale=10**digits;n=v.numerator*scale
    k=-((-n)//v.denominator) if upper else n//v.denominator
    return ('-' if k<0 else '')+str(abs(k)//scale)+'.'+str(abs(k)%scale).zfill(digits)
inp=j(R/'INPUT.json');run=j(R/'RUN.json');process=j(R/'PROCESS.json')
budget=j(R/'BUDGET.json');term=j(O/'NORMAL_TERMINAL.json');launch=j(O/'LAUNCH_REQUEST.json')
for folder,manifest_name,caps,totalcap in [('actual_local_one','ARTIFACT_MANIFEST.json',inp['output_caps'],4194304),('launcher_run_01','LAUNCHER_MANIFEST.json',budget['parent_output_caps'],2097152)]:
    root=R/folder; manifest=j(root/manifest_name); names={p.name for p in root.iterdir()}
    check(folder+':exact_names',names==set(caps))
    check(folder+':self_boundary',manifest['manifest_excludes_itself'] is True)
    rows=manifest['files'];check(folder+':all_payloads_once',len(rows)==len({x['name'] for x in rows}) and {x['name'] for x in rows}==names-{manifest_name})
    total=0
    for name in sorted(names):
        p=root/name;got=identity(p)
        check(folder+'/'+name+':regular',p.is_file() and not p.is_symlink())
        check(folder+'/'+name+':cap',got['bytes']<=caps[name])
        if name!=manifest_name:
            row=next(x for x in rows if x['name']==name)
            check(folder+'/'+name+':identity',got==row)
            total+=got['bytes']
        identities.append({'namespace':folder,**got})
    check(folder+':total',total==manifest['total_before_manifest'] and sum(x['bytes'] for x in identities if x['namespace']==folder)<=totalcap)
s=R/'actual_local_one';p=R/'launcher_run_01'
res=j(s/'RESULT.json');rec=j(s/'RECEIPT.json');par=j(p/'LAUNCHER_RECEIPT.json');cert=j(s/'CERTIFICATES.json');old=j(s/'old_result.original.json')
check('normal_parent_terminal',term['observed_exit_code']==0 and term['terminal']['exit_code']==0 and json.loads(term['terminal']['output'])=={'child_returncode':0,'parent_exit_code':0,'parent_files':6,'publication_complete':True})
check('prepared_commit','0e0507b38fb2d04a60d9d01c328088b4a2c35aae'==term['prepared_commit']==launch['prepared_commit'])
check('full_launch_request',launch['arguments']==process['arguments'])
check('parent_argv',par['actual_parent_argv']==process['actual_parent_python_argv_required'][5:])
check('child_argv',par['child_argv']==run['child_argv'] and rec['argv']==run['child_argv'][5:])
check('one_parent_one_reaped_child',par['child_processes_created']==1 and par['child_reaped'] and par['cleanup_reaped'] and par['child_returncode']==0 and par['parent_exit_code']==0)
check('no_timeout_or_log_loss',not par['child_wall_timeout'] and not par['cleanup_deadline_reached'] and par['logs_complete'] and par['log_overflow'] is None and all(par['log_EOF'].values()))
check('full_science_names',par['child_artifacts']['complete20'] and par['child_artifacts']['files']==20 and par['child_artifacts']['bytes']==sum(x['bytes'] for x in identities if x['namespace']=='actual_local_one'))
check('normal_successful_menu',res['status']==rec['status']=='BOUNDED_CACHED_BREAKPOINT_MENU_COMPLETE' and res['menu_complete'] and res['bounds_complete'] and rec['exit_code']==0)
check('actual_limits',rec['environment']['AS']==[268435456]*2 and rec['environment']['CPU']==[160,161] and len(rec['environment']['affinity'])==1 and rec['environment']['nice']>=15)
check('no_group_or_adoption_claim',not rec['cgroup_hard_limit_claim'] and not par['cgroup_claim'] and not res['production_adopted'] and res['new_model_policy_or_weights'] is None and not res['shared_NN_optimum_computed'])
check('original_source_bytes',(s/'source.original.py').read_bytes()==(R/'cached_breakpoint.py').read_bytes() and (s/'input.original.json').read_bytes()==(R/'INPUT.json').read_bytes())
counter=rec['counters'];records=[json.loads(x) for x in (s/'SEARCH.jsonl').read_text().splitlines()];queries=[x for x in records if 'complete_dual_and_extreme_occupancy' in x];statuses=[x for x in records if x.get('stage')=='root_complete']
check('32_saved_queries',len(queries)==counter['dp_calls']==32 and [x['call_id'] for x in queries]==list(range(1,33)))
check('all16_statuses',len(statuses)==16 and len(records)==49)
check('zero_new_exp_5_logs',counter['exp_calls']==0 and counter['log_calls']==res['log_calls_returned']==5 and counter['interval_work']=={'exp_squares':0,'exp_terms':0,'log_terms':480})
center=F(j(s/'ADMISSION.json')['center_q32_raw'],1<<32)
for domain,roots in cert['roots'].items():
    check(domain+':eight_closed',len(roots)==8 and [x['context'] for x in roots]==list(range(8)) and all(x['status']=='RATIONAL_LOWER_LP_CLOSED' for x in roots))
    check(domain+':query_counts',sum(x['new_queries_entered'] for x in roots)==sum(x['new_queries_verified_and_saved'] for x in roots)==sum(x['domain']==domain for x in queries))
    for root in roots:
        tag=domain+':'+str(root['context'])
        check(tag+':reported_primal_dual_identity',frac(root['feasible']['cost_interval'][0])==frac(root['best_dual']['value']))
        check(tag+':recorded_floor_signs',all(frac(x)>=0 for x in root['feasible']['floor_residuals']))
    low=sum((frac(x['best_dual']['value']) for x in roots),F(0))/8
    high=sum((frac(x['feasible']['cost_interval'][1]) for x in roots),F(0))/8
    costs=res['cost_bounds'][domain];ce=res['CE_bounds'][domain]
    check(domain+':average_once',low==frac(costs['lower']) and high==frac(costs['upper']) and high-low==frac(costs['width']) and 0<low<=high)
    check(domain+':CE_endpoints_from_saved_log',frac(ce['lower'])==center-frac(ce['upper_log_interval'][1]) and frac(ce['upper'])==center-frac(ce['lower_log_interval'][0]))
    check(domain+':log_interval_order',all(frac(ce[k][0])<=frac(ce[k][1]) for k in ('lower_log_interval','upper_log_interval')))
    check(domain+':strict_CE_width',frac(ce['upper'])-frac(ce['lower'])==F(217,1<<191) and frac(ce['upper'])-frac(ce['lower'])<F(1,10**54))
    actual_lower=frac(ce['old_actual_NN_interval'][0])
    check(domain+':old_NN_bound_unchanged',actual_lower==frac(old['bounds'][domain]['actual677d_CE_lower']))
    check(domain+':gain_identity',frac(ce['actor_only_Q32_gain_upper'])==frac(ce['upper'])-actual_lower and frac(ce['unquantized_gain_upper'])==frac(ce['actor_only_Q32_gain_upper'])+F(1,1<<32))
    check(domain+':strictly_tighter_than_v1',frac(ce['upper'])<frac(old['bounds'][domain]['same_Q32_CE_upper']))
    display[domain]={'CE_lower_outward':outward(frac(ce['lower'])),'CE_upper_outward':outward(frac(ce['upper']),True),'actor_only_gain_upper_outward':outward(frac(ce['actor_only_Q32_gain_upper']),True),'unquantized_gain_upper_outward':outward(frac(ce['unquantized_gain_upper']),True),'cost_width':costs['width'],'CE_width_exact':'217/2^191','root_query_counts':[x['new_queries_entered'] for x in roots],'root_closure_kinds':[x['closure']['kind'] for x in roots]}
check('feature_vs_public_order',frac(res['CE_bounds']['actor_feature']['upper'])<frac(res['CE_bounds']['public_history']['lower']))
check('all_lower_LPs_reported_closed',res['all_rational_lower_LPs_closed'] and all(x['all_rational_lower_roots_closed'] for x in res['cost_bounds'].values()))
output={'schema':'hepta.cached-breakpoint.root-actual-data-binding.v2','passed':True,'checks':checks,'check_count':len(checks),'identities':identities,'display':display,'source_check_count_is_not_independent_count':counter['checks'],'scope':'Raw originals/normal terminal/resource fields/rational report identities; independent full matrix dual and mixture reader is separately required.','science_reexecuted':False,'new_exp_log_model_DP':0}
(O/'ROOT_ACTUAL_BINDINGS.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
(O/'DISPLAY.json').write_text(json.dumps(display,ensure_ascii=False,indent=2)+'\n')
(O/'ORIGINAL_IDENTITIES.json').write_text(json.dumps(identities,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':True,'checks':len(checks),'science_bytes':sum(x['bytes'] for x in identities if x['namespace']=='actual_local_one'),'parent_bytes':sum(x['bytes'] for x in identities if x['namespace']=='launcher_run_01'),'display':display},ensure_ascii=False))
