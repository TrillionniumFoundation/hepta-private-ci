"""One bounded offline build/test of the isolated NDU library integration.

Two fixed Cargo commands, one original 25-call synthetic suite, one API compile
contract. No actual checkpoint, neural forward, policy solve or provider job.
"""
import time
ENTRY = time.monotonic()
from pathlib import Path
import ctypes
import hashlib
import json
import math
import os
import re
import resource
import signal
import stat
import subprocess
import sys
import traceback
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    digest = hashlib.sha256(); size = 0
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk); size += len(chunk)
    return {'bytes': size, 'sha256': digest.hexdigest()}


def raw_identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def cpu(which):
    usage = resource.getrusage(which)
    return usage.ru_utime + usage.ru_stime


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with Path(path).open('xb') as file:
        require(file.write(raw) == len(raw), 'complete receipt write')
        file.flush(); os.fsync(file.fileno())
    require(Path(path).read_bytes() == raw, 'receipt full readback')
    return raw_identity(raw)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def current_children():
    # Empty glob is not evidence of zero children. Require the actual interface.
    task = Path('/proc/self/task')
    threads = sorted(p for p in task.iterdir() if p.name.isdigit() and p.is_dir())
    require(threads and (task/str(os.getpid())/'children').is_file(), 'observable Linux child interface')
    result = set()
    for directory in threads:
        result.update(int(x) for x in (directory/'children').read_text().split())
    return sorted(result)


def usage_record(usage):
    return {'user_CPU': usage.ru_utime, 'system_CPU': usage.ru_stime,
            'CPU': usage.ru_utime + usage.ru_stime, 'max_RSS_kib': usage.ru_maxrss}


def reap_adopted(timeout):
    """Only called after empty-child isolation AND a returned owned Popen PID."""
    deadline = time.monotonic() + timeout
    reaped = []
    while True:
        while True:
            try:
                pid, status, usage = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                pid = 0
            if not pid:
                break
            reaped.append({'pid': pid, 'wait_status': status, 'usage': usage_record(usage)})
        alive = current_children()
        if not alive or time.monotonic() >= deadline:
            return reaped, alive
        for pid in alive:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(0.01)


def wait_direct(process, deadline):
    while True:
        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if pid:
            process.returncode = os.waitstatus_to_exitcode(status)
            return status, usage
        if time.monotonic() >= deadline:
            raise TimeoutError('fixed combined wall leaves cleanup/retention reserve')
        time.sleep(0.01)


def alarm(signum, frame):
    raise TimeoutError('setup, commands and complete archive watchdog')


def source_check(root, protocol):
    source = root/'source'
    manifest_path = source/'SOURCE_FILES.json'
    require(identity(manifest_path) == protocol['source_manifest'], 'fixed complete source manifest')
    manifest = json.loads(manifest_path.read_bytes())
    expected = set(manifest['files']) | {'SOURCE_FILES.json'}
    actual = set()
    for path in source.rglob('*'):
        require(not path.is_symlink(), 'source symlink refused')
        if path.is_file():
            actual.add(str(path.relative_to(source)))
    require(actual == expected, 'complete source file set')
    for relative, pin in manifest['files'].items():
        require(identity(source/relative) == pin, 'complete source file: '+relative)
    require(identity(source/'crates/weight-program-native/SOURCE_BINDING.json') ==
            protocol['native_manifest'], 'current native named-source binding')
    for relative, pin in protocol['support_files'].items():
        require(identity(root/relative) == pin, 'complete support identity: '+relative)
    return manifest


def toolchain_check(protocol):
    for name, item in protocol['toolchain'].items():
        require(stat.S_ISREG(os.stat(item['path'], follow_symlinks=False).st_mode),
                'regular pinned tool: '+name)
        require(identity(item['path']) == item['pin'], 'complete tool bytes: '+name)
    require(Path(sys.executable).resolve() == Path(protocol['toolchain']['python']['path']),
            'actual Python identity')
    require(Path(protocol['cargo_shim']).resolve() == Path(protocol['toolchain']['rustup']['path']),
            'cargo shim resolves to pinned rustup')


