"""Portable single-child owner for the fixed original full12 interval study.

Only the process group returned by this invocation's Popen may be signalled.
No procfs, subreaper or unknown-descendant isolation claim is made. The bound
scientific source uses audited standard-library code and creates no processes.
"""
import time
ENTRY_WALL = time.perf_counter()
import argparse
import ast
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import zipfile

ROOT = Path(__file__).parent
STORAGE = Path('/home/agent/wsp-20a6-storage')
STORAGE_DEVICE = 41
MIN_FREE = 2*1024**3
RESERVE_BYTES = 1024**2
RESERVE_DOMAIN = b'ctmc-full12-owner-receipt-reserve-v1'
RESERVE_SHA256 = 'e094dea66c76aee4c3e8f4539cc3c88f78bfdb50d001447d169f09c41efc0efb'
MAX_OUTPUT = 32*1024**2
PYTHON = Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python')
PYTHON_PIN = {'path':str(PYTHON),'bytes':31028464,
    'sha256':'23bc148d2b48964b621c5561ff2b81c1d9c7b717967a7491efbf12f4304882b5'}
COMPLETE_CPU = 60.
COMPLETE_WALL = 90.
CHILD_CPU_LIMIT = (55,56)
CHILD_WAIT_WALL = 75.
ALLOWED_IMPORTS = {'time','argparse','gzip','hashlib','json','math','pathlib','resource','struct','sys','fractions'}
EXPECTED_COUNTS = {
    'physical_exp_series':8,'uniformization_scalar_exp_series':1,
    'exp_included_terms':4617,'exp_tail_terms':9,'atan_series':2,'atan_included_terms':2048,
    'normal_cdf_series':64,'normal_cdf_included_terms':131072,'normal_cdf_tail_terms':64,
    'ideal_generator_constructions':3,'generator_entries_checked':3267,
    'matrix_multiplications':132,'matrix_dot_product_terms':4743684,
    'matrix_endpoint_integer_products':9487368,'uniformization_series':3,
    'uniformization_included_matrix_terms':99,'base_squarings':27,
    'semigroup_derived_multiplications':9,'tables_checked':12,'table_entries_checked':13068,
    'neural_forward':0,'backward':0,'optimizer_updates':0,'policy_value_dp':0,
    'candidate_models':0,'world_generation':0,'entropy_draws':0,
}


def need(condition,message):
    if not condition:
        raise RuntimeError(message)


def raw_pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def pin(path):
    return {'path':str(path),**raw_pin(Path(path).read_bytes())}


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def write_new(path,value):
    raw=json_bytes(value)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(path)


