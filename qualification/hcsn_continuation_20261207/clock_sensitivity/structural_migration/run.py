"""One zero-fit structural migration of already exposed complete dynamics."""
import argparse
import copy
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from capsule import HERE,ROOT,save,load,sha,write
from codec import load as old_load
from transform import split,merge,geometry_digest
from compare import compare,split_checks,check
from migration_faults import FAULTS,variant

OLD_ANCHOR='40c13a4513bd3d5d4b6fbd956b26cba72b682700278424aa7c0da2c21c1fb8d6'
OLD_REFERENCE='bc2797bcf50dc932ed39353d57a26936775434d4f29535a1f8d644d867a9bedc'


def child(folder,events,output,anchor_path=None):
    anchor_path=folder/'ANCHOR.json' if anchor_path is None else anchor_path
    command=[sys.executable,'-I','-B',str(Path(__file__).with_name('worker.py')),
        '--capsule',str(folder/'capsule'),'--anchor',str(anchor_path),'--anchor-sha',sha(anchor_path),
        '--events',str(events),'--output',str(output)]
    began=time.perf_counter();result=subprocess.run(command,capture_output=True,text=True,timeout=120)
    execution={'command':command,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
        'process_seconds':time.perf_counter()-began}
    write(output.parent/(output.name+'_PROCESS.json'),execution)
    if result.returncode or not (output/'RESULT.json').is_file():raise ArithmeticError('new_process_failed:'+output.name)
    value=json.loads((output/'RESULT.json').read_text())
    if value['pid']==os.getpid():raise ArithmeticError('not_new_os_process')
    if value['status']=='RESTORED' and sha(output/'CONTINUED.npz')!=value['output_sha256']:raise ArithmeticError('output_integrity')
    return value,execution


def seal(folder,contract,models,arrays,stage,parent_anchor,checkpoints):
    contract=copy.deepcopy(contract);contract['models']=models;contract['resume_checkpoints']=checkpoints
    contract['checkpoint_seconds']=models[0]['tick']*models[0]['dt']
    contract['coordinate_identity']={'stage':stage,'recipe':'fixed_zero_twins_mean_fold_v1',
        'parent_anchor_sha256':parent_anchor,'seven_functional_roles_unchanged':True,
        'slow_owner_coordinates':'original public two-payload statistics, not hidden population coordinates',
        'feedback_free_coordinates':2,'head_free_coefficients':104,'optimizer_resume':False}
    anchor=save(folder/'capsule',contract,arrays);write(folder/'ANCHOR.json',anchor)
    return contract,anchor


def costs(values,models):
    rows=[]
    for m in models:
        pre=m['id']+'__';a={n[len(pre):]:v for n,v in values.items() if n.startswith(pre)}
        rows.append({'id':m['id'],'populations':m['populations'],'array_bytes':sum(v.nbytes for v in a.values()),
            'fast_scalars':sum(v.size for n,v in a.items() if n.startswith('fast.')),
            'eligibility_scalars':sum(v.size for n,v in a.items() if n.startswith('eligibility.')),
            'slow_bytes':sum(v.nbytes for n,v in a.items() if n.startswith('slow.')),
            'stored_recurrent_coefficients':a['params.recurrent'].size,'stored_head_coefficients':a['head.weights'].size,
            'free_recurrent_coordinates':2,'free_tied_head_coefficients':104})
    return rows


