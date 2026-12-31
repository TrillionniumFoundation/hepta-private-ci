"""One independent synthetic binding/integration qualification; no actual NPZ."""
import copy
from io import BytesIO
import json
import os
from pathlib import Path
import resource
from types import SimpleNamespace
import time
from unittest.mock import patch
import numpy as np
import readonly_binding as binding
import readonly_experiment as experiment
import run_readonly_ledger as runner
from readonly_binding import BindingError,sha_bytes,strict_json
from ledger_model import canonical_json,state_wire
from envelope_ledger import empty
from synthetic_binding_fixture import fixture,digest

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'qualification_v1'
CASES=[];RUNS=[]
COUNTS={'cases_attempted':0,'cases_passed':0,'real_local_cli_subprocesses':0,
        'mock_cli_controls':0,'expected_exceptions':0,'actual_npz_reads':0,'actual_candidates':0,'model_forwards':0}


def make(name):
    base=OUT/name
    profile,expected,arrays,meta=fixture(base/'fixture')
    assert all(Path(row['path']).is_relative_to(base/'fixture') for row in profile['records'].values())
    audit=base/'audit';audit.mkdir(mode=0o700)
    result=runner.initial_result();result.update(synthetic_fixture=name,data_previously_exposed=False)
    RUNS.append(result)
    return base,profile,expected,arrays,meta,audit,result


def rewrite(profile,key,value):
    path=Path(profile['records'][key]['path'])
    data=canonical_json(value)+b'\n';path.write_bytes(data)
    profile['records'][key].update(bytes=len(data),sha256=sha_bytes(data))


def expect(error,call):
    try:call()
    except Exception as exc:
        assert isinstance(exc,error),(type(exc).__name__,str(exc))
        COUNTS['expected_exceptions']+=1
        return {'type':type(exc).__name__,'message':str(exc)}
    raise AssertionError('expected rejection did not occur')


def full_synthetic_run():
    _,p,ctx,arrays,_,audit,r=make('full_synthetic')
    runner.execute_profile(p,ctx,audit,r)
    assert r['status']=='passed' and r['bound_bytes_unchanged']
    assert r['npz_decode_attempts']==r['npz_decode_completions']==1
    assert r['array_decode_attempts']==r['array_decode_completions']==r['array_identity_qualified']==['C','D']
    assert r['decoded_array_nbytes']==arrays['C'].nbytes+arrays['D'].nbytes
    assert r['batch_preparations_attempted']==r['batch_preparations_completed']==6
    assert len(r['cli_calls'])==3 and all(row['successful_call'] for row in r['cli_calls'])
    assert r['executed_cli_operations']==12 and len(r['comparisons'])==11
    assert r['all_exact_comparisons_passed'] and r['decoded_arrays_unchanged_and_readonly']
    assert len(r['npz_raw_hash_attempts'])==len(r['npz_raw_hash_completions'])==6
    assert all((x.stat().st_mode&0o777)==0o600 for x in audit.iterdir() if x.is_file())
    COUNTS['real_local_cli_subprocesses']+=3
    return {'six_summaries':True,'three_real_cli':True,'operations':12,'comparisons':11,'all_artifacts_private':True}


def bad_file_digest():
    _,p,ctx,_,_,audit,r=make('bad_file_digest')
    p['records']['input_npz']['sha256']='f'*64
    error=expect(BindingError,lambda:runner.execute_profile(p,ctx,audit,r))
    assert r['npz_decode_attempts']==0 and r['status']=='failed'
    assert 'input_npz' in r['binding_errors_before'] and 'input_npz' in r['binding_errors_after']
    return error


def wrong_metadata(kind):
    _,p,ctx,_,meta,audit,r=make('wrong_'+kind)
    if kind=='input':
        changed=copy.deepcopy(meta['original_manifest']);changed['input_sha256']='f'*64
        rewrite(p,'original_manifest',changed)
    elif kind=='parent':
        changed=copy.deepcopy(meta['global_manifest']);changed['parent_id']='f'*64
        rewrite(p,'global_manifest',changed)
    elif kind=='basis':
        changed=copy.deepcopy(meta['global_manifest']);changed['coefficient_arrays']['w']['sha256']='f'*64
        rewrite(p,'global_manifest',changed)
    elif kind=='rows':p['rows']=list(reversed(p['rows']))
    elif kind=='context':p['context_value_sha256']='f'*64
    else:raise AssertionError(kind)
    error=expect(BindingError,lambda:runner.execute_profile(p,ctx,audit,r))
    assert r['npz_decode_attempts']==0
    assert all('process_attempted' not in row for row in r.get('cli_calls',[]))
    return error