def finite_nonnegative(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0


def exact_gate(g):
    need(type(g['pass']) is bool,'boolean gate status')
    if 'value' in g:
        v,m=g['value'],g['maximum']
        vn,vd=int(v['numerator']),int(v['denominator'])
        mn,md=int(m['numerator']),int(m['denominator'])
        need(vn>=0 and vd>0 and mn>=0 and md>0,'nonnegative exact gate operands')
        need(g['pass']==(vn*md<=mn*vd),'gate exact rational comparison')
        need(finite_nonnegative(v['approx']) and finite_nonnegative(m['approx']),'finite approximate gate display')
    else:
        need(g['name']=='stored_entries_nonnegative' and type(g['negative_count']) is int and 0<=g['negative_count']<=1089,'nonnegative table gate schema')
        minimum=g['minimum'];den=int(minimum['denominator']);num=int(minimum['numerator'])
        need(den>0 and math.isfinite(minimum['approx']),'finite signed minimum')
        need(g['pass']==(g['negative_count']==0)==(num>=0),'stored nonnegative gate consistency')


def static_audit_science(path):
    source=path.read_text()
    tree=ast.parse(source,filename=str(path))
    imports=set()
    calls=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports.update(x.name.split('.')[0] for x in node.names)
        elif isinstance(node,ast.ImportFrom):
            need(node.level==0 and node.module is not None,'no relative dynamic science imports')
            imports.add(node.module.split('.')[0])
        elif isinstance(node,ast.Call):
            if isinstance(node.func,ast.Name):calls.append(node.func.id)
            elif isinstance(node.func,ast.Attribute):calls.append(node.func.attr)
    need(imports==ALLOWED_IMPORTS,'audited exact science import closure')
    prohibited={'Popen','run','system','fork','forkpty','posix_spawn','spawn','execv','execve','execl','execle','eval','exec','__import__'}
    # The file's own run() function is not subprocess.run; bind that AST fact.
    need(calls.count('run')==1,'single local scientific main call')
    prohibited.remove('run')
    need(not(set(calls)&prohibited),'no process creation or dynamic execution in science source')
    need(all(not(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='run') for n in ast.walk(tree)),'no attribute run process call')
    return {'imports':sorted(imports),'process_create_or_dynamic_exec_calls':[],
        'scope':'Static audit of the complete bound scientific source plus standard-library imports, not runtime proof of arbitrary dependency/unknown descendant isolation.'}


def owned_limit():
    resource.setrlimit(resource.RLIMIT_CPU,CHILD_CPU_LIMIT)


def alarm(signum,frame):
    raise TimeoutError('fixed owner direct-child wait wall bound')


def wait_owned(pid,seconds):
    old=signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,seconds)
    try:
        got,status,usage=os.wait4(pid,0)
        need(got==pid,'waited own direct child identity')
        return status,usage
    finally:
        signal.setitimer(signal.ITIMER_REAL,0.)
        signal.signal(signal.SIGALRM,old)


def expected_science_files():
    names={'INPUT_BINDINGS.json','PHYSICAL_REFERENCE.json','RESULT.json','COMPLETE_COST.json'}
    for d in (-1,0,1):
        names.add('GENERATOR_'+str(d)+'.json.gz')
        names.add('EXPONENTIAL_TRACE_'+str(d)+'.json.gz')
        for label in ('025','050','075','150'):
            names.add('TABLE_'+str(d)+'_'+label+'.json.gz')
    need(len(names)==22,'fixed complete artifact count')
    return names


