"""One process; bounded math, inert readback, archive and hard closing deadline."""
from fractions import Fraction
from pathlib import Path
import json
import math
import os
import platform
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import artifact_io
import contract as C
from records import Vector,json_bytes,make_dir,sync_dir,write_new
from retention import Store
from saved_reader import readback

def write_json(path,value):
    data=json_bytes(value)
    if len(data)>C.META_CAP:raise RuntimeError('One complete metadata original exceeds 1 MiB')
    return write_new(path,data)

class Budget:
    def __init__(self,entry_started):
        self.entry_started=entry_started
        self.math_deadline=entry_started+C.MATH_SECONDS
        self.final_deadline=entry_started+C.TOTAL_SECONDS
        self.expired=False
        self.closing_deadline=None
        signal.signal(signal.SIGALRM,self.math_alarm)
        signal.signal(signal.SIGXCPU,self.math_alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,self.math_deadline-time.monotonic()))

    def hard_exit(self,_signum=None,_frame=None):
        os._exit(124)

    def math_alarm(self,_signum,_frame):
        if self.expired:os._exit(124)
        self.expired=True
        signal.signal(signal.SIGALRM,self.hard_exit)
        signal.signal(signal.SIGXCPU,self.hard_exit)
        signal.setitimer(signal.ITIMER_REAL,max(.001,self.final_deadline-time.monotonic()))
        raise TimeoutError('Fixed math phase expired; no further candidate work')

    def guard_math(self):
        if self.expired:raise TimeoutError('Math phase is permanently expired')
        if time.monotonic()>=self.math_deadline:self.math_alarm(None,None)

    def close(self,math_end):
        self.expired=True
        self.closing_deadline=min(self.final_deadline,math_end+C.CLOSING_SECONDS)
        signal.signal(signal.SIGALRM,self.hard_exit)
        signal.signal(signal.SIGXCPU,self.hard_exit)
        remaining=self.closing_deadline-time.monotonic()
        if remaining<=0:os._exit(124)
        signal.setitimer(signal.ITIMER_REAL,remaining)
        self.guard_close()

    def guard_close(self):
        if self.closing_deadline is None or time.monotonic()>=self.closing_deadline:
            os._exit(124)

def project(v):
    if isinstance(v,Vector):return {'original_type':'binary64_vector','values':list(v.values)}
    if type(v) is Fraction:return {'original_type':'Fraction','n':str(v.numerator),'d':str(v.denominator)}
    if type(v) in (tuple,list):return [project(x) for x in v]
    if type(v) is dict:return {k:project(x) for k,x in v.items()}
    if type(v) is bytes:return {'original_type':'bytes','hex':v.hex()}
    if v is None or type(v) in (str,int,bool):return v
    if type(v) is float and math.isfinite(v):return v
    raise ValueError('Public projection is finite; raw typed originals retain original bits')

def limits():
    for kind,wanted in ((resource.RLIMIT_CPU,C.CPU_LIMIT),(resource.RLIMIT_AS,(C.ADDRESS_SPACE,)*2),
                        (resource.RLIMIT_FSIZE,(C.ARTIFACT_CAP,)*2),(resource.RLIMIT_CORE,(0,0))):
        old=resource.getrlimit(kind)
        if old[1]!=resource.RLIM_INFINITY and wanted[1]>old[1]:
            raise RuntimeError('Parent hard resource limit is smaller than the frozen child contract')
        resource.setrlimit(kind,wanted)
    allowed=os.sched_getaffinity(0)
    if not allowed:raise RuntimeError('No admitted CPU')
    os.sched_setaffinity(0,{min(allowed)})
    return {'CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),
            'AS':list(resource.getrlimit(resource.RLIMIT_AS)),
            'FSIZE':list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'CORE':list(resource.getrlimit(resource.RLIMIT_CORE)),
            'affinity':sorted(os.sched_getaffinity(0))}

def copy_members(package,dest,members):
    for item in members:
        target=dest/item['name']
        cursor=dest
        for part in Path(item['name']).parts[:-1]:
            cursor=cursor/part
            if not cursor.exists():make_dir(cursor)
            elif cursor.is_symlink() or not cursor.is_dir():raise ValueError('Owned source copy directory')
        write_new(target,(package/item['name']).read_bytes())

