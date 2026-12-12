#!/usr/bin/env python3
"""Prospective offline SCAN BP comparator: prepare, three fixed fits, readout.

Preparation reconstructs data only. fit/readout require --execute, exact input
lock and dedicated physical resource receipts. No training occurs on import.
"""
import argparse
import dataclasses
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
import types

HERE=Path(__file__).resolve().parent
HELPER_SHA='05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478'
PINS_SHA='24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5'
PROTOCOL_SHA='dd8953dc53522f0ac92f7764b21432b525106094afc5c940e5566ed5da8b41d3'
METHODS=('seq_grad_emb_head','rulegen_mixed_grad_full','rulegen_mixed_sparse19_sal')
INSTANCE='ncc5c260f'
SEALED_SHA='32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a'
PARENT_SHA='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
sys.dont_write_bytecode=True


def need(ok,why):
    if not ok:raise ValueError(why)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def load_guard(path):
    path=Path(path).absolute();raw=path.read_bytes()
    need(digest(raw)==HELPER_SHA,'Exact reviewed source/file guard helper')
    module=types.ModuleType('fixed_weightcode_file_guard');module.__file__=str(path)
    exec(compile(raw,str(path),'exec'),module.__dict__)
    need(module.raw_read(path)==raw,'Stable guard bytes at import')
    return module


def write_atomic(path,value,durable_parent=False):
    path=Path(path);raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    tmp=path.with_name(path.name+'.tmp')
    with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    tmp.replace(path)
    if durable_parent:
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)


def json_record(value):
    """Preserve nonfinite diagnostic scalars explicitly; never alters arrays."""
    if isinstance(value,dict):return {str(k):json_record(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [json_record(v) for v in value]
    if isinstance(value,float) and not math.isfinite(value):return {'nonfinite_scalar':repr(value)}
    if hasattr(value,'item') and type(value).__module__.startswith('numpy'):return json_record(value.item())
    return value


def source_module(path,name,expected):
    path=Path(path);raw=path.read_bytes();need(digest(raw)==expected,'Exact executable module source: '+name)
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__)
    return m


def resources(guard,protocol):
    value=guard.cgroup_snapshot()
    need(value['cpu.max']==protocol['cpu_max'] and value['memory.max']==protocol['memory_max'],
         'Dedicated samehost four-CPU 8 GiB cgroup')
    return value


def import_official(root,protocol,meta):
    source=Path(root)/'source'
    need(not any(n=='weightcode' or n.startswith('weightcode.') for n in sys.modules),'Fresh pinned WeightCode namespace')
    for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[n]='4'
    os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.path.insert(0,str(source))
    import numpy as np
    import torch
    need(np.__version__==protocol['numpy'] and str(torch.__version__)==protocol['torch'],
         'Exact separately prepared Torch/NumPy CPU environment')
    need(sys.version==meta['python'] and sys.version.startswith(protocol['python_prefix']),
         'Same Python build as the approved resource probe')
    need(torch.version.cuda is None and torch.version.hip is None,'CPU-only comparator')
    torch.set_num_threads(4)
    return np,torch


def validate_meta(value,protocol):
    need(value['schema']=='weightcode-scan-bp-meta-resource-precheck-v1'
         and value['policy']==protocol['resource_policy'] and value['source_commit']==protocol['source_commit']
         and value['source_tree']==protocol['source_tree'] and value['source_pins_sha256']==PINS_SHA
         and value['source_guard_helper_sha256']==HELPER_SHA,'Exact pre-numeric resource protocol/source')
    for field in ('numerical_forward_calls','backward_calls','optimizer_steps'):
        need(type(value[field]) is int and value[field]==0,'Resource choice cannot use real numeric training')
    need(value['parent_weights_loaded'] is False and value['scan_labels_loaded'] is False
         and value['test_outputs_accessed'] is False,'Shape-only resource choice')
    need(value['numpy']==protocol['numpy'] and value['torch']==protocol['torch']
         and value['torch_threads']==4 and value['meta_graph_builds']==3
         and value['spec_sha256']=='817c54f5c87ad2fa362c900eb9c8dc4b578e73fd3997ee0655858e478b72b559'
         and value['model_config']=={'vocab_size':17,'seq_len':59,'n_out':7,'pad_id':0,
             'd_model':128,'n_layers':4,'n_heads':4,'d_mlp':512},'Exact shape-only environment/model identity')
    profiles=value['profiles']
    need(set(profiles)=={'experience65_emb_head','rulegen4065_all','fallback256_all'},'Exactly three prospective probes')
    for name,record in profiles.items():
        groups={}
        for row in record['saved_tensors']:
            g=row['storage_group'];n=row['storage_bytes']
            need(type(g) is int and g>=0 and type(n) is int and n>=0,'Resource storage records')
            need(g not in groups or groups[g]==n,'Consistent shared storage extent');groups[g]=n
        total=sum(groups.values());largest=max(groups.values(),default=0)
        need(total==record['saved_unique_storage_bytes'] and largest==record['largest_saved_storage_bytes']
             and len(groups)==record['saved_unique_storage_count']
             and len(record['saved_tensors'])==record['saved_tensor_count']
             and record['model_parameter_bytes']==803975*4,'Recomputed meta storage/count identity')
        expected=total+2*largest+4*record['model_parameter_bytes']+(1<<30)
        need(record['engineering_envelope_bytes']==expected
             and record['headroom_rule_passed'] is (expected<=6<<30),'Unchanged predeclared resource rule')
        need(record['meta_graph_builds']==1 and record['measured_physical_ram_claimed'] is False
             and all(type(record[k]) is int and record[k]==0
                     for k in ('numerical_forward_calls','backward_calls','optimizer_steps')),
             'No numeric work in any resource probe')
    need(profiles['experience65_emb_head']['batch_rows']==65 and profiles['rulegen4065_all']['batch_rows']==4065
         and profiles['fallback256_all']['batch_rows']==256
         and profiles['experience65_emb_head']['trainable_scope']=='embedding_and_head'
         and profiles['rulegen4065_all']['trainable_scope']=='all'
         and profiles['fallback256_all']['trainable_scope']=='all','Exact full and fallback shape probes')
    for method in METHODS:
        current=profiles['experience65_emb_head' if method==METHODS[0] else 'rulegen4065_all']
        selected=('official-fullbatch' if current['headroom_rule_passed'] else
                  'global-token-mean-accum256-v1' if profiles['fallback256_all']['headroom_rule_passed'] else 'resource-unqualified')
        need(value['decisions'][method]['implementation']==selected
             and value['decisions'][method]['choice_before_any_numeric_training_or_check'] is True,
             'Recomputed method implementation decision')
        need(selected!='resource-unqualified','No qualified declared CPU implementation')


def inventory(guard,root,directories,extra=()):
    rows={}
    paths=[]
    for name in directories:paths.extend(sorted((root/name).rglob('*')))
    paths.extend(root/name for name in extra)
    for path in paths:
        need(not path.is_symlink(),'No input/output evidence symlinks')
        if path.is_dir():continue
        raw=guard.raw_read(path);name=str(path.relative_to(root))
        need(name not in rows,'Unique inventory member')
        rows[name]={'bytes':len(raw),'sha256':digest(raw)}
    return rows


def once_reserve(guard,root,name,value):
    """Preserve any reservation after unknown/failure; no retry/reset option."""
    root=Path(root);need(root.resolve(strict=True)==root,'Canonical attempt root')
    parent=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    raw=(json.dumps(value,indent=2,allow_nan=False)+'\n').encode()
    try:
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=parent)
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.fsync(parent)
    finally:os.close(parent)
    need(guard.raw_read(root/name)==raw,'Durable phase reservation readback')
    return {'path':name,'sha256':digest(raw),'file_and_parent_fsync':True,'automatic_retry':False}