def verify_complete(scientific,protocol,protocol_path,science_path):
    names={str(p.relative_to(scientific)) for p in scientific.rglob('*') if p.is_file()}
    need(names==expected_science_files(),'complete22 artifact set')
    result_path=scientific/'RESULT.json'
    result=json.loads(result_path.read_bytes())
    cost=json.loads((scientific/'COMPLETE_COST.json').read_bytes())
    protocol_pin=pin(protocol_path)
    need(result['source']==pin(science_path) and result['protocol']==protocol_pin,'result frozen source and protocol binding')
    need(result['input_bindings']==protocol['inputs'],'result full input binding')
    need(result['work']==cost['work']==EXPECTED_COUNTS==protocol['fixed_counts'],'fixed complete work')
    need(cost['status']=='COMPLETE' and cost['source']==pin(science_path) and cost['protocol']==protocol_pin,'complete cost source/protocol')
    result_raw=result_path.read_bytes()
    need(cost['result']=={**pin(result_path),'uncompressed_bytes':len(result_raw)},'complete cost result bytes')
    need(finite_nonnegative(cost['self_CPU_seconds']) and finite_nonnegative(cost['wall_from_entry_seconds']),'finite nonnegative child self snapshots')
    need(type(result['all_gates_pass']) is bool,'scientific gate boolean')
    need(len(result['physical_gates'])==16 and len(result['generators'])==3 and len(result['tables'])==12,'complete gate groups')
    for g in result['physical_gates']:exact_gate(g)
    need({g['drive'] for g in result['generators']}=={-1,0,1},'complete generators summary')
    for g in result['generators']:
        need(len(g['gates'])==2,'generator two interval gates')
        for x in g['gates']:exact_gate(x)
        need(g['all_gates_pass']==all(x['pass'] for x in g['gates']),'generator summary gates')
    expected={(d,a,b) for d in (-1,0,1) for a,b in ((1,4),(1,2),(3,4),(3,2))}
    observed=set()
    for t in result['tables']:
        observed.add((t['drive'],t['duration']['numerator'],t['duration']['denominator']))
        need(len(t['gates'])==5,'table five fixed gates')
        for g in t['gates']:exact_gate(g)
        need(t['all_gates_pass']==all(g['pass'] for g in t['gates']),'table gate aggregate')
    need(observed==expected,'all12 duration drive summaries')
    all_pass=(all(g['pass'] for g in result['physical_gates']) and all(g['all_gates_pass'] for g in result['generators']) and all(t['all_gates_pass'] for t in result['tables']))
    need(result['all_gates_pass']==all_pass,'whole gate aggregate')
    need(result['status']==('COMPLETE_ALL12_WITHIN_FIXED_INTERVAL_GATES' if all_pass else 'COMPLETE_WITH_FAILED_FIXED_GATES'),'truthful complete status')
    need(len(result['artifacts'])==20,'result binds20 nonreceipt scientific artifacts')
    artifact_names=set()
    total_raw=0
    for _,item in result['artifacts'].items():
        path=Path(item['path'])
        need(path.parent==scientific and path.name in names,'artifact own fixed output scope')
        raw=path.read_bytes()
        need({k:item[k] for k in ('path','bytes','sha256')}==pin(path),'artifact raw byte binding')
        decoded=gzip.decompress(raw) if path.suffix=='.gz' else raw
        need(item['uncompressed_bytes']==len(decoded),'artifact decoded byte count')
        total_raw+=len(decoded)
        artifact_names.add(path.name)
    need(artifact_names==names-{'RESULT.json','COMPLETE_COST.json'},'all scientific outputs bound')
    need(total_raw+len(result_raw)+(scientific/'COMPLETE_COST.json').stat().st_size<=MAX_OUTPUT,'uncompressed science evidence cap')
    binding=json.loads((scientific/'INPUT_BINDINGS.json').read_bytes())
    need(binding['inputs']==protocol['inputs'] and binding['science_source']==pin(science_path) and binding['protocol']==protocol_pin,'input binder receipt')
    for item in protocol['inputs'].values():need(pin(Path(item['path']))==item,'original input unchanged after child')
    return {'complete_evidence':True,'qualification_pass':all_pass,'result':pin(result_path),
        'child_complete_cost':pin(scientific/'COMPLETE_COST.json'),'science_artifact_count':22,
        'science_uncompressed_bytes':total_raw+len(result_raw)+(scientific/'COMPLETE_COST.json').stat().st_size,
        'science_stored_bytes':sum((scientific/n).stat().st_size for n in names),
        'table_passes':sum(t['all_gates_pass'] for t in result['tables']),
        'table_failures':sum(not t['all_gates_pass'] for t in result['tables'])}


def create_archive(out,protocol,protocol_path,science_path):
    archive=out/'COMPLETE_OR_PREFIX_EVIDENCE.zip'
    paths=[p for p in out.rglob('*') if p.is_file() and p.name!='.emergency_receipt_reserve']
    need(archive not in paths and not archive.exists(),'new immutable archive')
    entries=[('execution/'+str(path.relative_to(out)),path) for path in sorted(paths)]
    entries += [('frozen/run_interval_once.py',Path(__file__)),
        ('frozen/interval_table_gate.py',science_path),('frozen/PROTOCOL_FROZEN.json',protocol_path)]
    entries += [('inputs/'+key+'/'+Path(item['path']).name,Path(item['path'])) for key,item in sorted(protocol['inputs'].items())]
    need(len({name for name,_ in entries})==len(entries),'unique archive member names')
    expected={name:raw_pin(path.read_bytes()) for name,path in entries}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,path in entries:z.write(path,name)
    with archive.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(archive,'r') as z:
        need(z.namelist()==[name for name,_ in entries],'complete archive member order')
        for name,_ in entries:
            # zipfile.read verifies the entire member CRC; SHA independently binds the original bytes.
            need(raw_pin(z.read(name))==expected[name],'archive member CRC/SHA bytes '+name)
    return {**pin(archive),'all_member_reads_crc_sha256_verified':True,
        'verified_member_count':len(entries),'closed_file_fsync_passed':True,'members':expected}