def run(package,out,manifest,entry_started):
    package,out=Path(package),Path(out)
    budget=Budget(entry_started)
    evidence=make_dir(out/'evidence')
    store=None;primary=None;result=None;result_ref=None;public=None
    source_before=None;source_after=None;store_close=None;typed=None;archive=None
    close_errors=[];closing_events=[];actual_limits=None
    math_start=time.monotonic()
    try:
        actual_limits=limits()
        if shutil.disk_usage(out).free<C.DISK_MINIMUM:
            raise OSError('Actual free disk below frozen 768 MiB gate')
        source_before=artifact_io.inventory(package,manifest,budget.guard_math)
        write_json(evidence/'SOURCE_BEFORE.json',source_before)
        frozen=make_dir(evidence/'frozen_source')
        copy_members(package,frozen,source_before['members'])
        write_new(frozen/'SOURCE_MANIFEST.json',(package/'SOURCE_MANIFEST.json').read_bytes())
        for name in ('ENTRY_REQUEST.json','AUTHORIZATION.original.json','PACKAGE_MANIFEST.original.json'):
            write_new(evidence/name,(out/name).read_bytes())
        env={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
             'pid':os.getpid(),'limits':actual_limits,'float_radix':sys.float_info.radix,
             'float_mantissa':sys.float_info.mant_dig,'double_bytes':struct.calcsize('d'),
             'runtime_job_id_observed':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
             'cloud_owner_and_normal_status_not_inferred':True,'candidate_processes':1}
        write_json(evidence/'ENVIRONMENT.json',env)
        if sys.platform!='linux' or sys.version_info<(3,10) or sys.float_info.radix!=2 or sys.float_info.mant_dig!=53 or struct.calcsize('d')!=8:
            raise RuntimeError('Fixed Linux binary64 Python3.10+ contract')
        write_json(evidence/'PROTOCOL.original.json',project(C.declaration()))
        store=Store(evidence/'records',budget)
        import experiment
        result,result_ref=experiment.Experiment(store,manifest).run()
        public=json_bytes(project(result))
        if len(public)>C.META_CAP:raise RuntimeError('Full public result byte bound')
        write_new(evidence/'RESULT.json',public)
    except BaseException as exc:
        primary={'type':type(exc).__name__,'message':str(exc),'repr':repr(exc),'traceback':traceback.format_exc()}
    finally:
        math_end=time.monotonic();budget.close(math_end)
        def stage(name,fn):
            budget.guard_close();started=time.monotonic()
            try:
                value=fn();budget.guard_close()
            except BaseException as exc:
                budget.guard_close()
                close_errors.append({'stage':name,'type':type(exc).__name__,
                    'message':str(exc),'traceback':traceback.format_exc()})
                closing_events.append({'stage':name,'state':'failed','seconds':time.monotonic()-started})
                return None
            closing_events.append({'stage':name,'state':'complete','seconds':time.monotonic()-started})
            return value
        if primary is not None:
            stage('primary_failure',lambda:write_json(evidence/'PRIMARY_FAILURE.json',primary))
        if store is not None:
            def keep_close():
                value=store.close();write_json(evidence/'STORE_CLOSE.json',value);return value
            store_close=stage('journal_close',keep_close)
            def keep_readback():
                value=readback(evidence/'records',manifest,budget.guard_close)
                write_json(evidence/'FULL_TYPED_READBACK.json',value);return value
            typed=stage('full_typed_readback',keep_readback)
            if typed is not None and not typed['passed']:
                close_errors.append({'stage':'full_typed_readback','type':'NotAdmitted','message':'Complete originals did not pass'})
        def after():
            value=artifact_io.inventory(package,manifest,budget.guard_close)
            write_json(evidence/'SOURCE_AFTER.json',value)
            if source_before is not None and value!=source_before:raise RuntimeError('Source changed')
            return value
        source_after=stage('source_after',after)
        if public is None:public=json_bytes({'passed':False,'primary_error':primary})
        public_pin=stage('public_result',lambda:write_new(out/'RESULT.json',public))
        def process():
            usage=resource.getrusage(resource.RUSAGE_SELF)
            return write_json(evidence/'PROCESS.json',{
                'math_wall_seconds':math_end-math_start,'elapsed_before_archive':time.monotonic()-entry_started,
                'cpu_user':usage.ru_utime,'cpu_system':usage.ru_stime,'maxrss_KiB':usage.ru_maxrss,
                'primary_error':primary,'closing_errors_before_archive':close_errors,
                'closing_events_before_archive':closing_events,'limits':actual_limits,
                'closing_absolute_seconds_from_entry':budget.closing_deadline-entry_started,
                'no_automatic_retry':True})
        stage('process',process)
        archive=stage('complete_archive',lambda:artifact_io.archive(evidence,out/'ORIGINALS.zip',budget.guard_close))
        budget.guard_close()
        passed=(primary is None and not close_errors and result is not None and result.get('passed') is True
                and typed is not None and typed.get('passed') is True and archive is not None
                and archive.get('complete_SHA_CRC_EOF') is True and public_pin is not None and source_after is not None)
        receipt={'schema':'ndu.hard-floor.execution-receipt.v1','profile':C.PROFILE,'key':C.KEY,
            'passed':passed,'candidate_quality_success_is_separate_from_protocol_complete':True,
            'primary_error':primary,'closing_errors':close_errors,'closing_events':closing_events,
            'complete_result_original':result_ref,'archive':archive,'public_result':public_pin,
            'store_close':store_close,'full_typed_readback':typed,
            'source_manifest_sha256':manifest,'source_before':source_before,'source_after':source_after,
            'elapsed_seconds':time.monotonic()-entry_started,
            'closing_absolute_seconds_from_entry':budget.closing_deadline-entry_started,
            'deadline_semantics':'same absolute hard _exit(124); no receipt grace or late unwind',
            'external_complete_normal_status_required':True,'automatic_retry':False}
        exit_code=0 if passed else 1
        try:
            budget.guard_close();data=json_bytes(receipt)
            if len(data)>C.META_CAP:raise RuntimeError('Receipt byte cap')
            current_files=[p for p in out.iterdir() if p.is_file()]
            if sum(p.stat().st_size for p in current_files)+len(data)>C.ARTIFACT_CAP:
                raise RuntimeError('All downloadable artifact bound before receipt admission')
            write_new(out/'RECEIPT.json',data);budget.guard_close()
            top_files=[p for p in out.iterdir() if p.is_file()]
            if sum(p.stat().st_size for p in top_files)>C.ARTIFACT_CAP:
                raise RuntimeError('All top-level downloadable artifact byte cap')
        except BaseException as exc:
            budget.guard_close();exit_code=1
            receipt_error={'type':type(exc).__name__,'message':str(exc)}
        else:receipt_error=None
    budget.guard_close()
    print(json.dumps({'profile':C.PROFILE,'passed':exit_code==0,'archive':'ORIGINALS.zip',
        'receipt':'RECEIPT.json','receipt_error':receipt_error,
        'elapsed_seconds':time.monotonic()-entry_started},sort_keys=True),flush=True)
    budget.guard_close();os._exit(exit_code)