def prepare(a):
    """Reconstruct pinned data; loads parameter arrays, calls no model forward."""
    guard=load_guard(a.guard_helper);pins_raw=guard.raw_read(a.pins)
    need(digest(pins_raw)==PINS_SHA,'Fixed source/HF manifest');pins=guard.decode(pins_raw)
    freeze_raw=guard.raw_read(a.code_freeze)
    need(digest(freeze_raw)==a.expected_code_freeze_sha256,'Externally reviewed comparator source freeze')
    freeze=guard.decode(freeze_raw);code_root=a.code_freeze.parent
    need(set(freeze['files'])=={'run_bp.py','bp_kernels.py','PROTOCOL.json','meta_resource_precheck.py'},
         'Complete fixed comparator source inventory')
    code={}
    for name,rec in freeze['files'].items():
        raw=guard.raw_read(code_root/name)
        need(digest(raw)==rec['sha256'] and len(raw)==rec['bytes'],'Exact comparator file: '+name)
        code[name]=raw
    need(code['run_bp.py']==guard.raw_read(Path(__file__).absolute()),'Running exact frozen preparer')
    need(digest(code['PROTOCOL.json'])==PROTOCOL_SHA,'Prospective fixed recipe protocol')
    protocol=guard.decode(code['PROTOCOL.json'])
    meta_raw=guard.raw_read(a.meta_report)
    need(digest(meta_raw)==a.expected_meta_report_sha256,'Independently pinned actual meta result')
    meta=guard.decode(meta_raw);validate_meta(meta,protocol)
    for source in (a.source_root,a.hf_root,a.scan_root,code_root):
        need(not a.out.is_relative_to(source) and not source.is_relative_to(a.out),'Prepared output separate from immutable inputs')
    a.out.mkdir(parents=True,exist_ok=False)
    before=resources(guard,protocol)
    source_rows=guard.verify_source(a.source_root,pins,a.out/'source')
    input_rows={}
    for name,rec in pins['hf_files'].items():
        raw=guard.raw_read(a.hf_root/guard.relative(name))
        need(digest(raw)==rec['sha256'] and len(raw)==rec['bytes'],'Original HF asset: '+name)
        guard.write_new(a.out/'hf'/name,raw);input_rows[str(a.hf_root/name)]=rec
    sums=guard.raw_read(a.hf_root/'SHA256SUMS')
    need(digest(sums)==pins['hf_sha256sums_sha256'],'Original HF checksum manifest')
    guard.write_new(a.out/'hf/SHA256SUMS',sums)
    input_rows[str(a.hf_root/'SHA256SUMS')]={'bytes':len(sums),'sha256':digest(sums)}
    for name,sha in protocol['raw_scan_files'].items():
        raw=guard.raw_read(a.scan_root/guard.relative(name));need(digest(raw)==sha,'All seven fixed SCAN raw files')
        guard.write_new(a.out/'raw_scan'/name,raw);input_rows[str(a.scan_root/name)]={'bytes':len(raw),'sha256':sha}
    for name,raw in code.items():guard.write_new(a.out/'implementation'/name,raw)
    guard.write_new(a.out/'implementation/run_candidate_guard.py',guard.raw_read(a.guard_helper))
    guard.write_new(a.out/'implementation/CODE_FREEZE.json',freeze_raw)
    guard.write_new(a.out/'implementation/REPLAY_INPUT_PINS.json',pins_raw)
    guard.write_new(a.out/'data/META_RESOURCE_RESULT.json',meta_raw)
    np,torch=import_official(a.out,protocol,meta)
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.baselines.fit import scanrefs as R
    instance=load_instance(a.out/'hf/weights/instances'/INSTANCE)
    need(instance.params_sha256==PARENT_SHA and instance.forward_sha256==protocol['forward_sha256'],'Fixed original parent and forward')
    need(dict(S.RAW_SHA256)==protocol['raw_scan_files'] and S.SCAN_COMMIT==protocol['raw_scan_commit'],'Exact official SCAN raw pins')
    splits=S.build_condition_splits(a.out/'raw_scan','addprim_jump');S.check_disjoint(splits)
    keys={'train':'train_content_sha256','V_check':'vcheck_content_sha256','old_check':'oldcheck_content_sha256',
          'V_select':'vselect_content_sha256','old_select':'oldselect_content_sha256'}
    split_records={}
    for name,key in keys.items():
        value=splits.private[name];identity=params_sha256(value)
        need(identity==instance.private[key],'Rebuilt exact private split: '+name)
        path=a.out/'data'/('split_'+name+'.npz');np.savez(path,**value)
        split_records[name]={'canonical_sha256':identity,'rows':len(value['x']),'path':str(path.relative_to(a.out))}
    need(params_sha256(splits.sealed)==SEALED_SHA,'Exact public sealed content identity')
    need(len(splits.private['V_check']['x'])==2569 and len(splits.private['old_check']['x'])==1000,
         'Exact original check extents')
    need(len(splits.sealed['x'])==3568 and int((splits.sealed['part']==S.PART_NEW).sum())==2568,
         'Exact original sealed new/old extents')
    np.savez(a.out/'data/split_sealed.npz',**splits.sealed)
    evidence=instance.evidence
    need(params_sha256(evidence)==instance.private['evidence_content_sha256'],'Exact original 65-row evidence bytes')
    x=np.concatenate([evidence['x_prim'],evidence['x_old']]);y=np.concatenate([evidence['y_prim'],evidence['y_old']])
    need(len(x)==65 and len(evidence['x_prim'])==1 and len(evidence['x_old'])==64,'Exact experience row counts')
    ids=R.command_ids();experience_ids=np.asarray([ids[c] for c in S.decode(x)],dtype=np.int64)
    fit_set=R.rulegen_fit_set('addprim_jump','mixed')
    need(len(fit_set['x'])==4000 and fit_set['record']['streams']=={'prim':[20261106,1320,1],'old':[20261106,1320,2]},
         'Exact original generated recipe and streams')
    generator_labels=R.check_rows_against_official(a.out/'raw_scan/tasks.txt',fit_set['commands'],fit_set['y'])
    np.savez(a.out/'data/RULEGEN_MIXED.npz',x=fit_set['x'],y=fit_set['y'],ids=fit_set['ids'])
    guard.write_json(a.out/'data/RULEGEN_RECORD.json',fit_set['record'])
    guard.write_json(a.out/'data/RULEGEN_COMMANDS.json',fit_set['commands'])
    np.savez(a.out/'data/EXPERIENCE_XY_IDS.npz',x=x,y=y,ids=experience_ids)
    groups={**{k:v['idx'] for k,v in splits.private.items()},
        'sealed_new':splits.sealed['idx'][splits.sealed['part']==S.PART_NEW],
        'sealed_old':splits.sealed['idx'][splits.sealed['part']==S.PART_OLD]}
    fit_records={}
    for method in METHODS:
        generated=method!=METHODS[0]
        fit_x=np.concatenate([fit_set['x'],x]) if generated else x
        fit_y=np.concatenate([fit_set['y'],y]) if generated else y
        fit_ids=np.concatenate([fit_set['ids'],experience_ids]) if generated else experience_ids
        np.savez(a.out/'data'/('FIT_'+method+'.npz'),x=fit_x,y=fit_y,ids=fit_ids)
        overlaps={name:sorted(set(map(int,fit_ids))&set(map(int,split_ids))) for name,split_ids in groups.items()}
        fit_records[method]={'rows':len(fit_x),'xy_content_sha256':params_sha256({'x':fit_x,'y':fit_y}),
            'fit_ids':fit_ids.tolist(),'unique_fit_ids':len(set(map(int,fit_ids))),
            'overlap_counts':{k:len(v) for k,v in overlaps.items()},'overlap_ids':overlaps,
            'implementation':meta['decisions'][method]['implementation']}
    guard.write_json(a.out/'data/FIT_RECORDS.json',fit_records)
    preparation={'schema':'weightcode-scan-offline-input-reconstruction-v2','split_records':split_records,
        'sealed_content_sha256':SEALED_SHA,'sealed_rows':{'new':2568,'old':1000},'fit_records':fit_records,
        'generated_labels_match_official':generator_labels,'original_parent_params_sha256':PARENT_SHA,
        'resource_decisions':meta['decisions'],'current_active_store_gate_claimed':False,
        'parameter_arrays_read':True,'numerical_forward_calls':0,'backward_calls':0,'optimizer_steps':0,
        'new_hepta80_calls':0,'training_authorized':False,'resource_before':before}
    need(guard.verify_source(a.source_root,pins)==source_rows,'Original source unchanged after reconstruction')
    need(guard.verify_source(a.out/'source',pins)==source_rows,'Copied exact execution source unchanged')
    for path,rec in input_rows.items():
        raw=guard.raw_read(Path(path));need(len(raw)==rec['bytes'] and digest(raw)==rec['sha256'],'Original raw/HF input unchanged')
    need(guard.raw_read(a.meta_report)==meta_raw and guard.raw_read(a.pins)==pins_raw
         and guard.raw_read(a.code_freeze)==freeze_raw,'Preparation controls unchanged')
    for name,raw in code.items():need(guard.raw_read(code_root/name)==raw,'Original comparator source unchanged')
    need(digest(guard.raw_read(a.guard_helper))==HELPER_SHA,'Original guard helper unchanged')
    files=inventory(guard,a.out,('source','hf','raw_scan','data','implementation'))
    lock={'schema':'weightcode-offline-scan-bp-input-lock-v2','protocol_sha256':PROTOCOL_SHA,
        'source_commit':protocol['source_commit'],'source_tree':protocol['source_tree'],
        'code_freeze_sha256':a.expected_code_freeze_sha256,'meta_result_sha256':a.expected_meta_report_sha256,
        'methods':list(METHODS),'files':files,'resource_decisions':meta['decisions'],
        'current_active_store_gate_claimed':False,'numerical_training_started':False,
        'public_benchmark_not_new_blind_samples':True}
    guard.write_json(a.out/'PREPARATION_LOCK.json',lock)
    preparation['input_lock_sha256']=digest(guard.raw_read(a.out/'PREPARATION_LOCK.json'))
    preparation['resource_after']=resources(guard,protocol)
    guard.write_json(a.out/'PREPARATION_RESULT.json',preparation)
    print(json.dumps({'prepared':True,'input_lock_sha256':preparation['input_lock_sha256'],
        'resource_decisions':meta['decisions'],'numeric_forward':0,'backward':0,'optimizer_steps':0,
        'training_authorized':False},indent=2))