def main():
    record={'schema':'ctmc-full12-portable-owner-v1','status':'FAILED_BEFORE_LAUNCH','child_launched':False,
        'child_reaped':False,'complete_evidence':False,'qualification_pass':False,'errors':[],
        'cost_scope':'Whole owner RUSAGE_SELF plus exact waited direct child; not an unknown descendant family proof.',
        'wall_scope':'First time call after importing time through complete archive and owner acceptance; final owner receipt write/print tail recorded separately if possible.',
        'process_scope':'Audited scientific source creates no processes. Only this owner Popen-returned process group is eligible for cleanup. No procfs/subreaper used.'}
    out=None;out_owned=False;reserve=None;proc=None;usage=None;status=None
    protocol=None;protocol_path=None;science_path=None
    try:
        if sys.flags.optimize!=0:raise RuntimeError('require sys.flags.optimize == 0')
        parser=argparse.ArgumentParser()
        parser.add_argument('--protocol',type=Path,required=True)
        parser.add_argument('--out',type=Path,required=True)
        args=parser.parse_args()
        protocol_path=args.protocol;out=args.out
        protocol_raw=protocol_path.read_bytes();protocol=json.loads(protocol_raw)
        science_path=ROOT/'interval_table_gate.py'
        need(protocol['review_status']=='APPROVED_FIXED_METHOD','execution not approved')
        need(protocol['owner_source']==pin(Path(__file__)) and protocol['science_source']==pin(science_path),'frozen source pins')
        need(protocol['method_id']=='ctmc-original-full12-rational-interval-v1','fixed method')
        need(protocol['fixed_counts']==EXPECTED_COUNTS,'fixed owner counts')
        need(protocol['output_path']==str(out),'fixed single output path')
        need(protocol['resources']=={'storage_root':str(STORAGE),'storage_device':41,'minimum_free_bytes':MIN_FREE,
            'reserve_bytes':RESERVE_BYTES,'complete_CPU_seconds':60,'complete_wall_seconds':90,
            'reserve_generator':'SHAKE256','reserve_domain_ascii':RESERVE_DOMAIN.decode(),
            'reserve_sha256':RESERVE_SHA256,'reserve_minimum_allocated_bytes':RESERVE_BYTES,
            'direct_child_CPU_rlimit':[55,56],'direct_child_wait_wall_seconds':75,
            'max_scientific_starts':1,'max_uncompressed_science_bytes':MAX_OUTPUT,
            'python':str(PYTHON),'python_version':'3.12.16','python_flags':['-I','-B']},'fixed resource envelope')
        need(tuple(sys.version_info[:3])==(3,12,16) and Path(sys.executable).resolve()==PYTHON.resolve(),'bound Python environment')
        record['python_executable_before']=pin(PYTHON)
        need(protocol['python_executable']==record['python_executable_before']==PYTHON_PIN,'complete Python executable prelaunch identity')
        need(STORAGE.stat().st_dev==STORAGE_DEVICE,'explicit storage device')
        need(out.parent.resolve()==ROOT.resolve() and out.parent.resolve().is_relative_to(STORAGE.resolve()),'owned source/output root')
        need(not out.exists(),'existing execution identity must not be reused')
        free=shutil.disk_usage(STORAGE).free
        need(free>=MIN_FREE+RESERVE_BYTES,'2GiB plus emergency reserve free before setup')
        need(out.parent.stat().st_dev==STORAGE_DEVICE,'output alias targets storage device')
        record['preflight']={'free_bytes':free,'storage_device':STORAGE_DEVICE,'storage_root':str(STORAGE)}
        record['static_science_audit']=static_audit_science(science_path)
        for item in protocol['inputs'].values():need(pin(Path(item['path']))==item,'input identity before launch')
        out.mkdir();out_owned=True
        (out/'logs').mkdir()
        with (out/'PROTOCOL_FROZEN_COPY.json').open('xb') as f:f.write(protocol_raw)
        reserve=out/'.emergency_receipt_reserve'
        expected_reserve=hashlib.shake_256(RESERVE_DOMAIN).digest(RESERVE_BYTES)
        need(raw_pin(expected_reserve)=={'bytes':RESERVE_BYTES,'sha256':RESERVE_SHA256},'fixed SHAKE reserve content')
        with reserve.open('xb') as f:
            f.write(expected_reserve);f.flush();os.fsync(f.fileno())
        need(reserve.read_bytes()==expected_reserve,'reserved receipt bytes actually retained')
        allocated=reserve.stat().st_blocks*512
        need(allocated>=RESERVE_BYTES,'reserve must allocate at least one MiB of blocks')
        record['reserve']=pin(reserve)
        record['reserve_allocated_bytes']=allocated
        env=dict(os.environ)
        env.update({'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
        command=[str(PYTHON),'-I','-B',str(science_path),'--protocol',str(protocol_path),'--out',str(out/'scientific')]
        record['command']=command
        with (out/'logs'/'stdout.raw').open('xb') as stdout,(out/'logs'/'stderr.raw').open('xb') as stderr:
            proc=subprocess.Popen(command,cwd=str(ROOT),env=env,stdout=stdout,stderr=stderr,
                start_new_session=True,preexec_fn=owned_limit)
            record['child_launched']=True;record['pid']=proc.pid
            start=time.perf_counter()
            try:
                status,usage=wait_owned(proc.pid,CHILD_WAIT_WALL)
                record['child_reaped']=True
                proc.returncode=os.waitstatus_to_exitcode(status)
            finally:
                record['direct_wait_wall_seconds']=time.perf_counter()-start
        record['child_exit_code']=proc.returncode
        need(record['child_reaped'] and proc.returncode==0,'child did not complete normally')
        record.update(verify_complete(out/'scientific',protocol,protocol_path,science_path))
        need(protocol_path.read_bytes()==protocol_raw,'frozen protocol unchanged')
        need(protocol['science_source']==pin(science_path) and protocol['owner_source']==pin(Path(__file__)),'source unchanged')
        record['python_executable_after']=pin(PYTHON)
        need(record['python_executable_after']==protocol['python_executable']==PYTHON_PIN,'complete Python executable postchild identity')
        record['status']='COMPLETE_FIXED_METHOD_QUALIFIED' if record['qualification_pass'] else 'COMPLETE_FIXED_METHOD_GATES_FAILED'
    except BaseException as exc:
        record['errors'].append({'phase':'setup_or_child_or_receipt_validation','type':type(exc).__name__,'message':str(exc)})
        record['status']='FAILED_NOT_COMPLETE'
        record['complete_evidence']=False
        record['qualification_pass']=False
    finally:
        if proc is not None and not record['child_reaped']:
            try:
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                status,usage=wait_owned(proc.pid,5.)
                record['child_reaped']=True
                proc.returncode=os.waitstatus_to_exitcode(status)
                record['child_exit_code']=proc.returncode
            except BaseException as exc:
                record['errors'].append({'phase':'owned_child_cleanup','type':type(exc).__name__,'message':str(exc)})
                record['status']='FAILED_UNREAPED_OWN_CHILD'
                record['complete_evidence']=False;record['qualification_pass']=False
        if reserve is not None and out_owned:
            try:
                if reserve.exists():reserve.unlink()
                record['reserve_released']=True
            except BaseException as exc:
                record['errors'].append({'phase':'receipt_reserve_release','type':type(exc).__name__,'message':str(exc)})
                record['complete_evidence']=False;record['qualification_pass']=False
                record['status']='FAILED_RESERVE_RELEASE'
        if out_owned and protocol is not None and science_path is not None:
            try:
                write_new(out/'PRE_ARCHIVE_STATUS.json',record)
                record['archive']=create_archive(out,protocol,protocol_path,science_path)
            except BaseException as exc:
                record['errors'].append({'phase':'complete_or_prefix_archive','type':type(exc).__name__,'message':str(exc)})
                record['status']='FAILED_EVIDENCE_RETENTION'
                record['complete_evidence']=False;record['qualification_pass']=False
        own=resource.getrusage(resource.RUSAGE_SELF)
        owner_cpu=own.ru_utime+own.ru_stime
        child_cpu=None if usage is None else usage.ru_utime+usage.ru_stime
        total_cpu=None if child_cpu is None and record['child_launched'] else owner_cpu+(child_cpu or 0.)
        wall=time.perf_counter()-ENTRY_WALL
        record['owner_CPU_seconds']=owner_cpu
        record['waited_child_CPU_seconds']=child_cpu
        record['complete_accounted_CPU_seconds']=total_cpu
        record['wall_seconds_through_archive_and_validation']=wall
        record['costs_known']=finite_nonnegative(owner_cpu) and (not record['child_launched'] or finite_nonnegative(child_cpu))
        record['within_complete_budget']=record['costs_known'] and total_cpu<=COMPLETE_CPU and wall<=COMPLETE_WALL
        if not record['within_complete_budget']:
            record['status']='FAILED_COMPLETE_BUDGET_OR_UNKNOWN_COST'
            record['complete_evidence']=False;record['qualification_pass']=False
        record['owner_source']=pin(Path(__file__))
        if protocol_path is not None and protocol_path.exists():record['protocol']=pin(protocol_path)
        record['owner_scientific_start_count']=int(record['child_launched'])
        record['on_disk_receipt_scope']='Snapshot through complete archive and validation; acceptance additionally requires the emitted stdout tail gate and exit code 0. Do not promote this snapshot alone if final receipt writing or final tail budget fails.'
        record['receipt_write_success']=False
        record['output_directory_fsync_after_receipt_required']=True
        record['output_directory_fsync_after_receipt_passed']=False
        if out_owned:
            try:
                # The on-disk flag describes this attempted write; success is only printed after it returns.
                record['receipt_write_success']=True
                write_new(out/'EXTERNAL_COST.json',record)
                fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
                record['output_directory_fsync_after_receipt_passed']=True
            except BaseException as exc:
                record['receipt_write_success']=False
                record['status']='FAILED_OWNER_RECEIPT_WRITE'
                record['complete_evidence']=False;record['qualification_pass']=False
                record['errors'].append({'phase':'final_owner_receipt_or_directory_fsync','type':type(exc).__name__,'message':str(exc)})
        final_self=resource.getrusage(resource.RUSAGE_SELF)
        record['stdout_owner_CPU_including_first_receipt_write']=final_self.ru_utime+final_self.ru_stime
        record['stdout_wall_including_first_receipt_write']=time.perf_counter()-ENTRY_WALL
        # Do not turn a snapshot-budget PASS into a whole-owner PASS after an over-budget receipt tail.
        final_total=record['stdout_owner_CPU_including_first_receipt_write']+(child_cpu or 0.) if record['costs_known'] else None
        record['stdout_complete_CPU_including_first_receipt_write']=final_total
        if final_total is None or final_total>COMPLETE_CPU or record['stdout_wall_including_first_receipt_write']>COMPLETE_WALL:
            record['status']='FAILED_FINAL_RECEIPT_TAIL_BUDGET'
            record['complete_evidence']=False;record['qualification_pass']=False
        print(json.dumps(record,sort_keys=True,allow_nan=False),flush=True)
    return 0 if record['complete_evidence'] and record['within_complete_budget'] and record['receipt_write_success'] and record['output_directory_fsync_after_receipt_passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
