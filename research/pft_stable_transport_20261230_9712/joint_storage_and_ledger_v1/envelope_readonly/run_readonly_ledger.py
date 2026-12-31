"""One source-frozen read-only C/D instance. Actual execution is parent controlled."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import numpy as np
import readonly_binding as binding
import readonly_experiment as experiment
from readonly_binding import BindingError,strict_json,sha_bytes,metadata_context,load_cd,exact_columns,array_record
from ledger_model import canonical_json,context_wire

ROOT=Path(__file__).resolve().parent


def initial_result():
    return {'schema':'hepta.affine-ledger.readonly-result.v1','status':'failed','phases':[],
            'actual_candidate_constructions':0,'model_forwards':0,'optimizer_calls':0,
            'network_distributed_experiments':0,'new_basis_or_gauge_computations':0,
            'npz_decode_attempts':0,'npz_decode_completions':0,'npz_open_completed':0,
            'array_decode_attempts':[],'array_decode_completions':[],'array_identity_qualified':[],
            'npz_raw_hash_attempts':[],'npz_raw_hash_completions':[],'decoded_array_nbytes':0,
            'file_hashes_attempted':0,'file_hashes_completed':0,'instrumented_binding_read_bytes':0,
            'data_previously_exposed':True,'physical_io_bytes':None,'total_logical_io_bytes':None}


def execute_profile(profile,expected_context,out,result,extra_records=None):
    """The synthetic qualifier calls this with fixture-only records and small dimensions."""
    records=dict(profile['records'])
    for key,record in (extra_records or {}).items():
        if key in records:raise BindingError('duplicate source binding key')
        records[key]=record
    before={}
    try:
        retain=set(profile['metadata_keys'])|{'analytic_npz'}
        before,cache,errors=experiment.timed(result,'verify_all_input_and_source_bytes',lambda:binding.scan(records,result,retain))
        result['bindings_before']=before;result['binding_errors_before']=errors
        if errors:raise BindingError('input/source byte binding failed')
        meta={key:strict_json(cache[key]) for key in profile['metadata_keys']}
        context=experiment.timed(result,'metadata_context_cross_binding',lambda:metadata_context(meta,profile))
        wire=context_wire(context)
        if sha_bytes(canonical_json(wire))!=profile['context_value_sha256'] or wire!=expected_context:
            raise BindingError('frozen metadata-derived context mismatch')
        result['context_value_sha256']=profile['context_value_sha256']
        values=experiment.timed(result,'decode_only_C_D',lambda:load_cd(cache['analytic_npz'],profile,result))
        cache.clear()
        columns=experiment.timed(result,'exact_F64_to_Fraction_lines',lambda:exact_columns(values,result))
        experiment.run_experiment(context,columns,profile['shards'],profile['withdraw_shard'],out,result)
        result['decoded_arrays_unchanged_and_readonly']=all(
            not values[key].flags.writeable and array_record(values[key])==profile['array_records'][key] for key in ('C','D'))
        if not result['decoded_arrays_unchanged_and_readonly']:raise BindingError('decoded C/D bytes changed')
        result['status']='passed'
    finally:
        try:
            after,_,errors=binding.scan(records,result)
            result['bindings_after']=after;result['binding_errors_after']=errors
            result['bound_bytes_unchanged']=bool(before) and not errors and before==after
        except Exception as exc:
            result['bound_bytes_unchanged']=False
            result['final_binding_exception']={'type':type(exc).__name__,'message':str(exc)}
        if not result['bound_bytes_unchanged']:result['status']='failed'


def bootstrap(freeze_path,expected_sha,result):
    if freeze_path.is_symlink():raise BindingError('source freeze symlink')
    data=freeze_path.read_bytes()
    if sha_bytes(data)!=expected_sha:raise BindingError('source freeze identity')
    freeze=strict_json(data)
    if freeze.get('schema')!='hepta.affine-ledger.readonly-freeze.v1' or freeze.get('qualification',{}).get('passed') is not True:
        raise BindingError('qualified read-only source freeze required')
    records={}
    for name,entry in freeze['files'].items():
        path=Path(entry['path'])
        if not path.is_absolute() or '..' in path.parts:raise BindingError('unsafe source path')
        records['adapter_source:'+name]={k:entry[k] for k in ('path','bytes','sha256')}
    records['adapter_source_freeze']={'path':str(freeze_path),'bytes':len(data),'sha256':expected_sha}
    wanted={'adapter_source:INPUT_BINDINGS_V1.json','adapter_source:CONTEXT_V1.json'}
    observed,cache,errors=binding.scan({k:v for k,v in records.items() if k in wanted},result,wanted)
    if errors or set(cache)!=wanted:raise BindingError('frozen input/context profile unavailable')
    profile=strict_json(cache['adapter_source:INPUT_BINDINGS_V1.json'])
    context=strict_json(cache['adapter_source:CONTEXT_V1.json'])
    if profile.get('schema')!='hepta.affine-ledger.readonly-input-profile.v1' or profile.get('kind')!='actual-readonly':
        raise BindingError('actual readonly profile required')
    if profile['dimensions']!={'constraints':42,'selected':764,'feature':768} or profile['rows']!=list(range(4,768)):
        raise BindingError('actual fixed dimensions or selected rows changed')
    if profile['shards']!=[[0,11],[11,22],[22,32],[32,42]] or profile['withdraw_shard']!=1:
        raise BindingError('fixed logical shard plan changed')
    all_paths={Path(record['path']).resolve() for record in list(records.values())+list(profile['records'].values())}
    for module in (sys.modules[__name__],binding,experiment):
        if Path(module.__file__).resolve() not in all_paths:raise BindingError('executing adapter module is not frozen')
    for name in ('affine_exact','ledger_model','envelope_ledger'):
        if Path(sys.modules[name].__file__).resolve() not in all_paths:raise BindingError('executing ledger module is not frozen')
    result['freeze_sha256']=expected_sha
    return profile,context,records


def main(args):
    args.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    os.umask(0o077)
    started,cpu=time.perf_counter(),time.process_time()
    result=initial_result()
    try:
        if platform.python_version()!='3.12.16' or np.__version__!='2.3.5' or sys.byteorder!='little':
            raise BindingError('fixed local Python/NumPy/little-endian profile required')
        if len(os.sched_getaffinity(0))!=1 or any(os.environ.get(k)!='1' for k in
            ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')):
            raise BindingError('single CPU and thread profile required')
        profile,context,records=bootstrap(args.freeze,args.freeze_sha256,result)
        execute_profile(profile,context,args.out,result,records)
        result['npz_file_hashing_scope']={'distinct_npz_files':3,'binding_passes':2,
            'decoded_archives':result.get('npz_decode_completions',0),'decoded_arrays':result.get('array_identity_qualified',[])}
    except Exception as exc:
        result['status']='failed';result['error']={'type':type(exc).__name__,'message':str(exc)}
    usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
    result['internal_cost']={'wall_seconds':time.perf_counter()-started,'self_cpu_seconds':time.process_time()-cpu,
        'waited_cli_cpu_seconds':children.ru_utime+children.ru_stime,'self_peak_rss_kib':usage.ru_maxrss,
        'waited_cli_peak_rss_kib':children.ru_maxrss,'scope':'Nested after-import; use outer whole-child-tree record as primary cost.'}
    public=experiment.private_write(args.out/'READONLY_LEDGER_PUBLIC.json',
        (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())
    files=[]
    for path in sorted(args.out.iterdir()):
        if path.is_file():
            data=path.read_bytes();files.append({'name':path.name,'bytes':len(data),'sha256':sha_bytes(data),'mode':oct(path.stat().st_mode&0o777)})
    experiment.private_write(args.out/'READONLY_LEDGER_SEAL.json',
        canonical_json({'schema':'hepta.affine-ledger.readonly-seal.v1','status':result['status'],
                        'freeze_sha256':args.freeze_sha256,'files':files})+b'\n')
    print(json.dumps({'status':result['status'],'public':public}))
    return 0 if result['status']=='passed' else 2


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',type=Path,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--out',type=Path,required=True)
    raise SystemExit(main(parser.parse_args()))