def checked_inputs(root,expected):
    guard=load_guard(root/'implementation/run_candidate_guard.py')
    raw=guard.raw_read(root/'PREPARATION_LOCK.json');need(digest(raw)==expected,'Externally pinned exact BP input lock')
    lock=guard.decode(raw);need(lock['schema']=='weightcode-offline-scan-bp-input-lock-v2'
        and lock['methods']==list(METHODS) and lock['protocol_sha256']==PROTOCOL_SHA,'Fixed complete BP input protocol')
    need(inventory(guard,root,('source','hf','raw_scan','data','implementation'))==lock['files'],
         'Complete original comparator input inventory')
    protocol_raw=guard.raw_read(root/'implementation/PROTOCOL.json');need(digest(protocol_raw)==PROTOCOL_SHA,'Fixed prospective protocol')
    need(guard.raw_read(Path(__file__).absolute())==guard.raw_read(root/'implementation/run_bp.py'),
         'Running exact prepared comparator')
    protocol=guard.decode(protocol_raw);meta=guard.decode(guard.raw_read(root/'data/META_RESOURCE_RESULT.json'))
    need(digest(guard.raw_read(root/'data/META_RESOURCE_RESULT.json'))==lock['meta_result_sha256'],'Exact resource report')
    validate_meta(meta,protocol)
    return guard,lock,protocol,meta


def array_file(np,path):
    with np.load(path,allow_pickle=False) as z:return {k:np.ascontiguousarray(z[k]) for k in z.files}


def post_guard(record,root,expected):
    try:
        guard,_,_,_=checked_inputs(root,expected)
        if record.get('reservation'):
            need(digest(guard.raw_read(root/record['reservation']['path']))==record['reservation']['sha256'],
                 'Phase reservation must remain unchanged')
        record['all_frozen_inputs_unchanged']=True
    except BaseException as exc:
        record['execution_complete']=False;record['all_frozen_inputs_unchanged']=False
        record.setdefault('cleanup_failures',[]).append({'step':'input_integrity','type':type(exc).__name__,'message':str(exc)})


def validate_stops(value,protocol,expected):
    """Validate an externally reviewed statement, not a remote scheduler."""
    need(value['schema']=='weightcode-offline-scan-reviewed-external-terminals-v2'
         and value['input_lock_sha256']==expected and value['method_order']==list(METHODS),
         'Exact externally reviewed three-method terminal statement')
    need(value['all_method_processes_authoritatively_observed_stopped'] is True
         and value['reviewed_before_any_sealed_model_forward'] is True
         and set(value['methods'])==set(METHODS),'All methods stopped before any sealed readout')
    jobs=set();receipt_paths=set()
    for method in METHODS:
        row=value['methods'][method]
        need(row['status'] in ('succeeded','failed','timed_out','killed')
             and row['known_stopped'] is True and row['no_active_method_process'] is True,
             'Unknown/running is not a terminal method')
        need(type(row['attempt_count']) is int and row['attempt_count']==1,'Exactly one physical method attempt')
        job=row['job_id'];need(type(job) is str and job and job not in jobs,'Distinct actual method job identities');jobs.add(job)
        code=row['exit_code']
        need((row['status']=='succeeded' and type(code) is int and code==0)
             or (row['status']=='failed' and type(code) is int and code!=0)
             or (row['status'] in ('timed_out','killed') and (code is None or type(code) is int and code!=0)),
             'Consistent authoritative terminal status and exit')
        setting=next(x for x in protocol['methods'] if x['name']==method)
        need(row['cpu_max']==protocol['cpu_max'] and row['memory_max']==protocol['memory_max']
             and row['maximum_phase_seconds']==setting['maximum_phase_seconds'],
             'Original physical method resource and timeout contract')
        need(type(row['stop_basis']) is str and 0<len(row['stop_basis'])<=4096,'Explicit observed stop basis')
        need(type(row['raw_receipts']) is list and row['raw_receipts'],'Original external terminal evidence required')
        for rec in row['raw_receipts']:
            name=rec['path'];need(type(name) is str and name not in receipt_paths,'Unique per-job raw receipt paths')
            receipt_paths.add(name)
            need(type(rec['bytes']) is int and 0<=rec['bytes']<=32<<20
                 and type(rec['sha256']) is str and len(rec['sha256'])==64
                 and all(c in '0123456789abcdef' for c in rec['sha256']),'Bounded original receipt identity')
    return value