def check_test_output(index, stdout, protocol, root):
    text = stdout.decode('utf-8')
    summaries = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;', text)
    require(summaries == [('1', '0', '0', '0', '0')], 'exact one complete test, no ignored/filtered cases')
    if index == 0:
        begin = b'BEGIN_ORIGINAL_FIXED_NDU_TRACE\n'; end = b'\nEND_ORIGINAL_FIXED_NDU_TRACE'
        require(stdout.count(begin) == stdout.count(end) == 1, 'one complete original trace framing')
        trace = stdout.split(begin, 1)[1].split(end, 1)[0]
        expected = (root/protocol['original_trace_path']).read_bytes()
        require(len(trace) <= 4*1024*1024 and trace == expected, 'new library trace equals original complete qualified trace')
        marker = b'NDU_PATHCRATE_FIXED_COUNTS methods=8 verifier_calls=25 well_formed=11 rejected=14'
        require(stdout.count(marker) == 1, 'fixed eight-method verifier extent')
        require(len(re.findall(rb'^BEGIN_METHOD [1-8] ', trace, re.M)) == 8 and
                len(re.findall(rb'^PASS_METHOD [1-8] ', trace, re.M)) == 8,
                'all original method prefixes completed')
        return {'test_count':1, 'methods':8, 'verifier_calls':25, 'well_formed_results':11,
                'typed_rejections':14, 'original_trace_byte_identical':True,
                'trace':raw_identity(trace), 'actual_model_calls':0}
    require(index == 1 and 'public_reexport_keeps_the_four_distinct_typed_profiles' in text,
            'fixed four-profile public API compile contract')
    return {'test_count':1, 'verifier_calls':0, 'actual_model_calls':0,
            'scope':'public function signature and path compile contract only'}


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError('unoptimized owner required before source assertions')
    require(len(sys.argv) == 2, 'one fixed root argument')
    root = Path(sys.argv[1])
    owned = isolated = launched = False
    protocol = None; output = None; reserve = None; process = None; direct_usage = None
    child_origin = cpu(resource.RUSAGE_CHILDREN)
    commands = []; error = None; cleanup_incomplete = False; cost_partial = False
    unexpected_children = []; archive = None; binaries = []
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.01, 105-(time.monotonic()-ENTRY)))
    try:
        protocol_path = root/'BUILD_PROTOCOL_FROZEN.json'
        protocol_raw = protocol_path.read_bytes(); protocol = json.loads(protocol_raw)
        require(protocol['status'] == 'APPROVED_FIXED_METHOD', 'approved frozen build protocol')
        require(str(root) == protocol['remote_root'] and root.is_absolute() and not root.is_symlink(),
                'fixed isolated root')
        require(identity(__file__) == protocol['owner'], 'complete owner source identity')
        toolchain_check(protocol)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (65, 70))
        # Child soft/hard4GiB must be <= the inherited owner hard limit.
        resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 4*1024**3))
        output = root/protocol['output_directory']; output.mkdir(exist_ok=False); owned = True
        save(output/'PROTOCOL_COPY.json', protocol)
        volume = os.statvfs(root); free = volume.f_bavail*volume.f_frsize
        require(free >= 2*1024**3, 'minimum actual source/target/evidence volume headroom')
        save(output/'STORAGE_PREFLIGHT.json', {'path':str(root),'device':root.stat().st_dev,'free_bytes':free})
        reserve = output/'receipt-reserve.bin'
        reserve_bytes = hashlib.shake_256(b'hepta.ndu.pathcrate.build.receipt.v1').digest(1024**2)
        require(raw_identity(reserve_bytes) == protocol['physical_reserve'], 'fixed reserve content')
        with reserve.open('xb') as file:
            os.posix_fallocate(file.fileno(), 0, len(reserve_bytes))
            require(file.write(reserve_bytes) == len(reserve_bytes), 'complete reserve write')
            file.flush(); os.fsync(file.fileno())
        require(reserve.stat().st_blocks*512 >= len(reserve_bytes) and reserve.read_bytes() == reserve_bytes,
                'physical reserve allocated, fsynced and fully read back')
        require(current_children() == [], 'initial child isolation; never clean foreign preexisting children')
        libc = ctypes.CDLL(None, use_errno=True)
        require(libc.prctl(36, 1, 0, 0, 0) == 0, 'Linux child subreaper setup')
        observed = ctypes.c_int(0)
        require(libc.prctl(37, ctypes.byref(observed), 0, 0, 0) == 0 and observed.value == 1,
                'observed child subreaper mode')
        require(current_children() == [], 'empty child set after subreaper admission')
        isolated = True
        source_check(root, protocol)
        target = root/'target_v1'; target.mkdir(exist_ok=False)
        temporary = root/'tmp_v1'; temporary.mkdir(exist_ok=False)
        cargo_home = root/'cargo_home_v1'; cargo_home.mkdir(exist_ok=False)
        registry = Path(protocol['registry_cache'])
        require(registry.is_dir() and not registry.is_symlink(), 'verified isolated registry snapshot')
        bulk = json.loads((root/'support/CACHE_BULK_MANIFEST.json').read_bytes())
        cache_files = {}
        for name, pin in bulk.items():
            require(name.startswith('registry_snapshot/'), 'fixed cache manifest prefix')
            relative = name.removeprefix('registry_snapshot/')
            require(relative and not Path(relative).is_absolute() and '..' not in Path(relative).parts,
                    'bounded relative cache member')
            cache_files[relative] = pin
        observed_cache = set()
        for path in registry.rglob('*'):
            require(not path.is_symlink(), 'cache snapshot symlink refused')
            if path.is_file(): observed_cache.add(str(path.relative_to(registry)))
        require(observed_cache == set(cache_files), 'complete isolated cache snapshot')
        private_registry = cargo_home/'registry'; private_registry.mkdir(exist_ok=False)
        for relative, pin in sorted(cache_files.items()):
            original = registry/relative
            require(identity(original) == pin, 'exact restored cache input: '+relative)
            raw = original.read_bytes(); require(raw_identity(raw) == pin, 'stable cache copy source')
            destination = private_registry/relative; destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as file:
                require(file.write(raw) == len(raw), 'complete private cache copy')
                file.flush(); os.fsync(file.fileno())
            require(identity(destination) == pin, 'exact private cache readback: '+relative)
        save(output/'PRIVATE_REGISTRY_COPY.json', {'source':str(registry), 'destination':str(private_registry),
             'members':cache_files, 'shared_snapshot_written':False, 'network_or_install_calls':0})
        # Cargo may extract and update only this private cache; the qualified
        # shared archive/index snapshot is never used as a writable registry.
        environment = os.environ.copy()
        for key in list(environment):
            if key.startswith(('CARGO_', 'RUSTUP_', 'RUSTC_', 'RUSTFLAGS', 'RUSTDOC')):
                environment.pop(key)
        environment.update(protocol['environment'])
        environment.update(CARGO_TARGET_DIR=str(target), TMPDIR=str(temporary), CARGO_HOME=str(cargo_home),
                           RUSTC=protocol['toolchain']['rustc']['path'])
        require(protocol['environment']['CARGO_NET_OFFLINE'] == 'true', 'offline environment')
        require(len(protocol['commands']) == 2, 'fixed two-command extent')
        journal = output/'COMMANDS.jsonl'
        for index, item in enumerate(protocol['commands']):
            remaining = 59 - (cpu(resource.RUSAGE_CHILDREN)-child_origin) - cpu(resource.RUSAGE_SELF)
            require(remaining > 0 and time.monotonic()-ENTRY < 90, 'remaining fixed build budget')
            argv = item['argv']
            require(argv[:5] == [protocol['cargo_shim'], '+1.95.0', 'test', '--locked', '--offline'],
                    'fixed offline Rust toolchain command')
            row = {'index':index,'argv':argv,'cwd':item['cwd'],'child_reaped':False,
                   'dispatch_attempted':False,'exit_code':None,'error':None}
            commands.append(row); direct_usage = None; process = None
            outpath=output/f'{index:02d}.stdout'; errpath=output/f'{index:02d}.stderr'
            with journal.open('ab') as log:
                log.write((json.dumps({'dispatch_intent':row},sort_keys=True)+'\n').encode());log.flush();os.fsync(log.fileno())
            before=time.monotonic()
            def child_limits():
                soft=max(1,math.ceil(remaining)); resource.setrlimit(resource.RLIMIT_CPU,(soft,soft+1))
                resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
                resource.setrlimit(resource.RLIMIT_CORE,(0,0))
                resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024**2,256*1024**2))
            with outpath.open('xb') as stdout, errpath.open('xb') as stderr:
                try:
                    row['dispatch_attempted']=True
                    process=subprocess.Popen(argv,cwd=root/'source'/item['cwd'],env=environment,
                        stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
                    launched=True;row['pid']=process.pid
                    wait_status,direct_usage=wait_direct(process,ENTRY+90)
                    row.update(wait_status=wait_status,exit_code=process.returncode,child_reaped=True,
                               waited_direct_child=usage_record(direct_usage))
                except BaseException:
                    row['error']=traceback.format_exc()
                    if process is not None and direct_usage is None:
                        try:
                            try:os.killpg(process.pid,signal.SIGKILL)
                            except ProcessLookupError:pass
                            wait_status,direct_usage=wait_direct(process,time.monotonic()+5)
                            row.update(wait_status=wait_status,exit_code=process.returncode,child_reaped=True,
                                       waited_direct_child=usage_record(direct_usage))
                        except BaseException:
                            cleanup_incomplete=True;cost_partial=True
                            row['cleanup_error']=traceback.format_exc()
                    raise
                finally:
                    if isolated and launched and row.get('pid'):
                        extra,alive=reap_adopted(5)
                        row['adopted_children_reaped']=extra;row['remaining_owned_children']=alive
                        unexpected_children.extend(extra)
                        if alive:cleanup_incomplete=True;cost_partial=True
                    stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
                    row['wall_seconds_including_cleanup']=time.monotonic()-before
                    row['stdout']=identity(outpath);row['stderr']=identity(errpath)
                    save(output/f'{index:02d}.COMMAND.json',row)
            require(row['child_reaped'] and row['exit_code']==0 and not row['error'], 'command failed; no retry')
            require(not row.get('adopted_children_reaped') and not row.get('remaining_owned_children'),
                    'normal-exit residual descendants permanently fail')
            require(outpath.stat().st_size <= 8*1024**2 and errpath.stat().st_size <= 8*1024**2,
                    'complete bounded command logs')
            evidence=check_test_output(index,outpath.read_bytes(),protocol,root)
            save(output/f'{index:02d}.TEST_CHECK.json',evidence)
            row['test_evidence']=evidence
            pattern=re.compile(item['test_binary_pattern'])
            matches=[p for p in (target/'release/deps').iterdir()
                     if pattern.fullmatch(p.name) and p.is_file() and not p.is_symlink() and p.stat().st_mode & 0o111]
            require(len(matches)==1, 'unique new-target test executable')
            binary=output/item['retained_binary']
            raw=matches[0].read_bytes();require(len(raw)<=32*1024**2,'bounded fixed test binary')
            with binary.open('xb') as file:file.write(raw);file.flush();os.fsync(file.fileno())
            require(binary.read_bytes()==raw,'complete retained test ELF')
            binaries.append({'source_path':str(matches[0]),'retained':binary.name,'pin':raw_identity(raw)})
            require(cpu(resource.RUSAGE_CHILDREN)-child_origin+cpu(resource.RUSAGE_SELF)<=60,
                    'complete accumulated command CPU gate')
        source_check(root,protocol);toolchain_check(protocol)
        for relative, pin in cache_files.items():
            require(identity(registry/relative) == pin, 'shared cache snapshot unchanged: '+relative)
        require(identity(__file__)==protocol['owner'] and (root/'BUILD_PROTOCOL_FROZEN.json').read_bytes()==protocol_raw,
                'owner and protocol unchanged')
        require(current_children()==[], 'no observed children before evidence sealing')
        save(output/'PRE_FINAL.json',{'status':'COMPLETE_TWO_TESTS_PENDING_FINAL_COST',
             'commands':commands,'binaries':binaries,'source_manifest':protocol['source_manifest'],
             'native_manifest':protocol['native_manifest'],'new_actual_checkpoint_NN_DP_solver_calls':0})
        files={}
        for path in sorted((root/'source').rglob('*')):
            if path.is_file():files['source/'+str(path.relative_to(root/'source'))]=path
        for path in sorted((root/'support').rglob('*')):
            if path.is_file():files['support/'+str(path.relative_to(root/'support'))]=path
        for path in sorted(output.iterdir()):
            if path.is_file() and path.name!='receipt-reserve.bin':files['execution/'+path.name]=path
        files['BUILD_PROTOCOL_FROZEN.json']=root/'BUILD_PROTOCOL_FROZEN.json'
        files['qualify_once.py']=Path(__file__)
        archived={name:identity(path) for name,path in files.items()}
        require(sum(x['bytes'] for x in archived.values())<=64*1024**2, 'complete evidence input cap')
        archive_path=output/'COMPLETE_EVIDENCE.zip'
        with archive_path.open('xb') as file:
            with zipfile.ZipFile(file,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zipped:
                for name,path in files.items():zipped.write(path,name)
            file.flush();os.fsync(file.fileno())
        with zipfile.ZipFile(archive_path) as zipped:
            require(set(zipped.namelist())==set(archived),'complete archive member set')
            for name,pin in archived.items():require(raw_identity(zipped.read(name))==pin,'complete archive member readback')
        archive={'path':archive_path.name,'pin':identity(archive_path),'members':archived}
        sync_directory(output)
    except BaseException:
        error=traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if isolated and launched:
            try:
                if process is not None and direct_usage is None:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    wait_status,direct_usage=wait_direct(process,time.monotonic()+5)
                    if commands:
                        commands[-1].update(child_reaped=True,exit_code=process.returncode,
                            wait_status=wait_status,waited_direct_child=usage_record(direct_usage))
                extra,alive=reap_adopted(5);unexpected_children.extend(extra)
                if alive:cleanup_incomplete=True;cost_partial=True
            except BaseException:
                cleanup_incomplete=True;cost_partial=True
                error=(error or '')+'\nFINAL_CLEANUP: '+traceback.format_exc()
        if reserve is not None and owned:
            try:reserve.unlink(missing_ok=True)
            except BaseException:error=(error or '')+'\nRESERVE_RELEASE: '+traceback.format_exc()
    self_cpu=cpu(resource.RUSAGE_SELF);child_final=cpu(resource.RUSAGE_CHILDREN)
    child_cpu=child_final-child_origin;combined=self_cpu+child_cpu;wall=time.monotonic()-ENTRY
    finite=all(math.isfinite(x) and x>=0 for x in (self_cpu,child_cpu,combined,wall))
    passed=(error is None and len(commands)==2 and archive is not None and not unexpected_children
            and not cleanup_incomplete and not cost_partial and finite and combined<=60 and wall<=100)
    result={'schema':'hepta.ndu-pathcrate.integration-qualification.v1','status':'PASS' if passed else 'FAILED_PRESERVED_NO_RETRY',
        'error':error,'commands':commands,'binaries':binaries,'archive':archive,
        'source_manifest':None if protocol is None else protocol['source_manifest'],
        'native_manifest':None if protocol is None else protocol['native_manifest'],
        'full_owner_CPU_seconds_through_snapshot':self_cpu,'reaped_children_CPU_seconds':child_cpu,
        'initial_RUSAGE_CHILDREN_CPU':child_origin,'final_RUSAGE_CHILDREN_CPU':child_final,
        'combined_CPU_seconds_through_snapshot':combined,'entry_wall_seconds_through_snapshot':wall,
        'cost_partial':cost_partial,'cleanup_incomplete':cleanup_incomplete,'unexpected_adopted_children':unexpected_children,
        'successful_cost_gate_passed':finite and combined<=60 and wall<=100,
        'cost_scope':'Full waited/reaped command family and owner RUSAGE_SELF through source/tool checks, artifact copies, ZIP/hash/full readback. Entry wall includes imports after first time import. Final small terminal JSON/fsync/stdout tail excluded; post-persist stdout observation and outer process receipt retained separately. Per-process RLIMIT_CPU is not an aggregate live process-tree meter.',
        'new_actual_checkpoint_world_NN_DP_solver_calls':0,'synthetic_original_verifier_calls_if_complete':25,
        'new_model_attestation_or_MCP_CLI_authority':False,'original_standalone_receipt_not_replaced':True}
    try:
        if owned:
            save(output/'RESULT.json',result);sync_directory(output)
    except BaseException:
        passed=False;result['status']='FAILED_TERMINAL_PERSISTENCE';result['terminal_error']=traceback.format_exc()
    final_cpu=cpu(resource.RUSAGE_SELF)+cpu(resource.RUSAGE_CHILDREN)-child_origin
    final_wall=time.monotonic()-ENTRY
    if not (math.isfinite(final_cpu) and math.isfinite(final_wall) and final_cpu<=60 and final_wall<=100):
        passed=False
    print(json.dumps({'status':'PASS' if passed else 'FAILED_PRESERVED_NO_RETRY',
        'result':identity(output/'RESULT.json') if owned and (output/'RESULT.json').is_file() else None,
        'post_persist_combined_CPU':final_cpu,'post_persist_entry_wall':final_wall,
        'terminal_file_error':result.get('terminal_error'),'original_standalone_unchanged':True}),flush=True)
    return 0 if passed else 1


if __name__=='__main__':sys.exit(main())
