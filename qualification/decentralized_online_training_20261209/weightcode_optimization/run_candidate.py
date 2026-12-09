#!/usr/bin/env python3
"""Run the frozen SCAN diagnostic-removal candidate once, without test readout.

Default: file-only preflight, no WeightCode/numpy import or model call.
--execute requires externally pinned launcher and completed original record.
The original session/run.json is read and guarded; it is never rewritten.
"""
import argparse
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import stat
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PINS_SHA='24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5'
PROGRAM_SHA='c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8'
ORIGINAL_SHA='b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320'
FORWARD_SHA='ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0'
CHILD_SHA='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
INSTANCE='ncc5c260f'
SESSION='s9be29c2c302e4daa'
SCHEMA='weightcode-fixed-scan-candidate-replay-v1'
MAX_INPUT=32<<20
sys.dont_write_bytecode=True


def need(ok,why):
    if not ok:raise ValueError(why)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def raw_read(path,limit=MAX_INPUT):
    path=Path(path).absolute()
    need(path.resolve(strict=True)==path,'Canonical nonsymlink input: '+str(path))
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=limit,'Bounded regular input')
        raw=f.read(limit+1);after=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(before)==stamp(after) and len(raw)==before.st_size<=limit,'Stable complete input')
    return raw


def decode(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'Duplicate JSON key');result[k]=v
        return result
    def invalid(value):raise ValueError('Nonfinite JSON: '+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def write_new(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())


def write_json(path,value):
    write_new(path,(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())


def relative(name):
    p=Path(name)
    need(type(name) is str and name and not p.is_absolute() and '..' not in p.parts
         and str(p)==name and '\\' not in name,'Canonical manifest relative path')
    return p


def verify_source(root,pins,copy_to=None):
    root=Path(root).absolute();rows={}
    for name,rec in pins['source_files'].items():
        p=root/relative(name);raw=raw_read(p)
        need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==rec['git_blob_sha1'],
             'Fixed source Git blob: '+name)
        if 'sha256' in rec:
            need(len(raw)==rec['bytes'] and digest(raw)==rec['sha256'],'Fixed source SHA256: '+name)
        rows[name]={'bytes':len(raw),'sha256':digest(raw),'git_blob_sha1':rec['git_blob_sha1']}
        if copy_to is not None:
            q=Path(copy_to)/name;write_new(q,raw);q.chmod(0o755 if rec['mode']=='100755' else 0o644)
    # All runtime imports use the fresh exact copy, so existing source pyc files
    # and untracked files cannot shadow the pinned source.
    return rows


def verify_inputs(args,pins):
    need(digest(raw_read(args.program))==PROGRAM_SHA,'Exact frozen diagnostic-removal program')
    root=args.hf_root.absolute();rows={}
    sums=raw_read(root/'SHA256SUMS')
    need(digest(sums)==pins['hf_sha256sums_sha256'],'Pinned official HF manifest')
    rows['SHA256SUMS']={'bytes':len(sums),'sha256':digest(sums)}
    for name,rec in pins['hf_files'].items():
        raw=raw_read(root/relative(name))
        need(len(raw)==rec['bytes'] and digest(raw)==rec['sha256'],'Original HF input: '+name)
        rows[name]={'bytes':len(raw),'sha256':digest(raw)}
    private=decode(raw_read(root/'weights/instances'/INSTANCE/'private.json'))
    run=decode(raw_read(root/'records/sessions'/SESSION/'run.json'))
    need(private['forward_sha256']==FORWARD_SHA and run['instance']['params_sha256']==private['model_sha256'],
         'Original session parent/forward identity')
    need(run['final']['child_sha256']==CHILD_SHA and run['final']['n_changed']==257,
         'Original expected exact child and changed count')
    return rows


def original_record(args,required=False):
    values=(args.original_update_record,args.original_deltas,args.expected_original_update_record_sha256)
    need(not any(values) or all(values),'Supply original record, deltas and external record hash together')
    if not any(values):
        need(not required,'Execution requires the completed original update record and deltas')
        return None,None,None
    raw=raw_read(args.original_update_record)
    need(digest(raw)==args.expected_original_update_record_sha256,'Externally pinned actual original Update.record')
    record=decode(raw);delta_raw=raw_read(args.original_deltas)
    need(record['program_sha256']==ORIGINAL_SHA and record['wall_s']==300.0
         and record['clock']=='virtual-v1' and record['run']['status']=='ok'
         and record['run']['exit_code']==0 and record['run']['result']['status']=='ok',
         'Completed fixed original program required')
    need(digest(delta_raw)==record['deltas_sha256'],'Original raw deltas match actual Update.record')
    need(record['sandbox']['threads']==4 and record['sandbox']['memory_bytes']==8*2**30
         and record['sandbox'].get('isolation')!='none','Same original four-thread 8 GiB sandbox')
    return record,raw,delta_raw


def cgroup_snapshot():
    rows=Path('/proc/self/cgroup').read_text().splitlines()
    unified=[line.split(':',2)[2] for line in rows if line.startswith('0::')]
    need(len(unified)==1,'Actual unified cgroup required')
    root=Path('/sys/fs/cgroup')/unified[0].lstrip('/')
    value={'path':str(root)}
    for name in ('cpu.max','cpu.stat','memory.max','memory.current','memory.peak','memory.events'):
        value[name]=(root/name).read_text().strip()
    return value


def cgroup_cpu_seconds(before,after):
    def counts(value):return {k:int(v) for k,v in (line.split() for line in value['cpu.stat'].splitlines())}
    a,c=counts(before),counts(after)
    return {key.replace('_usec','_seconds'):(c[key]-a[key])/1e6 for key in ('usage_usec','user_usec','system_usec')}


def tensors_identity(params):
    return {key:{'dtype':value.dtype.str,'shape':list(value.shape),'values':int(value.size),
                 'c_order_bytes':int(value.nbytes),'c_order_sha256':digest(value.tobytes(order='C'))}
            for key,value in sorted(params.items())}


def arrays_bit_equal(left,right):
    return set(left)==set(right) and all(left[k].dtype==right[k].dtype and left[k].shape==right[k].shape
         and left[k].tobytes(order='C')==right[k].tobytes(order='C') for k in left)


def program_independent_inputs(record):
    inputs=dict(record['inputs_sha256']);name=record['program_file']
    need(name in inputs and inputs[name]==record['program_sha256'],'Program identity in staged input record')
    del inputs[name]
    return inputs


def compare_times(original,candidate):
    a=original['run']['result']['update_s'];c=candidate['run']['result']['update_s']
    need(type(a) in (int,float) and type(c) in (int,float) and math.isfinite(a) and math.isfinite(c)
         and a>=0 and c>0,'Finite saved-real-monotonic update timing')
    return {'original_update_s':a,'candidate_update_s':c,'observed_update_seconds_saved':a-c,
            'observed_original_over_candidate_update_time':a/c,
            'original_program_process_wall_s':original['run']['duration_s'],
            'candidate_program_process_wall_s':candidate['run']['duration_s'],
            'same_pinned_driver_saved_real_monotonic':True,'single_observation_only':True,
            'original_cli_includes_test_readout_candidate_does_not':True,
            'cli_wall_ratio_not_computed':True,'bp_comparison':False}


def execute(args,pins,record,original,original_raw,delta_raw):
    """The only model-calling branch; exact official helpers, one update call."""
    need(not any(n=='weightcode' or n.startswith('weightcode.') for n in sys.modules),'No previously imported WeightCode')
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[name]='4'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    resources=cgroup_snapshot();record['cgroup_before_execution']=resources
    need(resources['cpu.max']=='400000 100000' and resources['memory.max']=='8589934592',
         'Exact same four-CPU 8 GiB physical cgroup')
    source=args.out/'verified_source'
    record['execution_source_files']=verify_source(args.source_root,pins,source)
    sys.path.insert(0,str(source))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256,save_params
    from weightcode.examples.replay import stage_student,session_limits,recorded_experience_sha256
    from weightcode.harness.seqskill import scan_experience
    from weightcode.harness.program import (ProgramProblem,Update,load_deltas,stage_inputs,run_update,write_derived_patch)
    from weightcode.patch import apply_patch
    from weightcode.sandbox.program import ProgramSandbox,PROGRAM_WALL_S
    need(np.__version__=='2.3.5' and PROGRAM_WALL_S==300.0,'Same prepared NumPy and official program wall budget')
    sandbox=ProgramSandbox(python=Path(sys.executable),memory_bytes=8*2**30,threads=4,bwrap=args.bwrap)
    need(sandbox.as_dict()==original['sandbox'],'Exact original sandbox/driver/interpreter identity')
    record['environment']={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
                           'numpy':np.__version__,'sandbox':sandbox.as_dict(),
                           'thread_environment':{n:os.environ[n] for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}}
    hf=args.hf_root;session=hf/'records/sessions'/SESSION
    instance=load_instance(hf/'weights/instances'/INSTANCE)
    need(instance.forward_sha256==FORWARD_SHA,'Actual loaded forward identity')
    parent_sha=params_sha256(instance.params)
    record['parent_params_sha256']=parent_sha
    write_json(args.out/'PARENT_PARAMETER_IDENTITY.json',{'canonical_sha256':parent_sha,'tensors':tensors_identity(instance.params)})
    limits=session_limits(session)
    # Rebuild the completed original from its raw deltas, without any forward.
    original_deltas=load_deltas(args.original_deltas,instance.params)
    payload=original['run']['result']
    original_update=Update(deltas=original_deltas,hypothesis=payload['hypothesis'],
        predicted_effect=payload['predicted_effect'],record=original,deltas_path=args.original_deltas)
    original_patch_dir=args.out/'original_delta_reconstruction';original_patch_dir.mkdir()
    original_patch=write_derived_patch(original_update,instance.params,parent_sha,original_patch_dir)
    original_child=apply_patch(instance.params,original_patch,original_patch_dir,limits,parent_sha)
    need(original_child.child_sha256==CHILD_SHA and original_child.n_changed==257,
         'Actual original deltas reconstruct the fixed expected child')
    write_new(args.out/'ORIGINAL_UPDATE_RECORD.json',original_raw)
    write_new(args.out/'ORIGINAL_DELTAS.npz',delta_raw)
    record['original_delta_reconstruction']=original_child.summary()
    began=time.monotonic()
    experience=scan_experience(instance)
    record['experience_verification_seconds']=time.monotonic()-began
    record['host_experience_model_forward_recheck_performed']=True
    need(experience[1]['content_sha256']==recorded_experience_sha256(session),'Exact original SCAN experience content')
    write_json(args.out/'EXPERIENCE_RECORD.json',experience[1])
    student,experience_file,experience_record=stage_student(instance,args.out/'student',experience=experience)
    inputs=stage_inputs(args.out/'prechecked_inputs',student,experience_file,args.program)
    staged={'inputs_sha256':inputs,'program_file':args.program.name,'program_sha256':PROGRAM_SHA}
    need(program_independent_inputs(staged)==program_independent_inputs(original),
         'All staged non-program inputs equal the actual original bytes')
    record['staged_inputs_before_update']=inputs
    record['run_update_calls']=1
    began=time.monotonic()
    try:
        update=run_update(student,experience_file,args.program,args.out/'candidate_run',sandbox,wall_s=300.0)
    except ProgramProblem as exc:
        if exc.run is not None:write_json(args.out/'CANDIDATE_UPDATE_RECORD.json',exc.run)
        raise
    finally:
        record['run_update_host_wall_seconds']=time.monotonic()-began
    write_json(args.out/'CANDIDATE_UPDATE_RECORD.json',update.record)
    need(update.record['inputs_sha256']==inputs,'Actual update uses the prechecked exact staged inputs')
    patch_dir=args.out/'candidate_patch';patch_dir.mkdir()
    patch=write_derived_patch(update,instance.params,parent_sha,patch_dir)
    child=apply_patch(instance.params,patch,patch_dir,limits,parent_sha)
    saved=save_params(args.out/'CANDIDATE_CHILD.npz',child.child)
    identity={'canonical_schema':'weightcode.params_sha256.v0','canonical_sha256':saved,
              'tensors':tensors_identity(child.child),'patch_result':child.summary()}
    write_json(args.out/'CHILD_PARAMETER_IDENTITY.json',identity)
    record['candidate_child']=child.summary()
    record['candidate_child_npz_sha256']=digest(raw_read(args.out/'CANDIDATE_CHILD.npz'))
    record['candidate_deltas_npz_sha256']=digest(raw_read(update.deltas_path))
    record['delta_npz_file_bytes_equal_original']=raw_read(update.deltas_path)==delta_raw
    record['delta_tensor_bytes_equal_original']=arrays_bit_equal(update.deltas,original_deltas)
    record['all_child_tensor_bytes_equal_actual_original']=arrays_bit_equal(child.child,original_child.child)
    record['expected_child_and_257_changes_verified']=(saved==CHILD_SHA and child.child_sha256==CHILD_SHA and child.n_changed==257)
    record['same_inputs_except_program']=True
    record['timing_comparison']=compare_times(original,update.record)
    need(record['all_child_tensor_bytes_equal_actual_original'] and record['expected_child_and_257_changes_verified'],
         'Candidate must produce the same complete child bytes and exactly 257 changes')
    need(params_sha256(instance.params)==parent_sha,'Original in-memory parent unchanged')
    for name,module in tuple(sys.modules.items()):
        if (name=='weightcode' or name.startswith('weightcode.')) and getattr(module,'__file__',None):
            need(Path(module.__file__).resolve().is_relative_to(source),'Only fresh verified WeightCode source imported')
    record['verified_execution_source_unchanged']=verify_source(source,pins)==record['execution_source_files']
    need(record['verified_execution_source_unchanged'],'Execution source unchanged after update')
    record['cgroup_after_execution']=cgroup_snapshot()
    record['cgroup_cpu_seconds_during_execute']=cgroup_cpu_seconds(resources,record['cgroup_after_execution'])
    record['full_outer_wall_and_cpu_receipt_required_from_supervisor']=True
    record['execution_complete']=True


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--hf-root',type=Path,required=True)
    p.add_argument('--program',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--pins',type=Path,default=HERE/'REPLAY_INPUT_PINS.json')
    p.add_argument('--bwrap',type=Path,default=Path('/usr/bin/bwrap'))
    p.add_argument('--original-update-record',type=Path)
    p.add_argument('--original-deltas',type=Path)
    p.add_argument('--expected-original-update-record-sha256')
    p.add_argument('--expected-launcher-sha256')
    p.add_argument('--execute',action='store_true')
    args=p.parse_args(argv)
    for name in ('source_root','hf_root','program','out','pins','bwrap','original_update_record','original_deltas'):
        value=getattr(args,name)
        if value is not None:setattr(args,name,value.absolute())
    need(args.out.resolve()==args.out,'Canonical output path')
    for root in (args.source_root,args.hf_root):
        need(not args.out.is_relative_to(root) and not root.is_relative_to(args.out),'Isolated output outside immutable source/HF trees')
    args.out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();pins=None;input_rows=source_rows=None
    record={'schema':SCHEMA,'execute_requested':args.execute,'execution_complete':False,'preflight_complete':False,
        'run_update_calls':0,'test_readout_calls':0,'new_hepta80_calls':0,'llm_calls':0,
        'failure':None,'post_guard_failures':[],'original_session_run_modified':False,
        'expected_child_sha256':CHILD_SHA,'expected_changed_values':257,'program_wall_seconds':300.0,
        'outer_supervisor_seconds_required':1200,'automatic_retry':False}
    launcher_raw=raw_read(Path(__file__).absolute());launcher_sha=digest(launcher_raw)
    try:
        pins_raw=raw_read(args.pins);need(digest(pins_raw)==PINS_SHA,'Exact source/HF identity manifest')
        pins=decode(pins_raw)
        record['launcher_sha256']=launcher_sha;record['pins_sha256']=PINS_SHA
        if args.execute:need(args.expected_launcher_sha256==launcher_sha,'Externally pinned exact candidate launcher')
        source_rows=verify_source(args.source_root,pins)
        input_rows=verify_inputs(args,pins)
        original,original_raw,delta_raw=original_record(args,required=args.execute)
        record['source_identity']={'commit':pins['source_commit'],'tree':pins['source_tree'],'files':source_rows}
        record['hf_identity']={'revision':pins['hf_revision'],'files':input_rows}
        record['original_record_sha256']=None if original_raw is None else digest(original_raw)
        record['original_deltas_sha256']=None if delta_raw is None else digest(delta_raw)
        write_json(args.out/'CANDIDATE_EXECUTION_PLAN.json',record)
        record['preflight_complete']=True
        if args.execute:
            with (args.out/'HOST.stdout').open('x') as stdout,(args.out/'HOST.stderr').open('x') as stderr,\
                 contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                execute(args,pins,record,original,original_raw,delta_raw)
    except BaseException as exc:
        record['execution_complete']=False
        record['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        def guard(name,fn):
            try:need(fn(),name)
            except BaseException as exc:
                record['execution_complete']=False;record['preflight_complete']=False
                record['post_guard_failures'].append({'step':name,'type':type(exc).__name__,'message':str(exc)})
        guard('launcher_unchanged',lambda:raw_read(Path(__file__).absolute())==launcher_raw)
        if pins is not None:guard('pins_unchanged',lambda:digest(raw_read(args.pins))==PINS_SHA)
        if source_rows is not None:guard('original_source_unchanged',lambda:verify_source(args.source_root,pins)==source_rows)
        if input_rows is not None:guard('original_hf_and_program_unchanged',lambda:verify_inputs(args,pins)==input_rows)
        if record.get('original_record_sha256'):
            guard('actual_original_record_and_deltas_unchanged',lambda:
                digest(raw_read(args.original_update_record))==record['original_record_sha256']
                and digest(raw_read(args.original_deltas))==record['original_deltas_sha256'])
        if record.get('execution_source_files') is not None:
            guard('copied_execution_source_unchanged',lambda:
                verify_source(args.out/'verified_source',pins)==record['execution_source_files'])
        if record.get('cgroup_before_execution') and not record.get('cgroup_after_execution'):
            def remaining_cpu_receipt():
                record['cgroup_after_execution']=cgroup_snapshot()
                record['cgroup_cpu_seconds_during_execute']=cgroup_cpu_seconds(
                    record['cgroup_before_execution'],record['cgroup_after_execution'])
                return True
            guard('failure_path_cgroup_receipt',remaining_cpu_receipt)
        record['launcher_wall_seconds']=time.monotonic()-started
        passed=record['failure'] is None and not record['post_guard_failures']
        record['execution_complete']=bool(args.execute and passed and record['execution_complete'])
        record['preflight_complete']=bool(passed and record['preflight_complete'])
        code=0 if passed and (record['execution_complete'] or not args.execute and record['preflight_complete']) else 2
        try:write_json(args.out/'CANDIDATE_RESULT.json',record)
        except BaseException as exc:
            record['execution_complete']=False;code=2
            print(json.dumps({'unsaved_candidate_result':record,'write_error':repr(exc)},ensure_ascii=False),flush=True)
        print(json.dumps({'schema':SCHEMA,'execution_complete':record['execution_complete'],
            'preflight_complete':record['preflight_complete'],'run_update_calls':record['run_update_calls'],
            'same_complete_child':record.get('all_child_tensor_bytes_equal_actual_original',False),
            'timing':record.get('timing_comparison'),'failure':record['failure'],
            'post_guard_failures':record['post_guard_failures'],'exit':code},ensure_ascii=False),flush=True)
    return code


if __name__=='__main__':raise SystemExit(main())