def run(prepared,output,source_revision):
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    contract,all_arrays,_=old_load(prepared/'capsule',prepared/'ANCHOR.json',OLD_ANCHOR)
    if sha(prepared/'REFERENCE.npz')!=OLD_REFERENCE:raise ValueError('original_reference_changed')
    reference=dict(np.load(prepared/'REFERENCE.npz',allow_pickle=False))
    models=[copy.deepcopy(m) for m in contract['models'] if m['backend'] in ('hcsn','ordinary_linear')]
    prefixes=tuple(m['id']+'__' for m in models)
    original={n:v for n,v in all_arrays.items() if n.startswith(prefixes)}
    if len(models)!=8:raise ValueError('fixed_eight_context_roster')
    for m in models:
        prefix=m['id']+'__';a={n[len(prefix):]:v for n,v in original.items() if n.startswith(prefix)}
        m.update(populations=8,coordinate_stage='base',fixed_geometry_sha256=geometry_digest(a))
    for p in sorted(Path(__file__).parent.glob('*')):
        if p.suffix in ('.py','.md'):contract['source_sha256'][str(p.relative_to(ROOT))]=sha(p)
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_revision':source_revision,
        'source_sha256':contract['source_sha256'],'parent_anchor_sha256':OLD_ANCHOR,'reference_sha256':OLD_REFERENCE,
        'old_dev_population':900101,'old_indices':[0,1,2,3],'new_fits':0,'new_populations':0,
        'old_unknown_recomputed':False,'hcsn_utility_status':'research/HOLD'})
    base_contract,_=seal(output/'base',contract,models,original,'base',OLD_ANCHOR,[1.4,2.])
    split_arrays={};split_models=[];map_rows=[];migration_start=time.perf_counter()
    for m in models:
        prefix=m['id']+'__';a={n[len(prefix):]:v for n,v in original.items() if n.startswith(prefix)}
        new_meta,new=split(m,a);split_models.append(new_meta);split_arrays.update({prefix+n:v for n,v in new.items()})
        map_rows.append(split_checks(m,a,new))
    split_mapping_seconds=time.perf_counter()-migration_start
    split_contract,_=seal(output/'split',contract,split_models,split_arrays,'split',sha(output/'base/ANCHOR.json'),[1.4])
    write(output/'MAP_CHECKS.json',{'rows':map_rows,'split_mapping_and_diagnostic_seconds':split_mapping_seconds,
        'base_storage':costs(original,models),'split_storage':costs(split_arrays,split_models)})
    results={};executions={};comparisons=[]
    for stage in ('base','split'):
        value,execution=child(output/stage,prepared/'EVENTS.npz',output/(stage+'_continued'))
        results[stage]=value;executions[stage]=execution
        if value['status']!='RESTORED':raise ArithmeticError(stage+'_continuation_rejected:'+value['reason'])
        arrays=dict(np.load(output/(stage+'_continued')/'CONTINUED.npz',allow_pickle=False))
        comparison=compare(models,original,reference,arrays,[1.4,2.] if stage=='base' else [1.4],stage)
        comparisons.append(comparison);write(output/(stage+'_COMPARISON.json'),comparison)
    split_final=output/'split_continued'
    ended,ended_arrays,_=load(split_final/'capsule',split_final/'ANCHOR.json',results['split']['final_anchor_sha256'])
    merged_arrays={};merged_models=[];merge_checks=[];migration_start=time.perf_counter()
    for m in ended['models']:
        pre=m['id']+'__';a={n[len(pre):]:v for n,v in ended_arrays.items() if n.startswith(pre)}
        new_meta,new=merge(m,a);merged_models.append(new_meta);merged_arrays.update({pre+n:v for n,v in new.items()})
        for n in new:
            if n.startswith(('slow.','memory.')):merge_checks.append(check(pre+n,new[n],a[n],True))
    merge_seconds=time.perf_counter()-migration_start
    seal(output/'merged',contract,merged_models,merged_arrays,'merged',sha(split_final/'ANCHOR.json'),[2.])
    value,execution=child(output/'merged',prepared/'EVENTS.npz',output/'merged_continued')
    results['merged']=value;executions['merged']=execution
    if value['status']!='RESTORED':raise ArithmeticError('merged_continuation_rejected:'+value['reason'])
    arrays=dict(np.load(output/'merged_continued/CONTINUED.npz',allow_pickle=False))
    comparison=compare(models,original,reference,arrays,[2.],'merged');comparisons.append(comparison)
    write(output/'merged_COMPARISON.json',comparison)
    # Independently re-open the final complete artifact; it cannot fall back to an old parent.
    load(output/'merged_continued/capsule',output/'merged_continued/ANCHOR.json',value['final_anchor_sha256'])
    rejects=[]
    for name in FAULTS:
        folder=output/('fault_'+name);mutation=variant(split_contract,split_arrays,folder,name)
        value,execution=child(folder,prepared/'EVENTS.npz',output/('rejected_'+name))
        valid=value['status']=='REJECTED' and value['reason']==mutation['expected_reason'] and value['state_steps']==value['kernel_attempts']==0
        rejects.append({**mutation,'worker':value,'process_seconds':execution['process_seconds'],'rejected_before_step':valid})
        write(output/'REJECTIONS.json',rejects)
        if not valid:raise ArithmeticError('semantic_fault_not_rejected:'+name)
    for name,folder,anchor,reason in (
        ('old_anchor',output/'split',prepared/'ANCHOR.json','coordinate_anchor_schema'),
        ('split_anchor_on_merge',output/'merged',output/'split/ANCHOR.json','qualification_identity_changed:coordinates')):
        value,execution=child(folder,prepared/'EVENTS.npz',output/('rejected_'+name),anchor)
        valid=value['status']=='REJECTED' and value['state_steps']==value['kernel_attempts']==0 and (
            value['reason']==reason or name=='split_anchor_on_merge' and value['reason'].startswith('qualification_identity_changed:'))
        rejects.append({'name':name,'worker':value,'process_seconds':execution['process_seconds'],'rejected_before_step':valid})
        write(output/'REJECTIONS.json',rejects)
        if not valid:raise ArithmeticError('old_coordinate_anchor_accepted:'+name)
    pids=[r['pid'] for r in results.values()]+[r['worker']['pid'] for r in rejects]
    if len(set(pids))!=len(pids):raise ArithmeticError('new_process_identity_reused')
    timing=[]
    for backend in ('hcsn','ordinary_linear'):
        selected=lambda stage:[r for r in results[stage]['rows'] if '__'+backend+'__' in r['id']]
        base_first=sum(r['segments'][0]['kernel_seconds'] for r in selected('base'))
        base_second=sum(r['segments'][1]['kernel_seconds'] for r in selected('base'))
        first=sum(r['kernel_seconds'] for r in selected('split'));second=sum(r['kernel_seconds'] for r in selected('merged'))
        timing.append({'backend':backend,'base_to_1_4_kernel_seconds':base_first,'split_to_1_4_kernel_seconds':first,
            'base_1_4_to_2_kernel_seconds':base_second,'merged_1_4_to_2_kernel_seconds':second,
            'split_over_base_descriptive_ratio':first/base_first,'merged_over_base_descriptive_ratio':second/base_second,
            'single_execution_per_stage_no_speed_confidence_claim':True})
    result={'schema':'hepta.restricted-structural-migration.v1','source_revision':source_revision,
        'source_pins':len(contract['source_sha256']),'contexts':8,'new_fits':0,'new_populations':0,
        'state_steps':sum(v['state_steps'] for v in results.values()),'kernel_calls':sum(v['kernel_calls'] for v in results.values()),
        'kernel_attempts':sum(v['kernel_attempts'] for v in results.values()),'stages':results,'timing':timing,
        'process_seconds':{k:v['process_seconds'] for k,v in executions.items()},
        'split_mapping_and_diagnostic_seconds':split_mapping_seconds,'merge_seconds':merge_seconds,
        'merge_protected_checks':merge_checks,'all_comparisons_passed':all(c['all_passed'] for c in comparisons),
        'comparison_count':sum(len(c['comparisons']) for c in comparisons),
        'maximum_absolute_error':max(r['maximum_absolute_error'] for c in comparisons for r in c['comparisons']),
        'all_faults_rejected_before_step':all(r['rejected_before_step'] for r in rejects),'faults':rejects,
        'distinct_new_pids':pids,'parent_pid':os.getpid(),'hcsn_utility_status':'research/HOLD',
        'new_functional_capacity_claimed':False,'structure_task_gain_claimed':False,'rsi_claimed':False,
        'old_six_seed_gate':None,'old_unknown_recomputed':False,'seconds':time.perf_counter()-began}
    write(output/'RESULTS.json',result)
    write(output/'MANIFEST.json',{str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()})
    print(json.dumps({k:result[k] for k in ('contexts','state_steps','kernel_calls','comparison_count',
        'maximum_absolute_error','all_comparisons_passed','all_faults_rejected_before_step','hcsn_utility_status','seconds')}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('prepared','output'):parser.add_argument('--'+n,required=True,type=Path)
    parser.add_argument('--source-revision',required=True);a=parser.parse_args();run(a.prepared,a.output,a.source_revision)