def classify_terminal(fit_result,stop,method,expected):
    """No partial-grid selection; input-integrity failures block every method."""
    if fit_result is None:
        need(stop['status']!='succeeded','A successful external exit requires a complete fit record')
        return {'state':'failed','reason':'No graceful final fit record; original stopped-process evidence required.',
            'sealed_eligible':False,'partial_grid_selected':False}
    need(fit_result['schema']=='weightcode-offline-scan-fixed-method-fit-v2'
         and fit_result['method']==method and fit_result['input_lock_sha256']==expected,
         'Exact same-method fit result and input identity')
    need(fit_result.get('all_frozen_inputs_unchanged') is True
         and not any(x.get('step')=='input_integrity' for x in fit_result.get('cleanup_failures',[])),
         'Shared input-integrity failure blocks all sealed readout')
    if stop['status']=='succeeded':
        need(fit_result['execution_complete'] is True and fit_result['failure'] is None
             and not fit_result['cleanup_failures'] and fit_result['within_frozen_phase_budget'] is True
             and fit_result['sealed_model_readouts']==0,'Successful external exit and complete fit must agree')
        need(len(fit_result['checkpoint_records'])==len(fit_result['checked_candidates'])==8
             and 1<=fit_result['queries_used']<=8,'Only complete eight-candidate grids may select a child')
        return {'state':'complete','reason':'Complete fixed grid, valid selection, clean inputs and observed successful exit.',
            'sealed_eligible':True,'partial_grid_selected':False}
    return {'state':'failed','reason':'Observed failed/timed-out/killed method; any saved selection/checkpoints are ineligible.',
        'sealed_eligible':False,'partial_grid_selected':False}


def successful_fit_evidence(guard,root,method,expected):
    folder=root/'fits'/method;raw=guard.raw_read(folder/'FIT_RESULT.json');fit_result=guard.decode(raw)
    need(fit_result['schema']=='weightcode-offline-scan-fixed-method-fit-v2'
         and fit_result['method']==method and fit_result['input_lock_sha256']==expected
         and fit_result['execution_complete'] is True and fit_result['all_frozen_inputs_unchanged'] is True
         and fit_result['failure'] is None and not fit_result['cleanup_failures']
         and fit_result['sealed_model_readouts']==0,'Complete check-only fit required for each eligible method')
    actual=inventory(guard,folder,('checkpoints','patches'),
        tuple(p.name for p in folder.iterdir() if p.is_file() and p.name!='FIT_RESULT.json' and not p.name.endswith('.tmp')))
    need(actual==fit_result['output_files_before_final_result'],'Complete preserved successful method output identity')
    choice_raw=guard.raw_read(folder/'SELECTION.json');choice=guard.decode(choice_raw)
    need(digest(choice_raw)==fit_result['selection_file_sha256'] and choice==fit_result['selection']
         and choice['no_sealed_outputs_read'] is True and choice['strict_filter']=='broken_old == 0',
         'Exact predeclared successful-method primary and strict selections')
    return choice,{'fit_result_sha256':digest(raw),'selection_sha256':digest(choice_raw),
                  'fit_output_inventory':actual}


def method_evidence(guard,root,method):
    folder=root/'fits'/method
    need(not folder.is_symlink(),'Canonical method evidence directory')
    return inventory(guard,folder,('.',)) if folder.exists() else {}


def method_reservation(guard,root,method,expected,fit_result):
    path=root/('FIT_'+method+'.once.json')
    if not os.path.lexists(path):
        need(fit_result is None,'A graceful fit result requires its original reservation')
        return None
    raw=guard.raw_read(path);value=guard.decode(raw)
    need(value['input_lock_sha256']==expected and value['method']==method,
         'Original same-method phase reservation identity')
    if fit_result is not None:
        reservation=fit_result['reservation']
        need(reservation['path']==path.name and digest(raw)==reservation['sha256'],
             'Original method reservation remains unchanged')
    return {'path':path.name,'bytes':len(raw),'sha256':digest(raw)}


def freeze_terminals(a):
    """Zero-call freeze after independently observed stops, including failures."""
    guard,lock,protocol,meta=checked_inputs(a.root,a.expected_lock_sha256)
    need(not os.path.lexists(a.root/'TERMINAL_MANIFEST.json')
         and not os.path.lexists(a.root/'SEALED_READOUT.once.json'),'Create-only terminal freeze before sealed readout')
    raw=guard.raw_read(a.stops);need(digest(raw)==a.expected_stops_sha256,'Externally reviewed exact stop-evidence statement')
    stops=validate_stops(guard.decode(raw),protocol,a.expected_lock_sha256)
    receipt_bytes={}
    for method in METHODS:
        for rec in stops['methods'][method]['raw_receipts']:
            name=str(guard.relative(rec['path']));value=guard.raw_read(a.stops.parent/name)
            need(len(value)==rec['bytes'] and digest(value)==rec['sha256'],'Actual raw external receipt bytes')
            receipt_bytes[name]=value
    methods={}
    for method in METHODS:
        path=a.root/'fits'/method/'FIT_RESULT.json'
        fit_result=guard.decode(guard.raw_read(path)) if path.exists() else None
        decision=classify_terminal(fit_result,stops['methods'][method],method,a.expected_lock_sha256)
        choice=pin=None
        if decision['sealed_eligible']:
            choice,pin=successful_fit_evidence(guard,a.root,method,a.expected_lock_sha256)
        methods[method]={**decision,'external_stop':stops['methods'][method],
            'all_method_files':method_evidence(guard,a.root,method),
            'phase_reservation':method_reservation(guard,a.root,method,a.expected_lock_sha256,fit_result),
            'fit_result_sha256':None if fit_result is None else digest(guard.raw_read(path)),
            'selection':choice,'successful_fit_pin':pin,
            'method_cost_report':None if fit_result is None else {k:fit_result.get(k) for k in
                ('whole_phase_wall_seconds','whole_phase_cgroup_cpu_seconds','generation_timing','check_and_selection_seconds')},
            'recorded_failure':None if fit_result is None else {'failure':fit_result['failure'],
                                                              'cleanup_failures':fit_result['cleanup_failures']},
            'failed_method_is_not_an_editing_victory':True}
    target=a.root/'terminal_evidence';target.mkdir(mode=0o700)
    guard.write_new(target/'EXTERNAL_STOP_STATEMENT.json',raw)
    for name,value in receipt_bytes.items():guard.write_new(target/'raw'/name,value)
    checked_inputs(a.root,a.expected_lock_sha256)
    need(guard.raw_read(a.stops)==raw,'External statement unchanged during freeze')
    for name,value in receipt_bytes.items():need(guard.raw_read(a.stops.parent/name)==value,'External raw receipts unchanged')
    for method,value in methods.items():
        need(method_evidence(guard,a.root,method)==value['all_method_files'],'Stopped method evidence stable during freeze')
        path=a.root/'fits'/method/'FIT_RESULT.json'
        fit_result=guard.decode(guard.raw_read(path)) if path.exists() else None
        need(method_reservation(guard,a.root,method,a.expected_lock_sha256,fit_result)==value['phase_reservation'],
             'Stopped method reservation stable during freeze')
    complete=[m for m in METHODS if methods[m]['state']=='complete']
    result={'schema':'weightcode-offline-scan-bp-terminal-manifest-v2','input_lock_sha256':a.expected_lock_sha256,
        'protocol_sha256':PROTOCOL_SHA,'method_order':list(METHODS),'methods':methods,
        'external_stop_statement_sha256':a.expected_stops_sha256,
        'terminal_evidence_files':inventory(guard,target,('.',)),
        'complete_methods':complete,'failed_methods':[m for m in METHODS if m not in complete],
        'all_methods_authoritatively_observed_stopped':True,'all_successful_selections_frozen_before_sealed':True,
        'partial_grid_selection_permitted':False,'new_fitting_after_this_manifest_permitted':False,
        'all_failed_zero_call_summary':not complete,'new_model_forwards':0,'new_backward_calls':0,'new_optimizer_steps':0,
        'external_scheduler_authenticated_by_this_script':False,
        'external_evidence_trust_scope':protocol['terminal_policy']['external_evidence_trust_scope']}
    reservation=once_reserve(guard,a.root,'TERMINAL_MANIFEST.json',result)
    print(json.dumps({'terminal_manifest_sha256':reservation['sha256'],'complete_methods':complete,
        'failed_methods':result['failed_methods'],'all_failed_zero_call_summary':not complete,
        'model_forwards':0,'backward':0,'optimizer_steps':0,'sealed_execution_authorized':False},indent=2))
    return 0