def malformed_arrays():
    _,p,_,arrays,_,_,_=make('array_cases')
    details=[]
    for kind in ('shape','dtype','nonfinite_C','nonfinite_D','array_sha','extra_member'):
        current={k:v.copy() for k,v in arrays.items()};profile=copy.deepcopy(p)
        if kind=='shape':current['C']=np.zeros((7,3),dtype='<f8')
        elif kind=='dtype':current['C']=current['C'].astype('<f4')
        elif kind=='nonfinite_C':current['C'][0,0]=np.nan
        elif kind=='nonfinite_D':current['D'][0,0]=np.inf
        elif kind=='array_sha':profile['array_records']['C']['sha256']='f'*64
        elif kind=='extra_member':current['unbound']=np.zeros(1,dtype='<f8')
        blob=BytesIO();np.savez_compressed(blob,**current)
        r=runner.initial_result();r['synthetic_array_control']=kind;RUNS.append(r)
        error=expect(BindingError,lambda:binding.load_cd(blob.getvalue(),profile,r))
        assert r['npz_decode_attempts']==1 and r['npz_decode_completions']==0
        if kind=='extra_member':assert r['array_decode_attempts']==[]
        elif kind=='nonfinite_D':assert r['array_identity_qualified']==['C'] and r['array_decode_completions']==['C','D']
        else:assert r['array_decode_attempts']==['C']
        details.append({'kind':kind,'error':error,'partial_counts':r})
    return {'controls':len(details),'details':details}


def final_identity_failures():
    _,p,ctx,_,_,audit,r=make('late_missing')
    def remove_bound(*args):
        Path(p['records']['input_manifest']['path']).unlink()
        Path(p['records']['original_protocol']['path']).unlink()
    with patch.object(experiment,'run_experiment',side_effect=remove_bound):
        runner.execute_profile(p,ctx,audit,r)
    assert r['status']=='failed' and not r['bound_bytes_unchanged']
    assert set(r['binding_errors_after'])=={'input_manifest','original_protocol'}
    assert r['file_hashes_attempted']==2*len(p['records'])
    assert r['bindings_after']['global_manifest'] is not None
    return {'final_checks_continue_after_missing_files':True,'error_keys':sorted(r['binding_errors_after']),
            'npz_decode_completions':r['npz_decode_completions'],'experiment_mocked':True}


def alias_accounting():
    folder=OUT/'aliases';folder.mkdir()
    path=folder/'source.json';data=b'{"synthetic":true}\n';path.write_bytes(data)
    record={'path':str(path),'bytes':len(data),'sha256':sha_bytes(data)}
    r=runner.initial_result();RUNS.append(r)
    seen,_,errors=binding.scan({'a':record,'b':dict(record)},r)
    assert not errors and seen['a']==seen['b'] and r['file_hashes_attempted']==1
    assert r['binding_key_count']==2 and r['distinct_binding_pathnames']==1
    bad=dict(record,sha256='f'*64);other=runner.initial_result();RUNS.append(other)
    _,_,errors=binding.scan({'a':record,'b':bad},other)
    assert len(errors)==2 and other['instrumented_binding_read_bytes']==0
    return {'alias_one_read':True,'conflicting_alias_rejected_before_read':True}


def cli_fixture(name):
    _,p,_,_,meta,audit,r=make(name)
    ctx=binding.metadata_context(meta,p)
    r['setup_empty_trace']={};state=empty(ctx,trace=r['setup_empty_trace'])
    return audit,r,state_wire(state)


def cli_launch_failure():
    audit,r,state=cli_fixture('launch_failure')
    with patch.object(experiment.subprocess,'Popen',side_effect=OSError('synthetic launch failure')):
        error=expect(OSError,lambda:experiment.call_cli('FAIL_LAUNCH',state,[],audit,r))
    row=r['cli_calls'][0]
    assert row['process_attempted'] and not row['process_started'] and not row['terminal_received']
    assert not row['successful_call'] and 'stdout' in row and 'stderr' in row
    COUNTS['mock_cli_controls']+=1
    return {'mocked':True,'error':error,'partial_row':row}


class FailedProcess:
    pid=0
    returncode=7
    def communicate(self,timeout=None):return b'',b'synthetic subprocess failure'
    def poll(self):return self.returncode


def cli_exit_failure():
    audit,r,state=cli_fixture('exit_failure')
    with patch.object(experiment.subprocess,'Popen',return_value=FailedProcess()):
        error=expect(BindingError,lambda:experiment.call_cli('FAIL_EXIT',state,[],audit,r))
    row=r['cli_calls'][0]
    assert row['process_started'] and row['terminal_received'] and row['exit_code']==7
    assert not row['successful_call'] and row['stderr']['bytes']>0
    COUNTS['mock_cli_controls']+=1
    return {'mocked':True,'error':error,'partial_row':row}


