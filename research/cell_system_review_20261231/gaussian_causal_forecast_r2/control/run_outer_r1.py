"""Create-only qualification; authoritative provider/host exit is separately required."""
import argparse
import encodings.cp437
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frozen_io_r1 import MIB,need,read,pin,sha,strict,identity,input_guard,inventory,write,write_json,close_zip,sync_dir
from linux_supervision_r1 import HeldChild
from runtime_guard_r1 import isolate
START=time.monotonic()
CANCELLED=None
CUSTODY=False
ROOT=None
OWNED=False


def cancel(number,frame):
    global CANCELLED
    CANCELLED=number


def wall():
    need(time.monotonic()-START<205,'outer custody deadline inside 210s ceiling')
    need(CANCELLED is None or CUSTODY,'original cancellation')


def running_bounds():
    wall()
    count=total=logs=0
    for folder in ('evidence','custody'):
        for path in (ROOT/folder).rglob('*'):
            try:info=path.lstat()
            except FileNotFoundError:continue
            need(not stat.S_ISLNK(info.st_mode),'no output symlinks')
            if stat.S_ISDIR(info.st_mode):continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink>=1 and info.st_size<=3*MIB,'bounded active output')
            count+=1;total+=info.st_size
            if path.name in ('stdout.bin','stderr.bin'):logs+=info.st_size
    need(count<=1024 and total<=16*MIB and logs<=2*MIB,'raw/count/log limits')


def prepare(args):
    global ROOT,OWNED
    source=Path(args.prepared_inputs).resolve(strict=True)
    raw=read(source/'EXECUTION_BINDING_R1.private.json')
    need(sha(raw)==args.binding_sha256,'exact initial binding')
    binding=strict(raw)
    need(binding['schema']=='gaussian-forecast.execution-binding.r1'
         and binding['status']=='frozen_reviewed_for_one_execution','reviewed binding required')
    input_guard(source,binding,args.binding_sha256)
    ROOT=Path(args.execution_root)
    need(ROOT.is_absolute() and not ROOT.exists() and not ROOT.is_symlink()
         and ROOT.parent.is_dir(),'create-only absolute execution root')
    need(str(ROOT)==binding['execution_root'],'exact frozen execution root')
    ROOT.mkdir(mode=0o700)
    OWNED=True
    for name in ('inputs','evidence','custody','empty_bytecode'):
        (ROOT/name).mkdir(mode=0o700)
    for name,row in binding['files'].items():
        path=ROOT/'inputs'/name
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        write(path,pin(source/name,row))
    write(ROOT/'inputs'/'EXECUTION_BINDING_R1.private.json',raw)
    input_guard(source,binding,args.binding_sha256)
    input_guard(ROOT/'inputs',binding,args.binding_sha256)
    need(binding['python']['path']==sys.executable,'exact executable invocation spelling')
    pin(binding['python']['path'],binding['python'],64*MIB,runtime=True)
    pin(binding['linker']['path'],binding['linker'],64*MIB,runtime=True)
    protocol=strict(read(ROOT/'inputs'/'EXECUTION_PROTOCOL_R1.json'))
    need(protocol['schema']=='gaussian-forecast.execution-protocol.r1'
         and protocol['foreign_buffer_exports']==[['f0',19329]]
         and protocol['native_calls']==46 and protocol['source_protocol_sha256']==
         'a75188de42c34505d2e53f8652ccf3b351d8a4befb11dc53d0f176577cc1c2dd','execution contract')
    write_json(ROOT/'custody'/'OUTER_INTENT.private.json',{'binding_sha256':args.binding_sha256,
        'source_protocol_sha256':protocol['source_protocol_sha256'],'worker_wall_seconds':180,
        'outer_wall_seconds':205,'provider_wall_seconds':210,'per_native_child_seconds':2,
        'native_calls_planned':46,'automatic_retries':0,
        'per_process_limits_not_aggregate_descendant_isolation':True,
        'provider_or_host_authoritative_exit0_required':True})
    need(time.monotonic()-START<15,'bounded setup before sole worker')
    return binding