def load_terminals(guard,root,expected,terminal_sha,protocol):
    raw=guard.raw_read(root/'TERMINAL_MANIFEST.json');need(digest(raw)==terminal_sha,'Externally approved exact terminal manifest')
    terminal=guard.decode(raw)
    need(terminal['schema']=='weightcode-offline-scan-bp-terminal-manifest-v2'
         and terminal['input_lock_sha256']==expected and terminal['protocol_sha256']==PROTOCOL_SHA
         and terminal['method_order']==list(METHODS) and set(terminal['methods'])==set(METHODS),
         'All three fixed method terminal states required')
    evidence=root/'terminal_evidence'
    need(inventory(guard,evidence,('.',))==terminal['terminal_evidence_files'],'Frozen original stop evidence unchanged')
    external_raw=guard.raw_read(evidence/'EXTERNAL_STOP_STATEMENT.json')
    need(digest(external_raw)==terminal['external_stop_statement_sha256'],'Exact reviewed external stop statement')
    stops=validate_stops(guard.decode(external_raw),protocol,expected)
    methods={};pins={}
    for method in METHODS:
        entry=terminal['methods'][method]
        need(entry['external_stop']==stops['methods'][method],'Same externally reviewed stopped method')
        for rec in entry['external_stop']['raw_receipts']:
            value=guard.raw_read(evidence/'raw'/guard.relative(rec['path']))
            need(len(value)==rec['bytes'] and digest(value)==rec['sha256'],'Exact original external terminal receipt')
        need(method_evidence(guard,root,method)==entry['all_method_files'],'All complete or failed method evidence unchanged')
        path=root/'fits'/method/'FIT_RESULT.json';fit_result=guard.decode(guard.raw_read(path)) if path.exists() else None
        need((None if fit_result is None else digest(guard.raw_read(path)))==entry['fit_result_sha256'],
             'Exact successful or failed graceful result identity')
        need(method_reservation(guard,root,method,expected,fit_result)==entry['phase_reservation'],
             'Complete or failed phase reservation remains unchanged')
        decision=classify_terminal(fit_result,stops['methods'][method],method,expected)
        need(all(entry[k]==v for k,v in decision.items()),'Recomputed complete/failed eligibility')
        if decision['sealed_eligible']:
            choice,pin=successful_fit_evidence(guard,root,method,expected)
            need(choice==entry['selection'] and pin==entry['successful_fit_pin'],'Selection fixed before any sealed call')
            methods[method]=choice;pins[method]=pin
        else:
            need(entry['selection'] is None and entry['successful_fit_pin'] is None,'Failed method cannot select a partial grid')
    need(terminal['complete_methods']==[m for m in METHODS if m in methods]
         and terminal['failed_methods']==[m for m in METHODS if m not in methods]
         and terminal['all_failed_zero_call_summary'] is (not methods),'Exact complete/failed method partition')
    return terminal,methods,pins