def cli_bad_output():
    audit,r,state=cli_fixture('bad_cli_output')
    class GoodProcess(FailedProcess):
        returncode=0
        def communicate(self,timeout=None):return b'',b''
    def fake_launch(command,**kwargs):
        target=Path(command[command.index('--output')+1])
        experiment.private_write(target,canonical_json({'schema':'hepta.affine-ledger.cli-result.v1',
            'status':'completed','input_sha256':'f'*64,'events':[]}))
        return GoodProcess()
    with patch.object(experiment.subprocess,'Popen',side_effect=fake_launch):
        error=expect(BindingError,lambda:experiment.call_cli('BAD_OUTPUT',state,[],audit,r))
    row=r['cli_calls'][0]
    assert row['terminal_received'] and row['exit_code']==0 and row['output_parse_completed']
    assert not row['successful_call']
    COUNTS['mock_cli_controls']+=1
    return {'mocked':True,'error':error,'partial_row':row}


def comparison_failure():
    r=runner.initial_result();RUNS.append(r)
    error=expect(BindingError,lambda:experiment.exact_compare(r,'synthetic_wrong',[1],[2]))
    assert r['comparisons']==[{'name':'synthetic_wrong','completed':True,'equal':False}]
    return error


def no_overwrite():
    folder=OUT/'no_overwrite';folder.mkdir()
    sentinel=folder/'preserved.txt';sentinel.write_bytes(b'preserve')
    args=SimpleNamespace(out=folder,freeze=folder/'not-read.json',freeze_sha256='0'*64)
    error=expect(FileExistsError,lambda:runner.main(args))
    assert sentinel.read_bytes()==b'preserve' and len(list(folder.iterdir()))==1
    return error


def bootstrap_gates():
    base,p,ctx,_,_,_,r=make('bootstrap')
    pp=base/'profile.json';cp=base/'context.json'
    pp.write_bytes(canonical_json(p));cp.write_bytes(canonical_json(ctx))
    files={name:{'path':str(path),'bytes':path.stat().st_size,'sha256':sha_bytes(path.read_bytes())}
           for name,path in [('INPUT_BINDINGS_V1.json',pp),('CONTEXT_V1.json',cp)]}
    fp=base/'freeze.json';fp.write_bytes(canonical_json({'schema':'hepta.affine-ledger.readonly-freeze.v1',
        'qualification':{'passed':True},'files':files}))
    wrong=expect(BindingError,lambda:runner.bootstrap(fp,'f'*64,r))
    synthetic=expect(BindingError,lambda:runner.bootstrap(fp,sha_bytes(fp.read_bytes()),r))
    assert r['npz_raw_hash_attempts']==[] and r['npz_decode_attempts']==0
    return {'bad_freeze':wrong,'synthetic_profile_cannot_be_actual':synthetic}


def main():
    OUT.mkdir(mode=0o700,exist_ok=False)
    started,cpu=time.perf_counter(),time.process_time()
    definitions=[('synthetic_end_to_end',full_synthetic_run),('file_digest_before_decode',bad_file_digest),
       ('metadata_input',lambda:wrong_metadata('input')),('metadata_parent',lambda:wrong_metadata('parent')),
       ('metadata_basis',lambda:wrong_metadata('basis')),('metadata_rows',lambda:wrong_metadata('rows')),
       ('metadata_context',lambda:wrong_metadata('context')),('array_decode_guards',malformed_arrays),
       ('final_failure_collection',final_identity_failures),('alias_accounting',alias_accounting),
       ('CLI_launch_partial',cli_launch_failure),('CLI_exit_partial',cli_exit_failure),
       ('CLI_output_identity',cli_bad_output),('exact_comparison_failure',comparison_failure),
       ('no_output_overwrite',no_overwrite),('source_profile_bootstrap',bootstrap_gates),
       ('duplicate_JSON_keys',lambda:expect(BindingError,lambda:strict_json(b'{"x":1,"x":2}')))]
    for name,fn in definitions:
        COUNTS['cases_attempted']+=1
        try:
            details=fn();CASES.append({'name':name,'status':'passed','details':details});COUNTS['cases_passed']+=1
        except Exception as exc:CASES.append({'name':name,'status':'failed','type':type(exc).__name__,'error':str(exc)})
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    report={'schema':'hepta.affine-ledger.readonly-binding-qualification.v1',
        'status':'passed' if COUNTS['cases_passed']==len(definitions) else 'failed','cases':CASES,'counts':COUNTS,'runs':RUNS,
        'synthetic_archive_decode_attempts':sum(r.get('npz_decode_attempts',0) for r in RUNS),
        'synthetic_archive_decode_completions':sum(r.get('npz_decode_completions',0) for r in RUNS),
        'synthetic_npz_files_created':len(list(OUT.rglob('*.npz'))),
        'qualification_wall_seconds':time.perf_counter()-started,'qualification_self_cpu_seconds':time.process_time()-cpu,
        'waited_cli_cpu_seconds':child.ru_utime+child.ru_stime,'waited_cli_peak_rss_kib':child.ru_maxrss,
        'actual_npz_opened':0,'actual_candidate_constructions':0,'model_forwards':0,'network_distributed_experiments':0,
        'scope':'All fixtures were generated under qualification_v1; actual input profile NPZ paths were never opened.'}
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
