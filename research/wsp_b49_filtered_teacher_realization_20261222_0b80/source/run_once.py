"""One reviewed saved-input event; the main guard is the only execution entry.

The source closure is verified before its in-memory loading. No model, NumPy,
solver, evaluator, or scientific input is imported or read at module load.
"""
import time
CPU_ENTRY, WALL_ENTRY = time.process_time(), time.monotonic()
from pathlib import Path
from collections import Counter, defaultdict, deque
from fractions import Fraction
import dataclasses
import hashlib
import json
import math
import os
import re
import resource
import signal
import stat
import struct
import sys
import types
import zlib

ROOT = Path(__file__).absolute().parent
EVENT = 'wsp0b80-b49-fixed-teacher-g-precheck-once-v1'
REMOTE_ROOT = '/home/qian-qi/wsp0b80-b49-fixed-teacher-g-precheck-v1'
MODULES = ('bounded_io', 'exact_budget', 'teacher_support', 'predecessor_checks',
           'terminal_action_interval', 'qualification', 'precheck_inputs', 'precheck_pipeline')
SOURCE_NAMES = {name+'.py' for name in MODULES} | {'run_once.py', 'run_once.sh'}
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')
EXPECTED_RESOURCES = dict(single_cpu=True, nice=15, cpu_soft_seconds=20,
    cpu_hard_seconds=21, internal_wall_alarm_seconds=30,
    external_timeout_kill_seconds=35, H_timeout_seconds=45,
    address_space_bytes=512<<20, H_memory_bytes=640<<20, file_size_bytes=8<<20,
    total_input_bytes_including_sources_and_metadata=40<<20,
    one_expansion_bytes=16<<20, cumulative_expansion_bytes=256<<20,
    decompression_overlimit_probe_bytes=1, rational_bits=16384,
    preoperation_bits=32770, fraction_operations=1000000,
    total_output_bytes_including_lock_and_logs=32<<20,
    terminal_output_reserve_bytes=256<<10)
ACTIVE_CPU, ACTIVE_WALL = 18, 27
LOG_CAP = 256<<10
BOOT = dict(charged_bytes=0, actual_bytes=0, reads=[], current=None)
LOG = dict(bytes=0, stdout_bytes=0, stderr_bytes=0)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(',', ':'), allow_nan=False)+'\n').encode('utf-8')


class Console:
    """Precharge Python text/byte logs before writing the original pipe."""
    encoding, errors = 'utf-8', 'strict'
    def __init__(self, fd):
        self.fd, self.buffer = fd, self
    def write(self, value):
        raw = value.encode('utf-8') if type(value) is str else value
        need(type(raw) is bytes and LOG['bytes']+len(raw)<=LOG_CAP,
             'complete combined stdout/stderr pre-write cap')
        LOG['bytes'] += len(raw)
        LOG['stdout_bytes' if self.fd==1 else 'stderr_bytes'] += len(raw)
        view = memoryview(raw)
        while view:
            count = os.write(self.fd, view)
            need(count>0, 'complete original log descriptor write')
            view = view[count:]
        return len(value)
    def flush(self):
        return None  # write() has no userspace buffer.
    def fileno(self):
        return self.fd
    def isatty(self):
        return False


def emit(value):
    sys.stdout.buffer.write(encode(value)); sys.stdout.flush()


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (512<<20, 512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8<<20, 8<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expired(signum, _frame):
        raise TimeoutError('fixed event signal '+str(signum))
    for name in ('SIGALRM', 'SIGXCPU', 'SIGTERM', 'SIGINT'):
        signal.signal(getattr(signal, name), expired)
    signal.alarm(30)
    need(sys.flags.isolated and sys.flags.dont_write_bytecode,
         'isolated interpreter and disabled bytecode writes')
    need(sys.byteorder=='little' and all(os.environ.get(k)=='1' for k in THREADS),
         'fixed byte order and thread environment')
    sys.set_int_max_str_digits(10000)
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), 'one available CPU')
    os.sched_setaffinity(0, {min(allowed)})
    need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,
         'one actual CPU and inherited nice15 or lower priority')


def budget():
    need(time.process_time()<=ACTIVE_CPU and time.monotonic()-WALL_ENTRY<=ACTIVE_WALL,
         'active event budget; terminal time reserve remains separate')


def terminal_budget():
    need(time.process_time()<=20 and time.monotonic()-WALL_ENTRY<=30,
         'whole-process CPU and runner elapsed wall acceptance')


