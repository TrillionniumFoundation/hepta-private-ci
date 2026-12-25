"""One bounded saved-PMF order event. Frozen source/data only; no model or DP."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import types
from fractions import Fraction

EVENT = 'wsp0b80-filter177-all-parent-stoploss-once-v1'
ROOT = Path('/home/qian-qi/wsp0b80-filter177-stoploss-order-v1')
OLD = Path('/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1')
MODULES = ('saved_io', 'exact_math', 'stop_loss_core', 'qualify_tiny', 'bindings')
RESOURCES = dict(CPU_soft=50, CPU_hard=55, work_CPU=40, work_wall=60,
    alarm_wall=70, H_wall=90, AS_bytes=536870912, H_memory_bytes=536870912,
    NOFILE=64, file_bytes=8388608, input_bytes=12582912, output_bytes=33554432,
    terminal_reserve=1048576, raw_certificate_total=134217728,
    arithmetic_operations=4000000, scalar_bits=16384, preoperation_bits=32770,
    H_CPU_percent=100, nice=15)
BOOT_LOG = []
START = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def usage():
    u = resource.getrusage(resource.RUSAGE_SELF)
    return dict(CPU_seconds=u.ru_utime+u.ru_stime,
                wall_seconds=time.monotonic()-START, peak_RSS_KiB=u.ru_maxrss)


def budget():
    need(time.process_time() < RESOURCES['work_CPU'] and
         time.monotonic()-START < RESOURCES['work_wall'], 'whole-event analysis reserve')


def timeout(*_):
    raise TimeoutError('whole-event wall alarm')


def boot_read(path, expected=None):
    need(Path(path).parent == ROOT, 'fixed bootstrap root')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        st = os.fstat(stream.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.geteuid()
             and not st.st_mode & 0o022 and st.st_size <= 1 << 20, 'bootstrap regular extent')
        raw = stream.read(st.st_size)
        end = os.fstat(stream.fileno())
    keys = ('st_dev','st_ino','st_size','st_mode','st_nlink','st_uid','st_mtime_ns','st_ctime_ns')
    need(all(getattr(st,k)==getattr(end,k) for k in keys) and len(raw)==st.st_size,
         'bootstrap stable full read')
    identity = dict(bytes=len(raw), sha256=sha(raw))
    if expected is not None:
        need(identity == expected, 'frozen bootstrap identity')
    BOOT_LOG.append(dict(path=str(path), **identity))
    return raw


def original_payload(obj):
    need(obj.get('isError') is False, 'original H response accepted')
    parts = [x['text'] for x in obj['content'] if x['type']=='text']
    need(len(parts)==1, 'single original H payload')
    return json.loads(parts[0])


def compact(record):
    return dict(arms={a: {k: row.get(k) for k in
        ('status','exact_distribution_equal','first_violation','all_thresholds_completed','reason')}
        for a,row in record.get('arms',{}).items()})


def initialize(protocol_path, protocol_sha):
    global START
    START = time.monotonic()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (50,55))
    resource.setrlimit(resource.RLIMIT_AS, (536870912,536870912))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608,8388608))
    resource.setrlimit(resource.RLIMIT_NPROC, (0,0))
    signal.signal(signal.SIGALRM,timeout)
    signal.alarm(70)
    need(platform.python_version() == '3.14.4' and sys.flags.no_site == 1,
         'fixed stdlib producer and no-site launch')
    need(os.getpriority(os.PRIO_PROCESS,0) >= 15, 'noninteractive research priority')
    affinity = os.sched_getaffinity(0)
    need(bool(affinity), 'available inherited CPU affinity')
    os.sched_setaffinity(0,{min(affinity)})
    sys.set_int_max_str_digits(10000)
    need(Path(protocol_path) == ROOT/'PROTOCOL_FROZEN.json' and
         len(protocol_sha) == 64 and all(c in '0123456789abcdef' for c in protocol_sha),
         'fixed protocol command')
    raw = boot_read(Path(protocol_path))
    need(sha(raw) == protocol_sha, 'exact frozen protocol')
    p = json.loads(raw)
    need(p['schema'] == 'hepta.saved-stoploss.protocol.v1' and p['event'] == EVENT and
         p['status'] == 'FROZEN_FOR_ONE_REVIEWED_SAVED_PMF_EVENT' and
         p['execution_authorized'] is True and p['resources'] == RESOURCES and
         p['remote_root'] == str(ROOT), 'reviewed fixed scope and resource literals')
    need(set(p['sources']) == {'run_once.py', *(x+'.py' for x in MODULES)},
         'closed six-source execution set')
    need(Path(__file__).resolve() == ROOT/'run_once.py', 'exact staged entry point')
    boot_read(ROOT/'run_once.py',p['sources']['run_once.py'])
    modules = {}
    for name in MODULES:
        raw = boot_read(ROOT/(name+'.py'),p['sources'][name+'.py'])
        module = types.ModuleType(name)
        module.__file__ = str(ROOT/(name+'.py'))
        sys.modules[name] = module
        exec(compile(raw,module.__file__,'exec'),module.__dict__)
        modules[name] = module
    budget()
    return p, modules


def bind_inputs(p, mods, reader):
    io, core, binding = mods['saved_io'], mods['stop_loss_core'], mods['bindings']
    ref = p['fixed_inputs']
    need(ref['path'] == str(ROOT/'FIXED_INPUTS.json') and ref['bytes'] == 80234 and
         ref['sha256'] == '8800babcd82436fd77fdb1161e2a6ebaa5c977451a59e29219b56f4c8a150328',
         'immutable fixed metadata manifest')
    fixed = io.unique(reader.read(ref))
    need(len(fixed['metadata']) == 8 and len(fixed['cases']) == 177,
         'metadata and payload inventory cardinality')
    documents = {}
    for key, source in fixed['metadata'].items():
        need(Path(source['path']).parent in (ROOT/'metadata', OLD/'filter_once'),
             'fixed provenance roots')
        documents[key] = io.unique(reader.read(source),forbid_floats=False)
    sealed, original_stdout = binding.check(fixed,documents,original_payload,core.SELECTED)
    terminal = io.unique(original_stdout,forbid_floats=False)
    need(terminal['event'] == fixed['original_event'] and
         terminal['output_and_ROOT_directory_fsync_completed'] is True,
         'original post-fsync terminal binding')
    need(sum(r['bytes'] for r in fixed['metadata'].values()) == fixed['metadata_bytes'],
         'exact metadata read extent')
    return fixed, sealed


def final_receipts(writer, reader, io, result, finished):
    """Reserve-backed publication; durable H exit remains an external gate."""
    log_ref = writer.json('INPUT_READ_LOG.json',dict(bootstrap=BOOT_LOG,reads=reader.log,
        declared_bytes_precharged=sum(r['bytes'] for r in BOOT_LOG)+reader.bytes,
        returned_bytes=sum(r['bytes'] for r in BOOT_LOG)+
                       sum(r['returned_bytes'] for r in reader.log)),terminal=True)
    result['input_log'] = log_ref
    result['resources_before_result_write'] = usage()
    result_ref = writer.json('RESULT.json',result,terminal=True)
    manifest_ref = writer.json('OUTPUT_MANIFEST.json',list(writer.records),terminal=True)
    terminal = dict(event=EVENT,result=result_ref,manifest=manifest_ref,
        all_recorded_writes_complete=all(r['complete'] for r in writer.records),
        analysis_finished_before_terminal=finished,
        raw_certificate_bytes=writer.raw_certificate_bytes,
        measurement_scope='before terminal write; final fsync and flush are in original H stdout',
        resources=usage(),output_bytes_including_terminal=0,
        requires_original_H_durable_exit_zero=True)
    for _ in range(8):
        raw = io.js(terminal)
        total = writer.bytes+len(raw)
        if terminal['output_bytes_including_terminal'] == total:
            break
        terminal['output_bytes_including_terminal'] = total
    else:
        raise ValueError('terminal self-length did not stabilize')
    writer.write('TERMINAL.json',raw,terminal=True)
    need(writer.bytes == total, 'complete terminal-inclusive output bytes')
    io.fsync_directory(writer.root)
    io.fsync_directory(writer.root.parent)
    after_fsync = usage()
    resource_pass = (after_fsync['CPU_seconds'] < 50 and after_fsync['wall_seconds'] < 70
        and after_fsync['peak_RSS_KiB']*1024 <= RESOURCES['AS_bytes'] and
        writer.bytes <= RESOURCES['output_bytes'] and
        all(r['complete'] for r in writer.records))
    stdout = dict(event=EVENT,completed_analysis=finished and resource_pass,
        resource_pass=resource_pass,result=result_ref,terminal_sha256=sha(raw),
        output_bytes_including_terminal=writer.bytes,post_fsync=after_fsync,
        new_model_DP_PMF_fit_calls=0,
        terminal_note='also requires post-flush check and durable H exit0')
    sys.stdout.write(json.dumps(stdout,sort_keys=True,separators=(',',':'))+'\n')
    sys.stdout.flush()
    after_flush = usage()
    flush_pass = after_flush['CPU_seconds'] < 50 and after_flush['wall_seconds'] < 70
    signal.alarm(0)
    return 0 if finished and resource_pass and flush_pass else 1


def run(protocol_path, protocol_sha):
    p, mods = initialize(protocol_path,protocol_sha)
    io, core = mods['saved_io'], mods['stop_loss_core']
    boot_bytes = sum(r['bytes'] for r in BOOT_LOG)
    need(boot_bytes < RESOURCES['input_bytes'], 'bootstrap counted in input cap')
    reader = io.Reader(RESOURCES['input_bytes']-boot_bytes,RESOURCES['file_bytes'],budget)
    writer = io.Writer(ROOT/'actual_once',RESOURCES['output_bytes'],RESOURCES['file_bytes'],
                       RESOURCES['terminal_reserve'])
    writer.json('CLAIM.json',dict(event=EVENT,pid=os.getpid(),protocol_sha256=protocol_sha,
        source_pins=p['sources'],python=platform.python_version(),
        affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0),
        rlimits={n:list(resource.getrlimit(getattr(resource,n))) for n in
                 ('RLIMIT_CPU','RLIMIT_AS','RLIMIT_NOFILE','RLIMIT_FSIZE','RLIMIT_NPROC')},
        unique_output_root=True,scientific_started=False))
    counts = mods['qualify_tiny'].counts()
    counts.update(worlds_started=0,worlds_finished=0,PMF_read_attempts=0)
    cases = []; summaries = {}; current = None; ar = None
    qualification_ref = None; error = None; fixed = None
    started = False
    try:
        fixed, sealed = bind_inputs(p,mods,reader)
        cases = [x['case'] for x in fixed['cases']]
        qualification = mods['qualify_tiny'].run(core,mods['exact_math'].Arithmetic)
        qualification_ref = writer.json('TINY_QUALIFICATION.json',qualification)
        budget()
        ar = mods['exact_math'].Arithmetic(max_operations=4000000,
                                           cpu_seconds=40,wall_seconds=60)
        # Exact methods are unchanged. Their budget hook checks the stricter
        # whole-event reserve, including identity work and tiny qualification.
        ar.budget = budget
        started = True
        for ordinal, (entry,sealed_case) in enumerate(zip(fixed['cases'],sealed)):
            budget()
            current = dict(case=entry['case'],source=entry['ref'],protocol_sha256=protocol_sha,
                           original_global_action_seal=fixed['original_seal'])
            counts['worlds_started'] += 1
            counts['PMF_read_attempts'] += 1
            data = io.unique(reader.read(entry['ref']))
            core.verify_identity(data,entry['case'],sealed_case,fixed['original_seal'])
            core.analyze(data,ar,counts,current)
            summaries[ordinal] = compact(current)
            writer.certificate(f'development_{ordinal:03d}_STOP_LOSS.json.gz',current)
            counts['worlds_finished'] += 1
            current = None
            del data
        budget()
        need(counts['worlds_finished'] == 177 and counts['PMF_read_attempts'] == 177,
             'complete fixed PMF iteration')
    except Exception as exc:
        error = dict(type=type(exc).__name__,message=str(exc)[:512],phase=
                     'saved_PMF_analysis' if started else 'identity_or_tiny_qualification')
        if current is not None:
            ordinal = current['case']['ordinal']
            summaries[ordinal] = compact(current)
            try:
                writer.json('FAILED_WORLD_COMPACT.json',dict(case=current['case'],
                    source=current['source'],evidence=compact(current),error=error),terminal=True)
            except Exception as publication_error:
                error['partial_publication_failure'] = type(publication_error).__name__
    finished = error is None and counts['worlds_finished'] == 177
    summary = core.summarize_cases(cases,summaries) if len(cases)==177 else None
    result = dict(schema='hepta.saved-stoploss.result.v1',event=EVENT,
        protocol_sha256=protocol_sha,analysis_finished=finished,error=error,
        source_pins=p['sources'],fixed_inputs=p['fixed_inputs'],
        selected_roles=list(core.SELECTED),case_axis='development177 own law only',
        counts=counts,arithmetic=ar.summary() if ar is not None else None,
        tiny_qualification=qualification_ref,summary=summary,
        threshold_results='positive witness is VIOLATION; PASS requires complete nonpositive checks',
        limits=dict(calls_completion_or_price_guarantee=False,new_law_guarantee=False,
                    unseen_world_guarantee=False,per_step_policy_switch_guarantee=False),
        whole_event_input_bytes_precharged=boot_bytes+reader.bytes,
        new_model_calls=0,new_DP_calls=0,new_PMF_generations=0,fit_calls=0,
        new_worlds=0,read_64_or_1024_worlds=False,
        numerical_scope='exact canonical saved Fraction PMFs; no float or interval substitution',
        acceptance='analysis_finished plus post-fsync resource_pass plus original durable H exit0')
    return final_receipts(writer,reader,io,result,finished)


if __name__ == '__main__':
    try:
        need(len(sys.argv)==3,'exact protocol path and SHA arguments')
        code = run(sys.argv[1],sys.argv[2])
    except Exception as exc:
        sys.stdout.write(json.dumps(dict(event=EVENT,completed_analysis=False,
            fatal_type=type(exc).__name__,fatal_message=str(exc)[:512]),
            sort_keys=True,separators=(',',':'))+'\n')
        sys.stdout.flush()
        code = 1
    raise SystemExit(code)