def fit(a):
    guard,lock,protocol,meta=checked_inputs(a.root,a.expected_lock_sha256)
    if not a.execute:
        print(json.dumps({'input_preflight_passed':True,'action':'fit','method':a.method,
            'numeric_forward':0,'backward':0,'optimizer_steps':0,'execution_complete':False}))
        return 0
    need(not os.path.lexists(a.root/'TERMINAL_MANIFEST.json'),'No fitting after the all-method terminal freeze')
    setting=next(r for r in protocol['methods'] if r['name']==a.method)
    parent=a.root/'fits';parent.mkdir(exist_ok=True);out=parent/a.method;out.mkdir(mode=0o700)
    record={'schema':'weightcode-offline-scan-fixed-method-fit-v2','method':a.method,
        'input_lock_sha256':a.expected_lock_sha256,'protocol_sha256':PROTOCOL_SHA,
        'implementation':meta['decisions'][a.method]['implementation'],'execution_complete':False,
        'failure':None,'cleanup_failures':[],'checkpoint_records':[],'checked_candidates':[],
        'sealed_model_readouts':0,'new_hepta80_calls':0,'automatic_retry':False}
    started=time.monotonic();before=None
    def phase(kind,value):
        event={'kind':kind,'unix_ns':time.time_ns(),'method_elapsed_seconds':time.monotonic()-started,**json_record(value)}
        raw=json.dumps(event,ensure_ascii=False,allow_nan=False)+'\n'
        with (out/'PROGRESS.jsonl').open('a') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        write_atomic(out/'LATEST_PROGRESS.json',event)
        if kind!='optimizer_step' or value['step']%10==0:print(raw.strip(),flush=True)
    try:
        record['reservation']=once_reserve(guard,a.root,'FIT_'+a.method+'.once.json',
            {'input_lock_sha256':a.expected_lock_sha256,'method':a.method,'state':'reserved_before_any_model_call',
             'automatic_retry':False,'created_unix_ns':time.time_ns()})
        before=resources(guard,protocol);record['resources_before']=before
        np,torch=import_official(a.root,protocol,meta)
        from weightcode.baselines.instance_io import load_instance,write_delta_patch
        from weightcode.baselines.fit.runner import load_scan_evidence,invalid_reason
        from weightcode.baselines.fit import scanrefs as R
        from weightcode.baselines.fit.edits import apply_patch_result,edit_stats_under
        from weightcode.common.identity import params_sha256,save_params,count_changed
        from weightcode.evalkit.scanskill import scan_program_limits,check_parts,EVALUATION_BATCH
        from weightcode.evalkit.patch_check import JointPatchCheckOracle
        from weightcode.evalkit.metrics import Candidate,choose_final,rows_right
        from weightcode.patch import PatchError
        instance=load_instance(a.root/'hf/weights/instances'/INSTANCE)
        need(instance.params_sha256==PARENT_SHA,'Fixed original numeric parent')
        begin=time.monotonic();evidence=load_scan_evidence(instance)
        record['evidence_verification_seconds']=time.monotonic()-begin
        phase('evidence_verified',{'rows':len(evidence.x),'seconds':record['evidence_verification_seconds']})
        stored=array_file(np,a.root/'data/EXPERIENCE_XY_IDS.npz')
        need(guard.arrays_bit_equal({'x':evidence.x,'y':evidence.y},{'x':stored['x'],'y':stored['y']}),
             'Exact prepared experience used by original evidence helper')
        fit_set=None
        if a.method!=METHODS[0]:
            fit_set=array_file(np,a.root/'data/RULEGEN_MIXED.npz')
            fit_set['record']=guard.decode(guard.raw_read(a.root/'data/RULEGEN_RECORD.json'))
            fit_set['commands']=guard.decode(guard.raw_read(a.root/'data/RULEGEN_COMMANDS.json'))
        fit_records=guard.decode(guard.raw_read(a.root/'data/FIT_RECORDS.json'))
        x,y,_=R.fit_rows(a.method,instance,evidence,fit_set)
        need(len(x)==setting['fit_rows'] and params_sha256({'x':x,'y':y})==fit_records[a.method]['xy_content_sha256'],
             'All original ordered fit rows exactly match prospective reconstruction')
        configs=R.configs(a.method)
        need(configs==[{'lr':lr,'steps':s} for lr in (.001,.01) for s in (10,30,100,300)],'Original fixed 8-candidate grid')
        record['grid']=configs;record['fit_record']=fit_records[a.method]
        record['official_run_config']=R.run_config(a.method,0,instance,None if fit_set is None else fit_set['record'],'cpu')
        limit=scan_program_limits(instance.task['limits'],len(instance.params))
        record['limits']=dataclasses.asdict(limit);record['edit_limits_enforced']=setting['edit_limits_enforced']
        need(limit.max_changed_frac==.2 and limit.max_rel_frob is None,'Original SCAN limited-reference constraints')
        kernel_path=a.root/'implementation/bp_kernels.py'
        kernels=source_module(kernel_path,'frozen_scan_bp_kernels',lock['files']['implementation/bp_kernels.py']['sha256'])
        def checkpoint(lr,steps,params,loss,observation):
            slot=configs.index({'lr':lr,'steps':steps})
            need(not any(r['slot']==slot for r in record['checkpoint_records']),'Each fixed checkpoint saved once')
            target=out/'checkpoints'/('q'+str(slot));target.mkdir(parents=True,exist_ok=False)
            child_sha=save_params(target/'GENERATED_CHILD.npz',params)
            rec={'slot':slot,'config':{'lr':lr,'steps':steps},'child_sha256':child_sha,
                 'file_sha256':digest(guard.raw_read(target/'GENERATED_CHILD.npz')),
                 'path':str((target/'GENERATED_CHILD.npz').relative_to(a.root)),
                 'loss_at_callback':json_record(loss),'timing':observation}
            guard.write_json(target/'CHECKPOINT_RECORD.json',rec)
            record['checkpoint_records'].append(rec)
            write_atomic(out/'CHECKPOINTS.json',record['checkpoint_records'])
            phase('checkpoint_saved',{'slot':slot,'config':rec['config'],'child_sha256':child_sha})
        if record['implementation']=='official-fullbatch':
            candidates,generation,timing=kernels.official_generation(instance,a.method,evidence,fit_set,checkpoint,phase)
        else:
            need(record['implementation']=='global-token-mean-accum256-v1','Only predeclared implementation branch')
            candidates,generation,timing=kernels.accumulated_generation(instance,a.method,evidence,fit_set,checkpoint,phase,
                started+setting['maximum_phase_seconds'])
        record['generation']=json_record(generation);record['generation_timing']=json_record(timing)
        need(len(candidates)==8 and [c.slot for c in candidates]==list(range(8))
             and [c.config for c in candidates]==configs and len(record['checkpoint_records'])==8,
             'All fixed candidates generated before any check')
        for candidate in candidates:
            rec=record['checkpoint_records'][candidate.slot]
            need(rec['slot']==candidate.slot and rec['child_sha256']==params_sha256(candidate.child),
                 'Generator returns the same saved checkpoint model')
        guard.write_json(out/'FROZEN_CANDIDATE_GRID.json',{'configs':configs,'checkpoint_records':record['checkpoint_records'],
            'before_any_check':True,'new_candidates_after_check_forbidden':True})
        phase('candidate_grid_frozen',{'candidates':8})
        need(time.monotonic()-started<setting['maximum_phase_seconds'],'Frozen method deadline before any check')
        new=array_file(np,a.root/'data/split_V_check.npz');old=array_file(np,a.root/'data/split_old_check.npz')
        parts=check_parts(new,old);check_start=time.monotonic()
        oracle=JointPatchCheckOracle(parts['x_new'],parts['y_new'],parts['x_old'],parts['y_old'],
            instance.forward,instance.params,8,EVALUATION_BATCH)
        for name in ('new','old'):
            errors=int((~rows_right(parts['y_'+name],oracle._base_pred[name])).sum())
            need(errors==instance.private['n_base_errors_vcheck_'+name],'Actual check baseline matches fixed private record')
        applied_paths={}
        for candidate in candidates:
            need(time.monotonic()-started<setting['maximum_phase_seconds'],'Frozen method deadline before next candidate')
            entry={'slot':candidate.slot,'patch_id':'q'+str(candidate.slot),'config':candidate.config,
                   'notes':json_record(candidate.notes)}
            record['checked_candidates'].append(entry)
            problem=invalid_reason(instance.params,candidate.child)
            if problem is not None:
                entry.update(invalid_stage='precheck',invalid=problem)
            else:
                patch_dir=out/'patches'/entry['patch_id']
                write_delta_patch(patch_dir,PARENT_SHA,instance.params,candidate.child,candidate.hypothesis,candidate.predicted_effect)
                try:
                    result=apply_patch_result(instance.params,patch_dir/'patch.json',PARENT_SHA,
                        enforce_limits=setting['edit_limits_enforced'],limits=limit)
                except PatchError as exc:
                    entry.update(invalid_stage='executor',invalid=str(exc),executor_messages=list(exc.messages))
                else:
                    applied={k:np.ascontiguousarray(v) for k,v in result.child.items()}
                    path=patch_dir/'APPLIED_CHILD.npz';child_sha=save_params(path,applied)
                    entry.update(roundtrip_exact=child_sha==params_sha256(candidate.child),
                        roundtrip_entries_differing=count_changed(candidate.child,applied),
                        edit=json_record(edit_stats_under(instance.params,applied,limit,edit_size=result.edit_size)),
                        applied_child_path=str(path.relative_to(a.root)),applied_child_sha256=child_sha,
                        applied_npz_sha256=digest(guard.raw_read(path)))
                    entry['check']=oracle.query(applied,entry['patch_id']);applied_paths[entry['patch_id']]=entry
            write_atomic(out/'CHECKED_CANDIDATES.json',record['checked_candidates'])
            phase('candidate_checked',{'slot':candidate.slot,'valid':'check' in entry,
                'queries_used':len(oracle.log),'check':entry.get('check'),'invalid':entry.get('invalid')})
        need(len(oracle.log)>0,'Same require_valid_candidate=True rule: no valid BP candidate is a failed method')
        need(len(oracle.log)<=8,'Original counted check budget')
        primary=oracle.final()
        strict=choose_final([Candidate(patch_id=str(e['patch_id']),score=int(e['score']),
            n_changed=int(e['n_changed']),query_index=int(e['query_index'])) for e in oracle.log if e['broken_old']==0])
        def choice(value):
            if value.patch_id is None:
                path=a.root/'hf/weights/instances'/INSTANCE/'model.npz';sha=PARENT_SHA
            else:
                row=applied_paths[value.patch_id];path=a.root/row['applied_child_path'];sha=row['applied_child_sha256']
            return {**dataclasses.asdict(value),'child_sha256':sha,'child_path':str(path.relative_to(a.root)),
                    'file_sha256':digest(guard.raw_read(path))}
        selection={'schema':'weightcode-scan-prospective-check-only-selection-v1','method':a.method,
            'input_lock_sha256':a.expected_lock_sha256,'implementation':record['implementation'],
            'primary':choice(primary),'zero_old_breaks':choice(strict),'queries_used':len(oracle.log),
            'oracle_log':oracle.log,'no_sealed_outputs_read':True,'strict_filter':'broken_old == 0',
            'fit_record':fit_records[a.method]}
        guard.write_json(out/'SELECTION.json',selection)
        record.update(queries_used=len(oracle.log),n_invalid=sum('invalid' in r for r in record['checked_candidates']),
            selection=selection,selection_file_sha256=digest(guard.raw_read(out/'SELECTION.json')),
            check_and_selection_seconds=time.monotonic()-check_start,execution_complete=True)
        phase('selection_frozen',{'primary':selection['primary'],'zero_old_breaks':selection['zero_old_breaks']})
    except BaseException as exc:
        record['execution_complete']=False
        record['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        post_guard(record,a.root,a.expected_lock_sha256)
        if before is not None:
            try:
                record['resources_after']=resources(guard,protocol)
                record['whole_phase_cgroup_cpu_seconds']=guard.cgroup_cpu_seconds(before,record['resources_after'])
            except BaseException as exc:
                record['execution_complete']=False;record['cleanup_failures'].append({'step':'resource_receipt','message':str(exc)})
        record['whole_phase_wall_seconds']=time.monotonic()-started
        record['maximum_phase_seconds']=setting['maximum_phase_seconds']
        record['within_frozen_phase_budget']=record['whole_phase_wall_seconds']<=setting['maximum_phase_seconds']
        if not record['within_frozen_phase_budget']:
            record['execution_complete']=False
            record['cleanup_failures'].append({'step':'phase_deadline','message':'Fixed method phase budget exceeded'})
        record['execution_complete']=bool(record['execution_complete'] and record['failure'] is None and not record['cleanup_failures'])
        record['self_reported_terminal_state']='complete' if record['execution_complete'] else 'failed'
        record['external_stopped_process_evidence_still_required']=True
        try:
            record['output_files_before_final_result']=inventory(guard,out,('checkpoints','patches'),
                tuple(p.name for p in out.iterdir() if p.is_file() and not p.name.endswith('.tmp')))
            # A killed writer leaves a .tmp evidence file, never a half JSON
            # under the final name. The external terminal proof is separate.
            need(not (out/'FIT_RESULT.json').exists(),'Create-only final fit record')
            write_atomic(out/'FIT_RESULT.json',json_record(record),durable_parent=True)
        except BaseException as exc:
            record['execution_complete']=False;print(json.dumps({'unsaved_fit_result':json_record(record),'write_error':repr(exc)}),flush=True)
        print(json.dumps({'method':a.method,'execution_complete':record['execution_complete'],
            'checkpoint_count':len(record['checkpoint_records']),'queries_used':record.get('queries_used'),
            'sealed_model_readouts':0,'failure':record['failure'],'cleanup_failures':record['cleanup_failures']}),flush=True)
    return 0 if record['execution_complete'] else 2


def readout(a):
    guard,lock,protocol,meta=checked_inputs(a.root,a.expected_lock_sha256)
    terminal,methods,fit_pins=load_terminals(guard,a.root,a.expected_lock_sha256,
        a.expected_terminal_manifest_sha256,protocol)
    if not a.execute:
        print(json.dumps({'input_preflight_passed':True,'all_three_method_terminal_states_present':True,
            'complete_methods':terminal['complete_methods'],'failed_methods':terminal['failed_methods'],
            'numeric_forward':0,'backward':0,'optimizer_steps':0,'execution_complete':False}));return 0
    if not methods:
        value={'schema':'weightcode-offline-bp-all-methods-failed-zero-call-v2',
            'input_lock_sha256':a.expected_lock_sha256,'terminal_manifest_sha256':a.expected_terminal_manifest_sha256,
            'all_methods':terminal['methods'],'terminal_reporting_complete':True,'execution_complete':False,
            'usable_bp_result':False,'failed_methods_are_not_editing_victories':True,
            'model_forward_calls':0,'backward_calls':0,'optimizer_steps':0,'sealed_readout_calls':0}
        guard.write_json(a.root/'ALL_METHODS_FAILED_ZERO_CALL.json',value)
        print(json.dumps({'all_failed_zero_call_summary':True,'usable_bp_result':False,
            'execution_complete':False,'model_forward_calls':0,'sealed_readout_calls':0}));return 0
    out=a.root/'sealed_readout';out.mkdir(mode=0o700)
    record={'schema':'weightcode-offline-scan-selected-public-sealed-readout-v2',
        'input_lock_sha256':a.expected_lock_sha256,'execution_complete':False,'failure':None,'cleanup_failures':[],
        'terminal_manifest_sha256':a.expected_terminal_manifest_sha256,
        'all_three_method_terminal_states_before_readout':True,'all_successful_selections_before_readout':True,
        'all_method_terminal_evidence':terminal['methods'],'complete_methods':terminal['complete_methods'],
        'failed_methods':terminal['failed_methods'],'failed_methods_are_not_editing_victories':True,
        'fit_pins':fit_pins,'backward_calls':0,'optimizer_steps':0,
        'new_hepta80_calls':0,'public_benchmark_not_new_blind_samples':True,'numeric_parent_forward_batches':0,
        'selected_unique_child_passes':0,'automatic_retry':False}
    started=time.monotonic();before=None;child_files={}
    try:
        frozen={'input_lock_sha256':a.expected_lock_sha256,'methods':methods,'fit_pins':fit_pins,
                'terminal_manifest_sha256':a.expected_terminal_manifest_sha256,
                'failed_methods_without_selected_child':terminal['failed_methods'],
                'all_selections_fixed_before_any_sealed_forward':True}
        guard.write_json(out/'ALL_SELECTIONS_FROZEN.json',frozen)
        record['selection_freeze_sha256']=digest(guard.raw_read(out/'ALL_SELECTIONS_FROZEN.json'))
        record['reservation']=once_reserve(guard,a.root,'SEALED_READOUT.once.json',
            {'input_lock_sha256':a.expected_lock_sha256,'selection_freeze_sha256':record['selection_freeze_sha256'],
             'terminal_manifest_sha256':a.expected_terminal_manifest_sha256,
             'state':'reserved_before_any_sealed_model_call','automatic_retry':False,'created_unix_ns':time.time_ns()})
        before=resources(guard,protocol);record['resources_before']=before
        np,torch=import_official(a.root,protocol,meta)
        from weightcode.baselines.instance_io import load_instance
        from weightcode.common.identity import load_params,params_sha256
        from weightcode.evalkit.metrics import Candidate,choose_final
        from weightcode.evalkit.patch_check import predict
        from weightcode.evalkit.scanskill import part_summary,construction_masks,EVALUATION_BATCH
        from weightcode.data import scan as S
        instance=load_instance(a.root/'hf/weights/instances'/INSTANCE)
        need(instance.params_sha256==PARENT_SHA,'Original parent for sealed comparison')
        for method,selection in methods.items():
            log=selection['oracle_log']
            need(len(log)==selection['queries_used'] and 1<=len(log)<=8,'Frozen counted selection query budget')
            def chosen(entries):
                candidates=[Candidate(str(e['patch_id']),int(e['score']),int(e['n_changed']),int(e['query_index'])) for e in entries]
                return dataclasses.asdict(choose_final(candidates))
            for kind,entries in (('primary',log),('zero_old_breaks',[e for e in log if e['broken_old']==0])):
                need(all(selection[kind][k]==v for k,v in chosen(entries).items()),
                     'Recomputed predeclared selection rule: '+method+'/'+kind)
                selected=selection[kind]
                if selected['patch_id'] is None:
                    need(selected['child_sha256']==PARENT_SHA,'Base selection has the exact parent identity')
                else:
                    matching=[e for e in log if e['patch_id']==selected['patch_id']]
                    need(len(matching)==1 and selected['child_sha256']==matching[0]['child_sha256'],
                         'Selected child identity equals the counted oracle query')
        sealed=array_file(np,a.root/'data/split_sealed.npz')
        need(params_sha256(sealed)==SEALED_SHA,'Original public sealed content hash')
        parts={'new':{k:v[sealed['part']==S.PART_NEW] for k,v in sealed.items()},
               'old':{k:v[sealed['part']==S.PART_OLD] for k,v in sealed.items()}}
        children={PARENT_SHA:{'path':'hf/weights/instances/'+INSTANCE+'/model.npz',
            'file_sha256':lock['files']['hf/weights/instances/'+INSTANCE+'/model.npz']['sha256']}}
        for selection in methods.values():
            for kind in ('primary','zero_old_breaks'):
                selected=selection[kind];path=a.root/guard.relative(selected['child_path'])
                need(digest(guard.raw_read(path))==selected['file_sha256'],'Selected child file identity before test')
                child_files[selected['child_path']]=selected['file_sha256']
                children.setdefault(selected['child_sha256'],{'path':selected['child_path'],'file_sha256':selected['file_sha256']})
        order=[PARENT_SHA]+sorted(set(children)-{PARENT_SHA})
        need(len(order)<=7,'At most two selections per method plus one shared base')
        record['readout_order']=order;predictions={};model_readouts=[]
        def counted_forward(params,x):
            record['numeric_parent_forward_batches']+=1
            return instance.forward(params,x)
        for child_sha in order:
            need(time.monotonic()-started<protocol['sealed_phase_seconds'],'Frozen sealed readout deadline')
            path=a.root/children[child_sha]['path'];raw=guard.raw_read(path)
            need(digest(raw)==children[child_sha]['file_sha256'],'Selected input unchanged at dispatch')
            params=instance.params if child_sha==PARENT_SHA else load_params(path)
            need(params_sha256(params)==child_sha,'Complete selected parameter identity')
            begin=time.monotonic()
            # Keep the original separate new/old batching (1024 outside the
            # forward's own chunking), with no repeated pass for shared hashes.
            pred={part:predict(counted_forward,params,arrays['x'],EVALUATION_BATCH) for part,arrays in parts.items()}
            target=out/'predictions'/child_sha;target.mkdir(parents=True)
            np.savez(target/'PREDICTIONS.npz',**pred)
            observations={'child_sha256':child_sha,'selected_npz_path':children[child_sha]['path'],
                'predictions_sha256':digest(guard.raw_read(target/'PREDICTIONS.npz')),
                'prediction_content_sha256':params_sha256(pred),'seconds':time.monotonic()-begin,
                'rows':{'new':len(pred['new']),'old':len(pred['old'])},'complete_single_pass':True}
            guard.write_json(target/'READOUT_RECORD.json',observations)
            predictions[child_sha]=pred;model_readouts.append(observations)
            record['selected_unique_child_passes']+=1
            write_atomic(out/'COMPLETED_READOUTS.json',model_readouts)
            print(json.dumps({'child_readout_complete':child_sha,'unique_models_completed':len(model_readouts),
                             'seconds':observations['seconds']}),flush=True)
        base=predictions[PARENT_SHA]
        def summary(child_sha,fit_ids):
            pred=predictions[child_sha]
            result={part:part_summary(parts[part]['y'],base[part],pred[part]) for part in ('new','old')}
            result['new_by_construction']={name:part_summary(parts['new']['y'][mask],base['new'][mask],pred['new'][mask])
                if mask.any() else {'n':0} for name,mask in construction_masks(parts['new']['x']).items()}
            result['fit_coverage']={}
            for part in ('new','old'):
                held=np.isin(parts[part]['idx'],np.asarray(fit_ids,dtype=np.int64))
                result['fit_coverage'][part]={'n':len(held),'n_in_fit':int(held.sum()),'n_not_in_fit':int((~held).sum()),
                    **{label:part_summary(parts[part]['y'][mask],base[part][mask],pred[part][mask]) if mask.any() else {'n':0}
                       for label,mask in (('in_fit',held),('not_in_fit',~held))}}
            result['gain_points']=100*result['new']['delta'];result['clean_points']=100*result['old']['delta']
            result['joint_points']=result['gain_points']+result['clean_points']
            return result
        record['methods']={method:{'terminal_state':'complete','implementation':selection['implementation'],
            'selections':{kind:{'choice':selection[kind],
                'readout':summary(selection[kind]['child_sha256'],selection['fit_record']['fit_ids'])}
                for kind in ('primary','zero_old_breaks')}} for method,selection in methods.items()}
        for method in terminal['failed_methods']:
            record['methods'][method]={'terminal_state':'failed','selected_child':None,'sealed_readout_calls':0,
                'reason':terminal['methods'][method]['reason'],
                'cost':terminal['methods'][method]['method_cost_report'],
                'failed_method_is_not_an_editing_victory':True}
        record['model_readouts']=model_readouts
        record['parent_baseline']={part:part_summary(parts[part]['y'],base[part],base[part]) for part in ('new','old')}
        record['execution_complete']=True
    except BaseException as exc:
        record['execution_complete']=False
        record['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        post_guard(record,a.root,a.expected_lock_sha256)
        try:
            current_terminal,current_methods,current_pins=load_terminals(guard,a.root,a.expected_lock_sha256,
                a.expected_terminal_manifest_sha256,protocol)
            need(current_terminal==terminal and current_methods==methods and current_pins==fit_pins,
                 'Every complete or failed method and stopped-process receipt remains unchanged')
            for method,pin in fit_pins.items():
                directory=a.root/'fits'/method
                need(digest(guard.raw_read(directory/'FIT_RESULT.json'))==pin['fit_result_sha256']
                     and digest(guard.raw_read(directory/'SELECTION.json'))==pin['selection_sha256'],
                     'Original fit and choice records unchanged after test')
            for name,sha in child_files.items():need(digest(guard.raw_read(a.root/name))==sha,'Selected child bytes unchanged')
            if record.get('selection_freeze_sha256'):
                need(digest(guard.raw_read(out/'ALL_SELECTIONS_FROZEN.json'))==record['selection_freeze_sha256'],
                     'Pre-test selection freeze unchanged')
            record['all_selection_and_child_inputs_unchanged']=True
        except BaseException as exc:
            record['execution_complete']=False;record['cleanup_failures'].append({'step':'selected_input_integrity','message':str(exc)})
        if before is not None:
            try:
                record['resources_after']=resources(guard,protocol)
                record['whole_phase_cgroup_cpu_seconds']=guard.cgroup_cpu_seconds(before,record['resources_after'])
            except BaseException as exc:
                record['execution_complete']=False;record['cleanup_failures'].append({'step':'resource_receipt','message':str(exc)})
        record['whole_phase_wall_seconds']=time.monotonic()-started
        record['maximum_phase_seconds']=protocol['sealed_phase_seconds']
        record['within_frozen_phase_budget']=record['whole_phase_wall_seconds']<=protocol['sealed_phase_seconds']
        if not record['within_frozen_phase_budget']:
            record['execution_complete']=False
            record['cleanup_failures'].append({'step':'phase_deadline','message':'Fixed sealed phase budget exceeded'})
        record['execution_complete']=bool(record['execution_complete'] and record['failure'] is None and not record['cleanup_failures'])
        try:
            record['output_files_before_final_result']=inventory(guard,out,('predictions',),
                tuple(p.name for p in out.iterdir() if p.is_file() and not p.name.endswith('.tmp')))
            need(not (out/'SEALED_READOUT_RESULT.json').exists(),'Create-only final readout record')
            write_atomic(out/'SEALED_READOUT_RESULT.json',json_record(record),durable_parent=True)
        except BaseException as exc:
            record['execution_complete']=False
            print(json.dumps({'unsaved_readout_result':json_record(record),'write_error':repr(exc)}),flush=True)
        print(json.dumps({'execution_complete':record['execution_complete'],
            'selected_unique_child_passes':record['selected_unique_child_passes'],
            'failure':record['failure'],'cleanup_failures':record['cleanup_failures']}),flush=True)
    return 0 if record['execution_complete'] else 2


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    prep=sub.add_parser('prepare')
    for name in ('source-root','hf-root','scan-root','guard-helper','pins','meta-report','code-freeze','out'):
        prep.add_argument('--'+name,type=Path,required=True)
    prep.add_argument('--expected-meta-report-sha256',required=True)
    prep.add_argument('--expected-code-freeze-sha256',required=True)
    for action in ('fit','readout','freeze-terminals'):
        q=sub.add_parser(action);q.add_argument('--root',type=Path,required=True)
        q.add_argument('--expected-lock-sha256',required=True)
        if action!='freeze-terminals':q.add_argument('--execute',action='store_true')
        if action=='fit':q.add_argument('--method',choices=METHODS,required=True)
        if action=='readout':q.add_argument('--expected-terminal-manifest-sha256',required=True)
        if action=='freeze-terminals':
            q.add_argument('--stops',type=Path,required=True);q.add_argument('--expected-stops-sha256',required=True)
    a=p.parse_args(argv)
    for k,v in vars(a).items():
        if isinstance(v,Path):setattr(a,k,v.absolute())
    return {'prepare':prepare,'fit':fit,'readout':readout,'freeze-terminals':freeze_terminals}[a.action](a)


if __name__=='__main__':raise SystemExit(main() or 0)