def raw_file(path, expected=None, *, cap=8<<20):
    """Startup only; charged in the same forty-MiB event input budget."""
    budget(); path=Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute startup path')
    for parent in (path,*path.parents):
        need(not parent.is_symlink(), 'no startup path symlink')
    fd=os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd); size=before.st_size
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
             0<=size<=cap and BOOT['charged_bytes']+size<=40<<20,
             'bounded regular complete startup extent')
        if expected is not None:
            need(type(expected) is dict and set(expected)=={'bytes','sha256'} and
                 type(expected['bytes']) is int and expected['bytes']==size and
                 type(expected['sha256']) is str and
                 re.fullmatch('[0-9a-f]{64}',expected['sha256']), 'startup expected identity')
        BOOT['charged_bytes']+=size
        BOOT['current']=dict(path=str(path), expected_bytes=size, actual_bytes=0)
        parts=[]; left=size
        while left:
            budget(); part=os.read(fd,min(left,65536)); need(bool(part),'complete startup read')
            BOOT['actual_bytes']+=len(part); BOOT['current']['actual_bytes']+=len(part)
            parts.append(part); left-=len(part)
        after=os.fstat(fd)
        need(all(getattr(before,k)==getattr(after,k) for k in
             ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')), 'stable startup descriptor')
    finally:
        os.close(fd)
    raw=b''.join(parts); got=identity(raw)
    need(expected is None or got==expected, 'complete startup SHA identity')
    BOOT['reads'].append(dict(path=str(path),**got)); BOOT['current']=None
    return raw


def unique_json(raw):
    def pairs(rows):
        result={}
        for key,value in rows:
            need(key not in result,'unique startup JSON keys'); result[key]=value
        return result
    def integer(text):
        need(len(text.lstrip('-'))<=4933,'bounded startup integer digits')
        return int(text)
    def floating(text):
        value=float(text); need(math.isfinite(value),'finite startup JSON number')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_int=integer,
        parse_float=floating,
        parse_constant=lambda _x: need(False,'finite startup JSON'))


def module_from_bytes(name, raw):
    need(name not in sys.modules,'no ambient scientific module reuse')
    module=types.ModuleType(name)
    module.__file__=str(ROOT/(name+'.py')); module.__package__=''
    sys.modules[name]=module
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    return module


def freeze_inputs(digest):
    need(re.fullmatch('[0-9a-f]{64}',digest) is not None, 'one frozen protocol SHA')
    raw=raw_file(ROOT/'PRECHECK_PROTOCOL_FROZEN.json',cap=2<<20)
    need(identity(raw)['sha256']==digest,'frozen protocol full SHA')
    protocol=unique_json(raw)
    need(protocol['status']=='FROZEN_REVIEWED_ONCE' and
         protocol['execution_authorized'] is True and protocol['event_key']==EVENT and
         protocol['root']==REMOTE_ROOT==str(ROOT), 'one explicitly reviewed event and root')
    need(type(protocol['resources']) is dict and all(
         type(protocol['resources'].get(k)) is type(v) and protocol['resources'][k]==v
         for k,v in EXPECTED_RESOURCES.items()), 'all original resource axes unchanged')
    sources=protocol['source_files']
    need(type(sources) is dict and set(sources)==SOURCE_NAMES, 'complete fixed ten-file source closure')
    buffers={name:raw_file(ROOT/name, sources[name],cap=1<<20) for name in sorted(sources)}
    ref=protocol['input_index']
    need(ref['path']==str(ROOT/'INPUT_INDEX_FROZEN.json'), 'one local frozen input-index path')
    raw=raw_file(ref['path'],{k:ref[k] for k in ('bytes','sha256')},cap=1<<20)
    index=unique_json(raw)
    return protocol,index,buffers


def snapshot(writer, reader, scope):
    ru=resource.getrusage(resource.RUSAGE_SELF)
    return dict(CPU_process_total=time.process_time(), CPU_since_runner_entry=time.process_time()-CPU_ENTRY,
        wall_since_runner_entry=time.monotonic()-WALL_ENTRY, max_RSS_KiB=ru.ru_maxrss,
        input_bytes_precharged=reader.bytes_read,
        input_bytes_completed_and_SHA_verified=sum(r['bytes'] for r in reader.log),
        expanded_bytes_produced=reader.expanded_bytes, artifact_bytes_precharged=writer.used,
        logs_bytes_precharged=LOG['bytes'], combined_output_bytes_precharged=writer.used+LOG['bytes'],
        open_audit_events=len(scope.opens))


def resource_pass(stats):
    return (stats['CPU_process_total']<=20 and stats['wall_since_runner_entry']<=30 and
        stats['input_bytes_precharged']<=40<<20 and stats['expanded_bytes_produced']<=256<<20 and
        stats['combined_output_bytes_precharged']<=32<<20)


def finalize(writer, reader, scope, work, ledger, result, digest):
    writer.budget=terminal_budget
    audit=dict(startup=BOOT, completed_reads=reader.log, opens=scope.opens,
        charged_input_bytes=reader.bytes_read, completed_input_bytes=sum(r['bytes'] for r in reader.log),
        input_charge_equals_actual_only_if_complete_reads=True,
        open_audit_cutoff='before IO_LEDGER and terminal files; later writes are in manifest/terminal',
        expanded_bytes_produced=reader.expanded_bytes, ledger=ledger)
    raw=encode(audit); need(len(raw)<=4<<20,'bounded complete I/O ledger serialization')
    compressor=zlib.compressobj(level=6,wbits=31)
    packed=compressor.compress(raw)+compressor.flush()
    need(len(packed)<=64<<10,'bounded compressed terminal I/O ledger')
    writer.save('IO_LEDGER.json.gz',packed,terminal=True)
    result.update(event_key=EVENT, protocol_sha256=digest,
        completed_analysis_requires_complete_terminal_and_durable_exit_zero=True,
        active_limits=dict(CPU=ACTIVE_CPU,wall=ACTIVE_WALL),
        exact_guarded_arithmetic=None if work is None else dict(
            operations=work.operations,max_value_bits=work.max_value_bits,
            max_pre_operation_bits=work.max_pre_bits,operation_cap=work.cap),
        guarded_arithmetic_does_not_count_every_Fraction_comparison=True)
    raw=encode(result); need(len(raw)<=48<<10,'compact aggregate result bound')
    result_ref=writer.save('RESULT.json',raw,terminal=True)
    need(len(writer.files)<=351 and all(len(r['name'])<=48 for r in writer.files),
         'fixed complete output count and basename extent before terminal manifest')
    raw=encode(writer.files.copy()); need(len(raw)<=128<<10,'complete manifest bound')
    manifest_ref=writer.save('OUTPUT_MANIFEST.json',raw,terminal=True)
    writer.sync_directory()
    emit(dict(event_key=EVENT,phase='all_result_artifacts_fsynced',result=result_ref))
    sys.stdout.flush(); sys.stderr.flush()
    observed=snapshot(writer,reader,scope)
    terminal=dict(schema='hepta.b49-fixed-teacher-g-precheck-terminal.v1',event_key=EVENT,
        protocol_sha256=digest,analysis_complete=result['complete'],result=result_ref,
        manifest=manifest_ref,post_result_fsync_and_log_flush=observed,
        resource_pass_at_observation=resource_pass(observed),
        external_H_limit_is_a_frozen_contract_not_remeasured_by_this_process=True,
        requires_original_H_durable_exit_zero_and_complete_logs=True,
        output_bytes_including_this_file=writer.used,terminal_bytes=0,
        later_final_stdout_reserved_bytes=LOG_CAP-LOG['bytes'])
    for _ in range(12):
        raw=encode(terminal)
        if terminal['terminal_bytes']==len(raw):
            break
        terminal['terminal_bytes']=len(raw)
        terminal['output_bytes_including_this_file']=writer.used+len(raw)
    else:
        raise ValueError('terminal self-extent did not stabilize')
    need(len(raw)<=16<<10,'terminal receipt extent')
    terminal_ref=writer.save('TERMINAL_RESOURCE_CHECK.json',raw,terminal=True)
    need(writer.used==terminal['output_bytes_including_this_file'],'full terminal artifact accounting')
    writer.sync_directory()
    final=snapshot(writer,reader,scope)
    passed=resource_pass(final)
    emit(dict(event_key=EVENT,phase='terminal',complete=result['complete'] and passed,
        result=result_ref,manifest=manifest_ref,terminal=terminal_ref,
        post_all_artifact_fsync=final,resource_pass=passed,
        post_final_stdout_flush_guard_required=True,no_automatic_replay=True))
    sys.stdout.flush(); sys.stderr.flush(); terminal_budget()
    need(writer.used+LOG['bytes']<=32<<20,'post-final-flush aggregate output cap')
    return 0 if result['complete'] and passed else 1


def main():
    sys.stdout,sys.stderr=Console(1),Console(2)
    limits(); need(len(sys.argv)==2,'exactly one frozen protocol SHA argument')
    digest=sys.argv[1]
    protocol,index,buffers=freeze_inputs(digest)
    io=module_from_bytes('bounded_io',buffers['bounded_io.py'])
    out=ROOT/'output_once'; out.mkdir(mode=0o700)
    scope=io.ClosedScope(set()); sys.addaudithook(scope.audit)
    writer=io.Writer(out,scope,budget,total_cap=(32<<20)-LOG_CAP,reserve=256<<10,file_cap=8<<20)
    reader=io.Reader(scope,budget,file_cap=8<<20,bytes_cap=40<<20,reads_cap=1024)
    reader.bytes_read=BOOT['charged_bytes']; reader.log=list(BOOT['reads'])
    ledger=dict(phase='verified_source_startup',qualification_started=False,
        qualification_returned=False,pipeline_started=False,pipeline_returned=False,
        model_calls=0,solver_calls=0,new_DP=0,new_PMF=0,new_worlds=0)
    work=None
    try:
        writer.json('ONCE.lock',dict(event_key=EVENT,protocol_sha256=digest,pid=os.getpid()))
        writer.sync_directory()
        scope.directory_sync.add(str(ROOT))
        fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try: os.fsync(fd)
        finally: os.close(fd)
        loaded={name:module_from_bytes(name,buffers[name+'.py']) for name in MODULES[1:]}
        own_reads={str(out/row['name']) for row in writer.files}
        need(scope.reads==own_reads,'qualification has no predecessor or payload read paths')
        writer.json('START.json',dict(event_key=EVENT,protocol_sha256=digest,
            source_files=protocol['source_files'],startup_reads=BOOT['reads'],
            qualification_payload_read_allowlist_empty=True,
            resources=protocol['resources'],active_limits=dict(CPU=ACTIVE_CPU,wall=ACTIVE_WALL),
            log_reserve_bytes=LOG_CAP,stdlib_only=True))
        ledger.update(phase='in_memory_qualification',qualification_started=True)
        qualified=loaded['qualification'].run(budget)
        need(qualified['status']=='PASS' and qualified['fixture_count']==8 and
             qualified['direct_argmax_probes']==31 and qualified['file_reads']==0 and
             qualified['actual_payload_reads']==qualified['model_calls']==qualified['solver_calls']==0,
             'complete fixed in-memory independent qualification')
        ledger['qualification_returned']=True
        writer.json('QUALIFICATION.json',qualified); writer.sync_directory(); budget()
        need(reader.bytes_read==BOOT['charged_bytes'] and len(reader.log)==len(BOOT['reads']),
             'qualification did not consume any saved-input read')
        remaining_cpu=ACTIVE_CPU-time.process_time()
        remaining_wall=ACTIVE_WALL-(time.monotonic()-WALL_ENTRY)
        need(remaining_cpu>0 and remaining_wall>0,'remaining whole-event active budget')
        work=loaded['exact_budget'].ExactBudget(operations=1000000,cpu_seconds=remaining_cpu,
            wall_seconds=remaining_wall,value_bits=16384,intermediate_bits=32770)
        ledger.update(phase='sole_fixed_teacher_pipeline',pipeline_started=True)
        aggregate=loaded['precheck_pipeline'].run(protocol,index,reader,writer,budget,work)
        ledger.update(phase='pipeline_returned',pipeline_returned=True)
        need(type(aggregate) is dict and aggregate.get('complete') is True and
             aggregate['worlds']==177 and aggregate['states']==76984 and
             aggregate['teacher']=='filtered_direct_belief49' and
             aggregate['counts']['support_traversals']==177 and
             aggregate['counts']['complete_axis_states']==76984 and
             177<=aggregate['counts']['teacher_support_states']<=21417 and
             aggregate['new_forward']==aggregate['new_LP']==aggregate['new_DP_or_PMF']==0,
             'complete fixed full-axis analysis, never a partial no-conflict claim')
        budget()
        # Keep full case/group tables in ordinary analysis output, outside the
        # terminal reserve. The final result preserves their exact artifact pin.
        aggregate_ref=writer.json('ANALYSIS_AGGREGATE.private.json',aggregate)
        aggregate_summary={key:value for key,value in aggregate.items()
                           if key not in ('cases','group_files','binding')}
        budget()
        result=dict(complete=True,aggregate=aggregate_summary,qualification=qualified,
            complete_aggregate_artifact=aggregate_ref,
            full_detail_fields_preserved=['cases','group_files','binding'],
            no_new_weight_candidate=True,no_policy_quality_evaluation=True,
            scope='fixed stored scores and H, teacher-positive own-law support only')
    except BaseException as exc:
        result=dict(complete=False,error_type=type(exc).__name__,error=str(exc)[:2048],
            failure_boundary=ledger.copy(),no_infeasibility_or_no_conflict_claim_from_failure=True,
            no_automatic_retry=True,no_new_weight_candidate=True)
    return finalize(writer,reader,scope,work,ledger,result,digest)


if __name__=='__main__':
    try:
        code=main()
    except BaseException as exc:
        try:
            emit(dict(event_key=EVENT,complete=False,failure_type=type(exc).__name__,
                error=str(exc)[:2048],startup=BOOT,CPU_process_total=time.process_time(),
                wall_since_runner_entry=time.monotonic()-WALL_ENTRY,
                no_automatic_retry=True,complete_terminal_receipt_not_established=True))
        except BaseException:
            pass
        code=1
    raise SystemExit(code)
