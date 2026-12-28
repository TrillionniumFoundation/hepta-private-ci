"""New full94 producer outer; root alone may admit and launch this profile."""
from pathlib import Path
import argparse
import json
import os
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ascii94_contract as R
import ascii94_sources as sources


def main():
    entry = time.monotonic(); deadline = None; expired = False; clients = []
    def hard_exit(*unused):
        for client in clients:
            proc = getattr(client, 'process', None)
            if proc is not None and proc.poll() is None:
                try: os.kill(proc.pid, signal.SIGKILL)
                except OSError: pass
        os._exit(124)
    def close(at):
        nonlocal deadline
        if deadline is None: deadline = min(entry + R.TOTAL_WALL, at + R.CLOSE_WALL)
        signal.signal(signal.SIGALRM, hard_exit); signal.signal(signal.SIGXCPU, hard_exit)
        remaining = deadline - time.monotonic()
        if remaining <= 0: hard_exit()
        signal.setitimer(signal.ITIMER_REAL, remaining)
        return deadline
    def timeout(*unused):
        nonlocal expired
        expired = True; close(time.monotonic())
        raise RuntimeError('Full94 work expired; immutable hard closing deadline already armed')
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, entry + R.MATH_WALL - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0)); resource.setrlimit(resource.RLIMIT_CPU, R.CPU)
    resource.setrlimit(resource.RLIMIT_AS, (R.ADDRESS_SPACE,R.ADDRESS_SPACE))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[name] = '1'
    output = writer = store = bank = io = result = before = args = binding = None
    error = None; secondary = []; closed = archive = None
    try:
        parser = argparse.ArgumentParser()
        for name in ('root','source-sha','binding','binding-sha','output'):
            parser.add_argument('--'+name, required=True)
        args = parser.parse_args(); root = Path(args.root).resolve(strict=True)
        if root/'source/run_ascii94_once.py' != Path(__file__).resolve():
            raise ValueError('Exact separately frozen full94 entry')
        raw = sources.read(Path(args.binding), cap=R.META_CAP)
        if sources.pin(raw)['sha256'] != args.binding_sha: raise ValueError('Whole actual new binding')
        binding = sources.parse(raw)
        before = sources.configure(root,args.source_sha,binding['parent_root'],
            binding['projection_root'],binding['projection_source_manifest_sha256'])
        import gh_io as io
        output = Path(args.output)
        if not output.is_absolute() or output.resolve() != output: raise ValueError('Canonical unique output')
        io.directory(output,exclusive=True); run = io.directory(output/'run')
        writer = io.Writer(run,file_cap=R.FILE_CAP,count_cap=768,total_cap=R.RUN_META_CAP)
        def emit(name,body): return writer.raw(name,body)
        emit('BINDING.original.json',raw); writer.json('REQUEST.json',vars(args))
        writer.json('SOURCE_BEFORE.json',before)
        fs = os.statvfs(output); free = fs.f_bavail*fs.f_frsize
        writer.json('DISK_BEFORE.json',{'free_bytes':free,'required_bytes':R.FREE_DISK})
        if free < R.FREE_DISK: raise ValueError('Complete original evidence/archive disk gate')
        from ascii94_admission import admit
        writer.json('ADMISSION.json',admit(binding,args.source_sha,output,emit))
        from gh_retention import Store
        from ascii94_lanes import Bank
        from ascii94_load import run as execute
        identity = sources.pin(raw)['sha256']
        store = Store(run/'evidence',run_identity=identity,absolute_math_deadline=entry+R.MATH_WALL)
        bank = Bank(run/'node_lanes',store,run_identity=identity,deadline=entry+R.MATH_WALL)
        source_map = sources.parse(sources.read(root/'SOURCE_MANIFEST.json'))['files']
        terminal_sha = source_map['source/ascii94_terminal.py']['sha256']
        result = execute(binding['parent_root'],args.source_sha,terminal_sha,binding,
                         store,clients,emit,bank=bank)
        from tl_json import project
        writer.json('RESULT.json',project(result))
    except BaseException as exc:
        error = {'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        math_end = time.monotonic(); usage = resource.getrusage(resource.RUSAGE_SELF)
        end = close(math_end)
        def guard():
            if time.monotonic() >= end: hard_exit()
        if store is not None: store.deadline = end
        if writer is not None and error is not None:
            guard()
            try: writer.json('FAILED_PREFIX.json',error)
            except BaseException as exc: secondary.append({'phase':'failure','error':repr(exc)})
        for client in clients:
            if not client.closed:
                guard()
                try: client.abort()
                except BaseException as exc: secondary.append({'phase':'native_abort','error':repr(exc)})
        if bank is not None:
            guard()
            try:
                if bank.active is not None:
                    value = bank.close_failed_active(end,error)
                    writer.json('FAILED_ACTIVE_LANE_CLOSE.json',value)
                    secondary.extend(value['errors'])
                writer.json('COMPLETE_LANE_STATE.json',bank.record())
            except BaseException as exc: secondary.append({'phase':'lane_close','error':repr(exc)})
        if store is not None:
            guard()
            try: closed = store.close(); guard(); writer.json('RETENTION_CLOSE.json',closed)
            except BaseException as exc:
                secondary.append({'phase':'main_close','error':repr(exc)}); guard()
                try: store.preserve_incomplete_index(exc)
                except BaseException as later: secondary.append({'phase':'incomplete_index','error':repr(later)})
        if writer is not None:
            guard()
            try:
                after = sources.inventory(root,args.source_sha)
                parent_after = sources.inventory(Path(binding['parent_root']),R.PARENT_RETENTION_SOURCE)
                from ep_bootstrap import source_after
                projection_after = source_after(Path(binding['projection_root']).resolve(),
                                                binding['projection_source_manifest_sha256'])
                writer.json('SOURCE_AFTER.json',{'own':after,'parent':parent_after,'projection':projection_after})
                if (before['own'] != after or before['complete_parent']['own'] != parent_after):
                    raise ValueError('Complete new/parent source changed during the actual normal')
            except BaseException as exc: secondary.append({'phase':'source_after','error':repr(exc)})
        native_ok = (len(clients) == 1 and clients[0].closed and not clients[0].failed
                     and clients[0].sequence == 26 and len(clients[0].contexts) == 16)
        lanes_ok = bank is not None and bank.active is None and len(bank.finished) == 72
        passed = (error is None and not expired and not secondary and result is not None
                  and result.get('passed') is True and closed is not None
                  and closed['full_readback']['passed'] is True and not store.failed
                  and native_ok and lanes_ok)
        if writer is not None:
            guard()
            try:
                writer.json('PROCESS.json',{'profile':R.PROFILE,'passed_before_archive':passed,
                    'source_manifest_sha256':args.source_sha,'binding_sha256':args.binding_sha,
                    'caps':R.resources(),'native_commands':[c.sequence for c in clients],
                    'native_contexts':[len(c.contexts) for c in clients],
                    'error':error,'preservation_errors':secondary,'work_expired':expired,
                    'math_wall_seconds':math_end-entry,'closing_deadline_offset':end-entry,
                    'math_user_cpu_seconds':usage.ru_utime,'math_system_cpu_seconds':usage.ru_stime,
                    'max_rss_kib':usage.ru_maxrss,'native_complete':native_ok,'all72_lanes_complete':lanes_ok,
                    'scope':R.SEMANTICS,'deployment_sampling_implemented':False,
                    'foundation_or_projection_computation_here':False})
            except BaseException as exc:
                secondary.append({'phase':'process_record','error':repr(exc)}); passed = False
            guard()
            try:
                # Extra explicit path envelope supports the conservative ZIP
                # header bound; every complete file still enters old full I/O.
                for path in (output/'run').rglob('*'):
                    if path.is_symlink(): raise ValueError('No symlink in actual run tree')
                    if path.is_file() and len(path.relative_to(output/'run').as_posix().encode('utf-8')) > 1024:
                        raise ValueError('Predeclared archive member path envelope')
                guard()
                archive = io.make_archive(output/'run',output/'ORIGINALS.zip',file_cap=R.FILE_CAP,
                    count_cap=R.MAX_FILES+768,total_cap=R.EVIDENCE_CAP+R.RUN_META_CAP,archive_cap=R.ARCHIVE_CAP)
                guard(); io.write_file(output/'ARCHIVE_REPORT.json',io.json_bytes(archive),R.RUN_META_CAP)
            except BaseException as exc:
                secondary.append({'phase':'archive','error':repr(exc)}); passed = False
        guard()
        receipt = {'schema':'ndu.ascii94.receipt.v1','passed':bool(passed and archive and not secondary),
            'source_manifest_sha256':None if args is None else args.source_sha,
            'binding_sha256':None if args is None else args.binding_sha,
            'error':error,'preservation_errors':secondary,
            'archive':None if archive is None else {k:archive[k] for k in ('path','bytes','sha256','member_count','passed')},
            'wall_seconds':time.monotonic()-entry,'closing_seconds':time.monotonic()-math_end,
            'deadline_retains_only_prior_durable_prefix':True,'automatic_retry':False,
            'attempted_bias_proposals':None if result is None else result['attempted_bias_proposals'],
            'accepted_local':None if result is None else result['comparison']['accepted_local'],
            'decision':None if result is None else result['comparison']['decision'],
            'completed_node_lanes':0 if bank is None else len(bank.finished),
            'external_model_adoption':False,'new_holdout_or_global_optimum_claimed':False}
        if writer is not None:
            io.write_file(output/'RECEIPT.json',io.json_bytes(receipt),2 << 20)
        guard(); print(json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
        guard(); os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__': main()
