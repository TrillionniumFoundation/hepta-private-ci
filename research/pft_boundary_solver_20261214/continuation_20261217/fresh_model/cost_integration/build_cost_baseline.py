"""Local, metadata-only cost reconciliation; no model or remote execution."""
import csv, hashlib, io, json, math
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent
sources={}; checks=[]; metrics=[]; candidates=[]
def load(rel, expected=None, jsonl=False):
    b=(ROOT/rel).read_bytes(); h=hashlib.sha256(b).hexdigest()
    if expected and h!=expected: raise ValueError('SHA mismatch: '+rel)
    sources[rel]={'bytes':len(b),'sha256':h}
    return [json.loads(x) for x in b.decode().splitlines()] if jsonl else json.loads(b)
def check(name, passed):
    checks.append({'check':name,'passed':bool(passed)})
    if not passed: raise ValueError(name)
def near(a,b): return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9)
def put(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def metric(key,label,value,src,pointer,parent=None,kind='measured',note='',unit='seconds'):
    metrics.append(dict(id=key,label_zh=label,value=value,unit=unit,kind=kind,source=src,pointer_or_formula=pointer,contained_in=parent,note_zh=note))
paths={
 'old':'pft-original-fit-recovery/original_fit/SELECTION_FROZEN.json',
 'oa':'pft-original-fit-recovery/audit/SELECTION_INDEPENDENT_AUDIT.json',
 'oar':'pft-cost-baselines/original_fit_recovery/AUDIT_EXECUTION_RECEIPT.json',
 'stdout':'pft-cost-baselines/ORIGINAL_FIT_STDOUT_COMPLETE.jsonl',
 'n':'pft-newton-target/NEWTON_TRAINING_FROZEN.json',
 'ne':'pft-newton-target/EXECUTION_RECEIPT.json',
 'na':'pft-newton-target/NEWTON_TRAINING_INDEPENDENT_AUDIT.json',
 'nq':'pft-newton-target/QUALIFICATION.json'}
pins={
 'old':'b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8',
 'oa':'c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007',
 'oar':'4b4ec37146db22a622deb87de516e754496f95604cc6aa7c2d3e38812c672af3',
 'stdout':'de3ef98171f81060ec83e8592d5c8e89658fe9960143ed1a626984227ece49c8',
 'n':'72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774',
 'ne':'acb166e7365239194c2caf38ae295f62cfb71b738ab7db2012ec1a9a527f89f8',
 'na':'d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3',
 'nq':'2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21'}
d={k:load(v,pins[k],k=='stdout') for k,v in paths.items()}
old,oa,oar,n,ne,na,nq=(d[k] for k in ['old','oa','oar','n','ne','na','nq'])
terminal=[(i,x['receipt']) for i,x in enumerate(d['stdout']) if x.get('phase')=='scientific_fit_finished']
check('one_original_terminal_receipt',len(terminal)==1)
line,ofr=terminal[0]
check('original_fit_exit0_immutable_and_selection_pinned',ofr['exit']==0 and ofr['source_unchanged'] and ofr['selection_sha256']==pins['old'])
check('original_audit_exit0_passed_and_pinned',oar['exit_code']==0 and oa['passed'] and oar['original_files_unchanged_after_audit'] and oar['selection_sha256']==pins['old'] and oar['audit_sha256']==pins['oa'])
check('Newton_training_receipt_pinned_exit0_unchanged',ne['exit_code']==0 and ne['sources_unchanged'] and ne['prerequisites_unchanged'] and ne['training_seal_sha256']==pins['n'])
check('Newton_independent_audit_passed_and_pinned',na['passed'] and na['candidate_count']==9 and na['training_seal_sha256']==pins['n'])
check('original_B_cost_preserved',n['original_B_search_seconds_preserved']==old['method_search_seconds']['B']==na['original_B_search_seconds_preserved'])
check('Newton_qualification_16_complete',nq['successful'] and nq['tests_run']==16 and nq['failures']==nq['errors']==nq['skipped']==0)
for phase,records,folder in [('original_fit',old['records'],'pft-original-fit-recovery/original_fit'),('Newton_training',n['records'],'pft-newton-target')]:
    for order,r in enumerate(records,1):
        rel=f"{folder}/{r['id']}.json"; report=load(rel,r['report_sha256'])
        check(r['id']+'_report_matches_seal',report=={k:v for k,v in r.items() if k!='report_sha256'})
        f=r['fit']
        candidates.append(dict(phase=phase,execution_order=order,candidate=r['id'],method=r.get('method','N'),rho=r['rho'],beta=r['beta'],converged=r.get('converged',f['converged']),calibration_eligible=r.get('eligible'),candidate_seconds=r.get('candidate_total_seconds',r.get('training_candidate_seconds')),fit_seconds=r.get('fit_seconds',f.get('fit_seconds_excluding_preconditioner')),preconditioner_seconds=f.get('preconditioner_seconds'),diagnostic_seconds=r.get('diagnostic_seconds'),calibration_seconds=r.get('calibration_seconds'),original_CE_fit_evaluations=f.get('global_fit_evaluations'),original_postchecks=r.get('postfit_objective_evaluations',r.get('original_objective_postchecks_consumed')),Newton_core_mixed_calls=f.get('core_oracle_calls'),Newton_training_mixed_plus_postchecks=r.get('all_actual_oracle_calls_so_far'),source=rel,source_sha256=r['report_sha256']))
printed={r['id']:r for r in d['stdout'] if 'candidate_complete' in r}
check('all_18_stdout_candidate_costs_match',len(printed)==18 and all(printed[r['id']]['seconds']==r['candidate_total_seconds'] for r in old['records']))
ag={}
for method in ['B','D','N']:
    rows=[r for r in candidates if r['method']==method]
    a=dict(candidates=len(rows),converged=sum(r['converged'] for r in rows),calibration_eligible=None if method=='N' else sum(r['calibration_eligible'] for r in rows))
    for k in ['candidate_seconds','fit_seconds','preconditioner_seconds','diagnostic_seconds','calibration_seconds']:
        vs=[r[k] for r in rows if r[k] is not None]; a[k]=sum(vs) if vs else None
    a['other_candidate_seconds']=a['candidate_seconds']-sum(a[k] or 0 for k in ['fit_seconds','preconditioner_seconds','diagnostic_seconds','calibration_seconds'])
    expected=n['supplement_training_candidate_seconds'] if method=='N' else old['method_search_seconds'][method]
    check(method+'_candidate_sum',near(a['candidate_seconds'],expected));ag[method]=a
shared=sum(old[k] for k in ['common_feature_seconds','common_statistics_seconds','shared_observation_serialization_seconds'])
for method in ['B','D']:
    check(method+'_shared_attribution',near(old['method_total_with_shared_features_seconds'][method],old['method_search_seconds'][method]+shared))
    metric('old_'+method+'_search','原 '+method+' 九候选搜索',old['method_search_seconds'][method],paths['old'],'/method_search_seconds/'+method,'old_worker')
    metric('old_'+method+'_with_shared','原 '+method+' 含共享归属视图',old['method_total_with_shared_features_seconds'][method],paths['old'],'/method_total_with_shared_features_seconds/'+method,kind='overlapping_attribution',note='B、D 均含同一共享成本，不得直接相加。')
    for k,label in [('fit_seconds','拟合'),('diagnostic_seconds','诊断'),('calibration_seconds','校准'),('other_candidate_seconds','其余')]:
        metric('old_'+method+'_'+k,'原 '+method+' '+label+'合计',ag[method][k],paths['old'],'sum records[method='+method+'] / '+k,'old_'+method+'_search','derived_remainder' if k=='other_candidate_seconds' else 'derived_sum')
for k,label in [('common_feature_seconds','共享特征'),('common_statistics_seconds','共享统计'),('shared_observation_serialization_seconds','共享序列化')]:
    metric('old_'+k,label,old[k],paths['old'],'/'+k,'old_shared')
metric('old_shared','原共享成本（仅计一次）',shared,paths['old'],'feature + statistics + serialization','old_worker','derived_sum')
metric('old_load','原载入与内部资格计时',old['model']['load_hash_qualification_seconds'],paths['old'],'/model/load_hash_qualification_seconds','old_worker',note='模型/config文件哈希在此计时开始前，不能将此值作为全部哈希成本。')
metric('old_control','原数值控制实验',old['control']['total_control_seconds'],paths['old'],'/control/total_control_seconds','old_worker')
known=sum(old['method_search_seconds'].values())+shared+old['model']['load_hash_qualification_seconds']+old['control']['total_control_seconds']
metric('old_worker_remainder','原 worker 未单列余量',old['total_fit_worker_seconds']-known,paths['old'],'worker - B - D - shared - load - control','old_worker','derived_remainder')
metric('old_worker','原 fit 内部 worker',old['total_fit_worker_seconds'],paths['old'],'/total_fit_worker_seconds','old_child')
metric('old_child','原 fit 外层墙钟',ofr['wall_seconds'],paths['stdout'],f'JSONL[{line}]/receipt/wall_seconds',note='已含 fit worker 及所有子项。')
metric('old_child_remainder','原外层减内部余量',ofr['wall_seconds']-old['total_fit_worker_seconds'],paths['stdout'],'receipt.wall_seconds - selection.total_fit_worker_seconds','old_child','derived_remainder')
metric('old_audit_internal','原 selection 审计内部',oa['audit_seconds_separate_from_fit'],paths['oa'],'/audit_seconds_separate_from_fit','old_audit_wrapper')
metric('old_audit_wrapper','原 selection 审计包装计时',oar['wall_seconds'],paths['oar'],'/wall_seconds',note='fit 之后独立工作；内部审计时间已包含。不可自行扩展为含归档传输。')
metric('N_candidates','N 九候选训练',n['supplement_training_candidate_seconds'],paths['n'],'/supplement_training_candidate_seconds','N_worker')
metric('N_shared','N 缓存重构与 parent oracle',n['shared_reconstruction_and_parent_oracle_seconds'],paths['n'],'/shared_reconstruction_and_parent_oracle_seconds','N_worker')
for k,label in [('fit_seconds','求解器 fit'),('preconditioner_seconds','预条件构建'),('other_candidate_seconds','其他候选成本')]:
    metric('N_'+k,'N '+label+'合计',ag['N'][k],paths['n'],'sum records / '+k,'N_candidates','derived_remainder' if k=='other_candidate_seconds' else 'derived_sum')
metric('N_worker_remainder','N worker 未单列余量',n['total_training_supplement_seconds']-n['supplement_training_candidate_seconds']-n['shared_reconstruction_and_parent_oracle_seconds'],paths['n'],'worker - candidates - shared','N_worker','derived_remainder')
metric('N_worker','N 训练内部 worker',n['total_training_supplement_seconds'],paths['n'],'/total_training_supplement_seconds','N_child')
metric('N_child','N 训练子进程墙钟',ne['wall_seconds'],paths['ne'],'/wall_seconds',note=ne['cost_scope'])
metric('N_child_remainder','N 子进程减内部余量',ne['wall_seconds']-n['total_training_supplement_seconds'],paths['ne'],'receipt.wall_seconds - training.total_training_supplement_seconds','N_child','derived_remainder')
metric('N_audit','N 独立训练审计窗口',na['audit_wall_seconds_separate_from_training'],paths['na'],'/audit_wall_seconds_separate_from_training',note=na['audit_wall_scope'])
metric('N_qualification','N 16 项资格内部套件',nq['seconds'],paths['nq'],'/seconds',note='资格开销单列；不是整个进程 wall。')
for prefix,obj,src,fields in [('old_fit',ofr,paths['stdout'],['cpu_user_seconds','cpu_system_seconds','maximum_child_rss_kib']),('N_training',ne,paths['ne'],['cpu_user_seconds','cpu_system_seconds','maximum_child_rss_kib']),('N_audit',na,paths['na'],['audit_process_cpu_user_seconds','audit_process_cpu_system_seconds','audit_process_maximum_rss_kib'])]:
    for k in fields:
        metric(prefix+'_'+k,prefix+' '+k,obj[k],src,k,kind='separate_resource_metric',note='CPU 秒不与 wall 相加；阶段 RSS 峰值不逐项相加。',unit='KiB' if k.endswith('kib') else 'seconds')
mixed={k:sum(r['fit']['oracle_counts'][k] for r in n['records']) for k in ['objective_gradient','hessian_vector','directional_projection','line_difference']}
post=sum(r['original_objective_postchecks_consumed'] for r in n['records'])
actual=sum(r['all_actual_oracle_calls_so_far'] for r in n['records'])
reserved=sum(r['remaining_reserved_installed_objective_postchecks'] for r in n['records'])
check('Newton_actual_mixed_call_reconciliation',sum(mixed.values())+post==actual)
check('Newton_candidate_audit_budget_reconciliation',all(r['fit_plus_audit_plus_reserved_calls']==next(x['all_actual_oracle_calls_so_far']+x['remaining_reserved_installed_objective_postchecks'] for x in n['records'] if x['id']==r['id'])+r['additional_independent_audit_evaluations'] for r in na['candidate_checks']))
tokens=sum(v['input_token_visits'] for v in old['observer_counts'].values())
check('original_observer_shape_count_consistency',all(v['input_token_visits']==v['prompts']*128 and v['prompts']==v['batches']*16 for v in old['observer_counts'].values()))
check('Newton_new_forward_zero',n['new_model_forwards']==na['new_model_forwards']==0)
for m in metrics:check('finite_nonnegative_'+m['id'],isinstance(m['value'],(int,float)) and math.isfinite(m['value']) and m['value']>=-1e-9)
pending=[
 dict(id='Newton_calibration',status='awaiting_actual_terminal_receipt',seconds=None,needed='NEWTON_SELECTION_FROZEN or failure + wrapper receipt; all 9 candidate costs; attempted/completed head rows and loader work',copied_history_not_to_recount='original fit; Newton training; qualification; training audit'),
 dict(id='original_four_arm_final',status='awaiting_actual_terminal_receipt',seconds=None,needed='FINAL_RESULTS + per-example SHA + wrapper; 4 arm counts and actual generation tokens',copied_history_not_to_recount='original fit/search/shared/model/control'),
 dict(id='Newton_two_arm_final',status='awaiting_actual_terminal_receipt',seconds=None,needed='NEWTON_FINAL_RESULTS or failure + per-example SHA + old result SHA + wrapper; completed and attempted work; parent/cross-arm gates',copied_history_not_to_recount='all old, Newton training, calibration, audit and qualification costs'),
 dict(id='wrapper_hashing_and_transfer',status='not_completely_measured',seconds=None,needed='pre/post hashing scopes and overall wrapper; measured deployment/archive/readback if available; no inference from RPC wait'),
 dict(id='earlier_setup_preparation_research',status='outside_restored_stage_baseline',seconds=None,needed='actual separate records before a project end-to-end claim'),
 dict(id='Newton_audit_startup_and_serialization',status='outside_internal_audit_window',seconds=None,needed='outer receipt if available, no rerun'),
 dict(id='qualification_process_overhead',status='outside_internal_suite_timer',seconds=None,needed='outer receipt if available, no rerun')]
byid={m['id']:m for m in metrics}
selected=['old_child','old_audit_wrapper','N_child','N_audit']
partial=sum(byid[k]['value'] for k in selected)
scope_sources=['pft-v5-sources/natural_fit.py','pft-v5-sources/natural_runtime.py','pft-original-fit-recovery/audit/audit_sealed_selection.py','pft-newton-target/natural_newton_training.py','pft-newton-target/ce_newton_reference.py','pft-newton-target/run_training_with_receipt.py','pft-newton-target/audit_newton_training.py']
for rel in scope_sources:
    b=(ROOT/rel).read_bytes(); sources[rel]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for rel,m in sources.items():check('source_unchanged_'+rel,hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==m['sha256'])
baseline=dict(schema='pft.independent-cost-baseline.v1',scope='Historical pre-final-stage snapshot. Local immutable metadata only; no model, cache, test, remote job or Git mutation.',sources=sources,metrics=metrics,candidate_aggregates=ag,candidate_count=len(candidates),original_choice_preserved=old['chosen'],original_B_failed_convergence_cost_retained_seconds=old['method_search_seconds']['B'],original_scientific_observations=old['observer_counts'],scientific_backbone_input_tokens_before_new_stages=tokens,original_loader_probe_tokens_separate=old['model']['canonical_last_readout_parity']['input_token_visits'],Newton_training_new_backbone_tokens=0,oracle_work=dict(B_fit_objective_evaluations=sum(r['fit']['global_fit_evaluations'] for r in old['records'] if r['method']=='B'),B_postfit_objective_evaluations=sum(r['postfit_objective_evaluations'] for r in old['records'] if r['method']=='B'),D_postfit_objective_evaluations=sum(r['postfit_objective_evaluations'] for r in old['records'] if r['method']=='D'),Newton_core_categories=mixed,Newton_core_sum=sum(mixed.values()),Newton_original_CE_training_postchecks=post,Newton_training_mixed_plus_postchecks=actual,Newton_candidate_audit_checks=na['candidate_audit_evaluations'],Newton_shared_parent_audit_checks=na['shared_zero_update_audit_evaluations'],Newton_future_reserved_installed_checks_not_yet_actual=reserved,Newton_candidate_total_including_future_reserved=actual+na['candidate_audit_evaluations']+reserved,caution='Mixed categories are unequal-cost work; future reservations are not actual execution; shared checks are separate.'),covered_disjoint_recorded_windows=dict(metric_ids=selected,sum_seconds=partial,qualification_internal_seconds_separate=nq['seconds'],is_end_to_end_total=False,is_project_elapsed_wall=False,caution='Four separate windows only. Newton audit is an internal partial window. Later stages, setup, prior research, pre/post hashing and transfer not completely covered.'),pending_stages_and_unmeasured_overhead=pending,no_double_count_rules=['Never add an envelope to its components.','Count shared original acquisition/statistics/serialization once.','Preserve every B failure and the first N candidate.','Historical copied fields are references, not new work.','CPU seconds and RSS are separate from wall.','Reserved future work is not actual work.','Transfer bytes and RPC poll waits are not measured execution seconds.','Retain failed elapsed/attempted counts; unknown is null, never zero.'],reconciliation=dict(passed=all(x['passed'] for x in checks),checks=checks),final_quality_and_end_to_end_advantage='not_yet_assessed')
put('COST_BASELINE.json',baseline)
put('PENDING_STAGE_LEDGER.json',dict(schema='pft.pending-cost-stages.v1',stages=pending))
for name,rows in [('COST_BASELINE.csv',metrics),('CANDIDATE_COSTS.csv',candidates)]:
    buf=io.StringIO(newline=''); w=csv.DictWriter(buf,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);(OUT/name).write_text(buf.getvalue())
lines=['# 原拟合与 Newton 训练的独立成本基线','',
 '原 B 九候选搜索成本完整保留为 **701.2246339134872 秒**，D 为 **27.204157505882904 秒**，共享特征、统计和序列化合计 **19.604227519826964 秒**。N 九候选训练为 **3.754110587295145 秒**；它没有包括原特征获取、后续真实 head 校准、最终推理或全部运行开销，不能当作端到端训练时间。','',
 '本轮只读本地恢复原件，核对 SHA、候选合计和计时包含关系。没有载入模型或缓存、运行测试、发远端作业或修改 Git。后续阶段在本快照中仍待真实回执。','',
 '## 主要计时与包含关系','','| 项目 | 秒 | 处理方式 |','|---|---:|---|']
for k in ['old_B_search','old_D_search','old_shared','old_load','old_control','old_worker_remainder','old_worker','old_child','old_audit_internal','old_audit_wrapper','N_candidates','N_shared','N_worker_remainder','N_worker','N_child','N_audit','N_qualification']:
    m=byid[k]; relation=('已包含于 `'+m['contained_in']+'`') if m['contained_in'] else '独立窗口；范围见下文'
    lines.append(f"| {m['label_zh']} | {m['value']:.9f} | {relation} |")
lines += ['','B 含共享归属视图为 720.8288614333142 秒，D 为 46.80838502570987 秒。二者都含同一笔 19.604227519826964 秒，因此不能直接相加。原 fit 外层 756.572633423144 秒已经包含整个 fit worker，不再叠加其 B、D、共享、模型载入或控制成本。','',
 '原 `load_hash_qualification_seconds` 计时在模型和 config 文件 SHA 检查之后开始；0.2201340610627085 秒不能解释为全部哈希开销。候选 JSON 写入及其 SHA 发生在候选总计时结束之后，仍包含于完整 worker/子进程。无法拆分的差额保留为未单列余量，不自行归因为传输或哈希。','',
 'N receipt 的 7.655841812957078 秒涵盖子进程启动、import、训练、报告和封存；wrapper 先决检查、部署、传输另列。N 独立审计的 0.708315356168896 秒从 NumPy import 前到读取、重算与最终 pin 核对；进程启动和输出序列化仍在该窗口外。','',
 '## 全部候选与失败成本','','| 方法 | 候选 | 收敛 | 校准合格 | 候选合计 / 秒 | 拟合 / 秒 | 校准 / 秒 |','|---|---:|---:|---:|---:|---:|---:|']
for m,a in ag.items():
    eligible='尚未校准' if a['calibration_eligible'] is None else a['calibration_eligible']; cal='待回执' if a['calibration_seconds'] is None else f"{a['calibration_seconds']:.9f}"
    lines.append(f"| {m} | {a['candidates']} | {a['converged']} | {eligible} | {a['candidate_seconds']:.9f} | {a['fit_seconds']:.9f} | {cal} |")
lines += ['','原 B 九项没有通过原梯度收敛门，选择回退到 parent，全部失败搜索时间保留。D 选中 `D_rho1e-06_beta16`。N 九项训练收敛并不自动证明校准合格、FP32 安装后同等收敛或最终质量；第一候选的 1.2355445912107825 秒也完整保留。每候选执行顺序、来源 SHA、组件耗时见 [CANDIDATE_COSTS.csv](CANDIDATE_COSTS.csv)。','',
 '## Oracle、token 与其他资源','',
 '原 B 拟合 objective evaluation 为 19818 次，加 postfit 18 次，共 19836 次。N 核心类别为 objective/gradient 50、HVP 85、directional projection 32、line difference 32，合计 199；加原 CE 训练 postcheck 9 为 208。独立候选审计另加 9，为 217 次已发生候选工作。未来安装保留的 9 次只是预算；独立审计共享 parent 1 次另列。不同类别单次代价不同，19836 与 226 不能当作等成本调用次数比。','',
 f'原训练和校准科学 backbone token visits 为 **{tokens}**，原 loader 合成资格探针另为 **32**。N 训练与独立审计新增前向为 0，复用已付费的原训练缓存。后续阶段的真实 token、失败 attempted 计数和 loader 探针待回执补齐。CPU user/system 秒与墙钟分别报告；各阶段 RSS 峰值不相加。','',
 '## 已覆盖窗口与尚缺范围','',
 f'只取不重复记账的原 fit 外层、原 selection 审计包装、N 训练子进程、N 独立审计内部四个窗口，合计 **{partial:.12f} 秒**。这只是已覆盖窗口之和，不是整个项目 elapsed wall 或完整端到端成本。N 16 项资格内部套件 **{nq["seconds"]:.12f} 秒**另列；其进程外开销尚未知。','',
 '| 待补阶段 | 当前值 | 所需证据 |','|---|---|---|']
for p in pending:lines.append(f"| `{p['id']}` | 未知，JSON 为 null | {p['needed']} |")
lines += ['','新 calibration、原四臂和新两臂最终评估会复制历史成本；复制值只作溯源，不算新工作。新阶段须按 wrapper 总窗口、pre/post 哈希、内部 worker、逐臂/逐候选、completed/attempted 对账。归档字节不是传输秒；状态轮询等待不是进程墙钟。失败时保留耗时和尝试计数，未知部分保持 null。','',
 '## 来源与复算','',
 '[COST_BASELINE.json](COST_BASELINE.json) 保存每指标源文件完整 SHA、字节、JSON pointer / 计算式、包含关系和对账结果。[COST_BASELINE.csv](COST_BASELINE.csv) 是完整指标表；[PENDING_STAGE_LEDGER.json](PENDING_STAGE_LEDGER.json) 列出尚未覆盖阶段。主要来源：','',
 '| 原件 | SHA256 |','|---|---|']
for rel in paths.values():lines.append(f"| [{rel}](../{rel}) | `{sources[rel]['sha256']}` |")
lines += ['','本地运行 `python build_cost_baseline.py` 可重复生成这份历史快照。脚本只读 JSON/JSONL 和计时范围源码字节，不执行被读源码。候选 NPZ 本轮没有载入；其物理字节核对引用已完成的独立审计，不把 metadata 对账写成新模型验证。','']
(OUT/'COST_BASELINE.zh-CN.md').write_text('\n'.join(lines))
artifacts={}
for name in ['build_cost_baseline.py','COST_BASELINE.json','COST_BASELINE.csv','CANDIDATE_COSTS.csv','COST_BASELINE.zh-CN.md','PENDING_STAGE_LEDGER.json']:
    b=(OUT/name).read_bytes();artifacts[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
put('ARTIFACT_INDEX.json',dict(schema='pft.cost-baseline-artifact-index.v1',files=artifacts,input_sources_count=len(sources),candidate_count=len(candidates),reconciliation_passed=True))
print(json.dumps(dict(reconciliation_passed=True,candidate_count=len(candidates),sources=len(sources),covered_window_sum_seconds=partial,artifacts=artifacts),ensure_ascii=False,indent=2))
