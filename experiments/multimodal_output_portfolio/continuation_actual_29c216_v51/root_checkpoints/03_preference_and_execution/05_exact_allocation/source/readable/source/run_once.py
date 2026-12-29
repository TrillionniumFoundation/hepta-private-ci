"""One bounded rational execution; author has not run this entry."""
import time
ENTRY_START = time.monotonic()
from pathlib import Path
import argparse
import json
import os
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract as R
from rational import require
from runtime import Budget,Files,source,directory,archive,outside,encoded


def main():
    budget=Budget(ENTRY_START)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(R.ADDRESS_SPACE,R.ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU,(R.CPU_SOFT,R.CPU_HARD))
    resource.setrlimit(resource.RLIMIT_FSIZE,(R.ARCHIVE_BYTES,R.ARCHIVE_BYTES))
    parser=argparse.ArgumentParser()
    for name in ('root','source-sha','output'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args(); files=None; output=None; prior=None; result=None
    primary=None; errors=[]; archived=None; result_ref=None
    try:
        require(sys.flags.isolated==1 and sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1,
                'The frozen isolated stdlib-only normal -I -B -S')
        root=Path(args.root)
        require(root==Path(R.ROOT)/'source_package' and root/'source/run_once.py'==Path(__file__).resolve(),
                'Exact fixed source and entry namespace')
        bodies,prior=source(root,args.source_sha,budget.guard)
        output=Path(args.output)
        require(output==Path(R.ROOT)/'first_exact_v1' and output.resolve()==output,
                'Fixed create-only exact experiment output')
        fs=os.statvfs(output.parent);free=fs.f_bavail*fs.f_frsize
        require(free>=R.FREE_BYTES,'Full original output plus archive disk reserve')
        directory(output);files=Files(output/'run',budget.guard)
        files.json('REQUEST.json',vars(args));files.json('SOURCE_BEFORE.json',prior)
        files.json('ENVIRONMENT.json',{'python_version':sys.version,'executable':sys.executable,
            'free_bytes':free,'resources':R.resources(),'quadratic_arithmetic_uses_floats':False})
        files.source_archive(bodies);del bodies
        from experiment import run
        result=run(files.keep,budget.guard)
        require(result.get('passed') is True and len(files.records)==R.COMPLETE_RECORDS,
                'All fixed exact arithmetic and verification conditions complete')
        result_ref=files.json('RESULT.json',result)
    except BaseException as exc:
        primary={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        work_end=time.monotonic();closing=budget.close()
        if files is not None:
            if primary is not None:
                budget.guard()
                try:files.json('FAILED_PREFIX.json',primary)
                except BaseException as exc:errors.append({'phase':'primary','error':repr(exc)})
            budget.guard()
            try:
                _,after=source(Path(args.root),args.source_sha,budget.guard)
                require(prior==after,'Every source original unchanged through close')
                files.json('SOURCE_AFTER.json',after)
            except BaseException as exc:errors.append({'phase':'source_after','error':repr(exc)})
            budget.guard()
            try:
                usage=resource.getrusage(resource.RUSAGE_SELF)
                files.json('PROCESS.json',{'schema':R.PROFILE+'.process','error':primary,
                    'preservation_errors':errors,'work_expired':budget.expired,'cancelled':budget.cancelled,
                    'work_wall_seconds_hex':(work_end-budget.start).hex(),
                    'absolute_closing_offset_hex':(closing-budget.start).hex(),
                    'user_cpu_seconds_hex':usage.ru_utime.hex(),'system_cpu_seconds_hex':usage.ru_stime.hex(),
                    'max_rss_kib':usage.ru_maxrss,'complete_original_records':len(files.records),
                    'resources':R.resources(),'model_target_native_codec_interval_calls':0})
                files.json('RECORD_INDEX.json',{'records':tuple(files.records),'record_count':len(files.records),
                    'each_record_complete_and_durable':True,'per_face_durability_claimed':False,
                    'complete_file_prefix':dict(files.rows),'bytes_before_index':files.total})
                archived=archive(files,output/'ORIGINALS.zip',budget.guard)
                outside(output/'ARCHIVE_REPORT.json',archived,budget.guard)
            except BaseException as exc:errors.append({'phase':'process_index_archive','error':repr(exc)})
        budget.guard()
        passed=bool(primary is None and not errors and result and result.get('passed') is True
            and not budget.expired and not budget.cancelled and archived and archived.get('passed') is True
            and files is not None and len(files.records)==R.COMPLETE_RECORDS)
        receipt={'schema':R.PROFILE+'.receipt','passed':passed,'error':primary,'preservation_errors':errors,
            'result':result_ref,'archive':None if archived is None else
                {k:archived[k] for k in ('path','bytes','sha256','member_count','passed')},
            'elapsed_seconds_hex':(time.monotonic()-budget.start).hex(),
            'source_manifest_sha256':args.source_sha,'resources':R.resources(),
            'deadline_guarantees_only_already_durable_prefix':True,
            'automatic_retry':False,'synthetic_equations_not_model_quality':True}
        if files is not None:outside(output/'RECEIPT.json',receipt,budget.guard)
        budget.guard();sys.stdout.buffer.write(encoded(receipt));sys.stdout.buffer.flush()
        budget.guard();os._exit(0 if passed else 1)


if __name__=='__main__':main()
