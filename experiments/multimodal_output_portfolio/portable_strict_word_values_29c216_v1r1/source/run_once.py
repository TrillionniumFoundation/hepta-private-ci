"""One authorized local execution, create-only outputs and absolute deadlines.

No model/training/FD/native process is called. This is nevertheless a new
interval numerical evaluation, not a read-only replay of the old experiment.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import profile as P
import journal
from words import Word

class MathematicalDeadline(TimeoutError):
    pass

def source_state(package,manifest):
    records=[]
    for item in manifest['files']:
        name=item['name']
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe manifest path')
        path=package/name
        data=path.read_bytes()
        if len(data)!=item['bytes'] or hashlib.sha256(data).hexdigest()!=item['sha256']:
            raise ValueError('Frozen source identity mismatch: '+name)
        records.append(item)
    if len(records)!=len({x['name'] for x in records}):
        raise ValueError('Duplicate frozen source member')
    return {'files':records,'all_original_bytes_match':True}

def failure(exc):
    return {'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}

def measurement_word(value):
    """Preserve a finite runtime measurement's original F64 bits, not a bound.

    Only this outer metadata adapter accepts Python floats. Strict arithmetic
    inputs and canonical_json remain unchanged and continue to reject them.
    Word rejects NaN/infinity without evaluating a numerical model.
    """
    if type(value) is not float:
        raise TypeError('Runtime measurement must be its original binary64 value')
    return Word(struct.pack('<d',value).hex())

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--package',required=True)
    parser.add_argument('--binding',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    started=time.monotonic()
    math_deadline=started+P.MATH_SECONDS
    def absolute_exit(signum,frame):
        os._exit(124)
    def mathematical_alarm(signum,frame):
        # Failure capture may catch this exception. It cannot consume the last
        # timer: install the uncapturable absolute total deadline first.
        signal.signal(signal.SIGALRM,absolute_exit)
        remaining=started+P.TOTAL_SECONDS-time.monotonic()
        if remaining<=0:
            os._exit(124)
        signal.setitimer(signal.ITIMER_REAL,remaining)
        raise MathematicalDeadline('Fixed mathematical absolute deadline')
    signal.signal(signal.SIGALRM,mathematical_alarm)
    signal.setitimer(signal.ITIMER_REAL,P.MATH_SECONDS)
    package=Path(args.package).resolve(strict=True)
    output=Path(args.output).absolute()
    binding_bytes=Path(args.binding).read_bytes()
    binding=json.loads(binding_bytes)
    manifest_bytes=(package/'SOURCE_MANIFEST.json').read_bytes()
    manifest=json.loads(manifest_bytes)
    if (len(binding_bytes)>64*1024 or len(manifest_bytes)>256*1024
            or len(manifest.get('files',[]))>64
            or sum(x['bytes'] for x in manifest.get('files',[]))>P.SOURCE_CAP):
        raise ValueError('Fixed source/binding admission cap')
    if (binding.get('schema')!='ndu.portable-strict-values.run-binding.v1'
            or binding.get('key')!=P.KEY
            or binding.get('source_manifest_sha256')!=hashlib.sha256(manifest_bytes).hexdigest()
            or binding.get('execution_authorized') is not True):
        raise ValueError('Explicit actual source/one-run authorization binding required')
    if output.exists() or not output.parent.is_dir():
        raise ValueError('Create-only output with an existing parent required')
    if shutil.disk_usage(output.parent).free<P.FREE_DISK:
        raise OSError('Fixed 512 MiB free-space admission gate')
    resource.setrlimit(resource.RLIMIT_AS,(P.AS_LIMIT,P.AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU,P.CPU_LIMIT)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(P.ARCHIVE_CAP,P.ARCHIVE_CAP))
    journal.mkdir(output)
    journal.write(output/'RUN_BINDING.original.json',binding_bytes)
    journal.write(output/'SOURCE_MANIFEST.original.json',manifest_bytes)
    journal.write(output/'PROTOCOL.original.json',journal.encoded(P.declaration()))
    source_before=source_state(package,manifest)
    journal.write(output/'SOURCE_BEFORE.json',journal.encoded(source_before))
    store=journal.Store(output)
    error=None;result=None;preservation=None;readback=None;closing_errors=[]
    signal.setitimer(signal.ITIMER_REAL,max(0.000001,math_deadline-time.monotonic()))
    try:
        if time.monotonic()>=math_deadline:
            raise MathematicalDeadline('Mathematical deadline elapsed during admission')
        from experiment import run
        result=run(package,binding,store)
    except BaseException as exc:
        error=failure(exc)
    finally:
        math_end=time.monotonic()
        close_deadline=min(started+P.TOTAL_SECONDS,math_end+P.CLOSE_SECONDS)
        # An expired closing deadline never unwinds ZipFile.close or retries a
        # heavy operation. Existing durable prefix and outer exit status remain.
        def closing_alarm(signum,frame):
            os._exit(124)
        signal.signal(signal.SIGALRM,closing_alarm)
        def guard(stage):
            remaining=close_deadline-time.monotonic()
            if remaining<=0:
                os._exit(124)
            signal.setitimer(signal.ITIMER_REAL,remaining)
        guard('closing-entry')
        if error is not None:
            try:
                guard('error-original')
                journal.write(output/'ERROR.original.json',journal.encoded(error))
            except BaseException as exc:
                closing_errors.append({'stage':'error-original','error':failure(exc)})
        try:
            guard('journal-final-close')
            store.close()
        except BaseException as exc:
            closing_errors.append({'stage':'journal-final-close','error':failure(exc)})
        try:
            guard('complete-call-readback')
            readback=journal.readback(output)
            journal.write(output/'COMPLETE_READBACK.json',journal.encoded(readback))
            if not readback['passed']:
                raise ValueError('Original complete-call readback did not pass')
        except BaseException as exc:
            closing_errors.append({'stage':'complete-call-readback','error':failure(exc)})
        try:
            guard('source-after')
            after=source_state(package,manifest)
            journal.write(output/'SOURCE_AFTER.json',journal.encoded(after))
            if after!=source_before:
                raise ValueError('Source changed during evaluation')
        except BaseException as exc:
            closing_errors.append({'stage':'source-after','error':failure(exc)})
        process={'schema':'ndu.portable-strict-values.process.v1',
                 'math_wall_seconds':measurement_word(math_end-started),
                 'math_deadline_seconds':P.MATH_SECONDS,
                 'closing_deadline_offset':measurement_word(close_deadline-started),
                 'cpu_user_seconds':measurement_word(resource.getrusage(resource.RUSAGE_SELF).ru_utime),
                 'cpu_system_seconds':measurement_word(resource.getrusage(resource.RUSAGE_SELF).ru_stime),
                 'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 'measurement_encoding':'finite original binary64 f64_le words; seconds are measurements, not strict bounds',
                 'complete_matrix_returned':result is not None,'math_error':error,
                 'closing_errors_before_archive':closing_errors}
        try:
            guard('process-original')
            journal.write(output/'PROCESS.json',journal.encoded(process))
        except BaseException as exc:
            closing_errors.append({'stage':'process-original','error':failure(exc)})
        try:
            guard('single-archive-attempt')
            preservation=journal.archive(output,guard)
            if preservation.get('preservation_passed') is not True or preservation.get('full_member_sha_and_eof_crc_checked') is not True:
                raise ValueError('Full archive preservation gate failed')
            guard('archive-report')
            journal.write(output/'ARCHIVE_REPORT.json',journal.encoded(preservation))
        except BaseException as exc:
            closing_errors.append({'stage':'single-archive-attempt','error':failure(exc)})
        guard('receipt')
        passed=(error is None and not closing_errors and result is not None
                and readback is not None and readback.get('passed') is True
                and preservation is not None and preservation.get('preservation_passed') is True)
        receipt={'schema':'ndu.portable-strict-values.receipt.v1','passed':passed,
                 'source_manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),
                 'binding_sha256':hashlib.sha256(binding_bytes).hexdigest(),
                 'key':P.KEY,'error':error,'closing_errors':closing_errors,
                 'archive':preservation,'elapsed_seconds':measurement_word(time.monotonic()-started),
                 'measurement_encoding':'finite original binary64 f64_le words; elapsed_seconds is a measurement, not a strict bound',
                 'deadline_scope':'same min(entry+540, math_end+60), including this receipt',
                 'performance_or_improvement_gate_required_for_evaluation_success':False,
                 'automatic_retry_or_adoption':False}
        journal.write(output/'RECEIPT.json',journal.encoded(receipt))
        guard('final-return')
        print(json.dumps({'passed':passed,'key':P.KEY,'output':str(output),
                          'archive_sha256':preservation['sha256'] if preservation else None}),flush=True)
        return 0 if passed else 1

if __name__=='__main__':
    sys.exit(main())