def validate_worker(binding,args,terminal):
    need(terminal['returncode']==0 and terminal['leader_reaped'] and terminal['group_observed_empty'],
         'original worker terminal')
    need(not any('FAILURE' in p.name for folder in ('evidence','custody')
                 for p in (ROOT/folder).rglob('*')),'original failure absent')
    result=strict(read(ROOT/'evidence'/'DRIVER_RESULT.json'))
    launcher=strict(read(ROOT/'custody'/'GUARDED_WORKER_RESULT.json'))
    need(launcher['success_pending_outer'] is True and launcher['driver_executions']==1
         and launcher['driver_error'] is None and launcher['after_guard_error'] is None,'guarded result')
    need(result['status']=='passed_pending_outer'
         and result['native_counts']=={'native_entered':46,'native_returned':46}
         and result['positive_native']==12 and result['negative_native']==34
         and len(result['cases'])==46,'all native counts')
    for name,count in (('assemble_program',1),('emit_program_machine',2),
                       ('compile_program_machine',1),('verify_program',5)):
        need(result['compiler_counts'][name+'_entered']==result['compiler_counts'][name+'_returned']==count,
             'all compiler counters')
    before=strict(read(ROOT/'custody'/'INPUT_ENVIRONMENT_BEFORE.private.json'))
    after=strict(read(ROOT/'custody'/'INPUT_ENVIRONMENT_AFTER.private.json'))
    need(before['payloads']==after['payloads']==binding['files']
         and before['compiler']==after['compiler'],'full source/compiler before-after')
    need(result['inputs_before']==result['inputs_after']==binding['files'],'driver source before-after')
    log_bytes=sum(path.stat().st_size for folder in ('evidence','custody')
                  for path in (ROOT/folder).rglob('*') if path.name in ('stdout.bin','stderr.bin'))
    for command in strict(read(ROOT/'evidence'/'LINK_COMMANDS.private.json')):
        for name in ('stdout','stderr'):
            captured=bytes.fromhex(command[name+'_hex'])
            need(command[name+'_complete'] is True and len(captured)==command[name+'_total_bytes'],
                 'complete original linker output')
            log_bytes+=len(captured)
    need(log_bytes<=2*MIB,'all raw logs including linker hex payloads')
    input_guard(ROOT/'inputs',binding,args.binding_sha256)
    return result


def execute(args):
    global CUSTODY
    isolate(args.parent_pid,210,require_new_session=False)
    for number in (signal.SIGTERM,signal.SIGINT):signal.signal(number,cancel)
    binding=None
    error=None
    terminal=result=None
    supervisor=None
    try:
        binding=prepare(args)
        supervisor=HeldChild(ROOT/'custody')
        argv=[binding['python']['path'],'-I','-S','-B','-X',
              'pycache_prefix='+str(ROOT/'empty_bytecode'),
              str(ROOT/'inputs'/'control'/'guarded_worker_r1.py'),
              '--root',str(ROOT),'--binding-sha256',args.binding_sha256,'--parent-pid',str(os.getpid())]
        terminal=supervisor.run(argv,ROOT,binding['child_environment'],180,running_bounds,cleanup_seconds=8)
        result=validate_worker(binding,args,terminal)
    except BaseException as exc:
        error={'type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
        traceback.print_exc()
        if not OWNED:
            raise
        # This invocation owns the newly created root even if preparation stopped.
        # Do not write to an existing or foreign root after a preflight refusal.
        for name in ('inputs','custody','evidence'):
            (ROOT/name).mkdir(mode=0o700,exist_ok=True)
        write_json(ROOT/'custody'/'FAILURE.outer.json',error)
    CUSTODY=True
    archive=None
    custody_error=None
    try:
        running_bounds()
        rows=[]
        for folder in ('inputs','custody','evidence'):
            rows.extend(folder+'/'+r['path'] for r in inventory(ROOT/folder,fsync=True))
        archive=close_zip(ROOT,ROOT/'CLOSED_RAW.zip',rows,wall)
        if binding is not None:
            input_guard(ROOT/'inputs',binding,args.binding_sha256)
            pin(binding['python']['path'],binding['python'],64*MIB,runtime=True)
            pin(binding['linker']['path'],binding['linker'],64*MIB,runtime=True)
    except BaseException as exc:
        custody_error={'type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
        traceback.print_exc()
    passed=error is None and custody_error is None and result is not None and CANCELLED is None
    receipt={'schema':'forecast.outer-result.r1',
        'status':'passed_pending_authoritative_exit' if passed else 'failed',
        'worker_exit':None if supervisor is None else supervisor.returncode,
        'worker_reaped':False if supervisor is None else supervisor.reaped,
        'worker_group_observed_empty':False if supervisor is None else supervisor.closed_group,
        'error':error,'custody_error':custody_error,
        'cancellation':CANCELLED,'archive':archive,'binding_sha256':args.binding_sha256,
        'native_counts':None if result is None else result['native_counts'],
        'wall_before_final_receipt_seconds':time.monotonic()-START,
        'CPU_self_seconds':time.process_time(),
        'CPU_children_seconds':resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
            +resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        'provider_or_host_original_exit0_and_complete_outputs_required':True,
        'automatic_retries':0,'escaping_descendant_isolation_qualified':False}
    write_json(ROOT/'OUTER_RESULT.json',receipt)
    # The externally recorded process exit remains decisive if this final guard fails.
    if binding is not None:
        input_guard(ROOT/'inputs',binding,args.binding_sha256)
        input_guard(Path(args.prepared_inputs).resolve(strict=True),binding,args.binding_sha256)
    running_bounds()
    sync_dir(ROOT)
    wall()
    need(passed,'qualification or custody failed')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--prepared-inputs',required=True)
    parser.add_argument('--execution-root',required=True)
    parser.add_argument('--binding-sha256',required=True)
    parser.add_argument('--parent-pid',type=int,required=True)
    args=parser.parse_args()
    try:
        execute(args)
    except BaseException:
        traceback.print_exc()
        raise SystemExit(1)
