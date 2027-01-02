"""Exact saved inventories are required; no live discovery or fallback profile."""
import ctypes
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
from frozen_io_r1 import MIB, need, read, pin, identity, canonical, strict, sha, input_guard


def isolate(parent_pid, wall_seconds, cpu=(120,125), require_new_session=True):
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.ignore_environment == 1
         and sys.dont_write_bytecode and sys.flags.optimize == 0, 'fresh -I -S -B process')
    need(platform.system() == 'Linux' and platform.machine().lower() in ('x86_64','amd64')
         and sys.byteorder == 'little' and ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long) == 8,
         'Linux x86_64 LP64 little endian')
    for number in (signal.SIGALRM, signal.SIGXCPU):
        signal.signal(number, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM,signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, wall_seconds)
    resource.setrlimit(resource.RLIMIT_CPU, cpu)
    resource.setrlimit(resource.RLIMIT_AS, (1024*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16*MIB,16*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    need(type(parent_pid) is int and parent_pid > 1 and os.getppid() == parent_pid, 'original parent before bind')
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong]*4
    libc.prctl.restype = ctypes.c_int
    need(libc.prctl(1,signal.SIGKILL,0,0,0) == 0, 'set parent-death SIGKILL')
    current = ctypes.c_int()
    address = ctypes.cast(ctypes.byref(current),ctypes.c_void_p).value
    need(libc.prctl(2,address,0,0,0) == 0 and current.value == signal.SIGKILL
         and os.getppid() == parent_pid, 'get parent-death and original parent after bind')
    if require_new_session:
        need(os.getpgrp() == os.getsid(0) == os.getpid(), 'new supervised process session')


def runtime_identity(path):
    real = Path(path).resolve(strict=True)
    return {'path': str(path), 'resolved': str(real), **identity(read(real,64*MIB,runtime=True))}


def match(row):
    actual = runtime_identity(row['path'])
    need(actual['bytes'] == row['bytes'] and actual['sha256'] == row['sha256']
         and ('resolved' not in row or actual['resolved'] == row['resolved']), 'frozen runtime file')
    return actual


class Guard:
    def __init__(self, root, binding_sha):
        self.root = Path(root).resolve(strict=True)
        self.inputs = self.root/'inputs'
        self.binding_sha = binding_sha
        raw = read(self.inputs/'EXECUTION_BINDING_R1.private.json')
        need(sha(raw) == binding_sha, 'binding SHA')
        self.binding = strict(raw)
        need(self.binding['schema'] == 'gaussian-forecast.execution-binding.r1'
             and self.binding['status'] == 'frozen_reviewed_for_one_execution', 'unresolved draft cannot execute')
        self.runtime = strict(pin(self.inputs/'ENVIRONMENT_OBSERVATION.json', self.binding['runtime']['environment']))
        self.helper = strict(pin(self.inputs/'HELPER_STARTUP_OBSERVATION.json', self.binding['runtime']['helper']))
        self.cache = strict(pin(self.inputs/'BYTECODE_OBSERVATION.json', self.binding['runtime']['bytecode']))
        self.compiler = strict(pin(self.inputs/'COMPILER_SOURCE_INVENTORY.json', self.binding['compiler']['inventory']))
        self.compiler_root = Path(self.binding['compiler']['path']).resolve(strict=True)

    def inputs_guard(self):
        return input_guard(self.inputs,self.binding,self.binding_sha)

    def compiler_guard(self, check_wall):
        manifest = self.compiler
        need(manifest['commit'] == self.binding['compiler']['commit']
             == 'dc7c2d68440cc030426054e19665b6f20a85290a', 'fixed official dc7 compiler')
        need(read(self.compiler_root/'.git'/'HEAD',128) == (manifest['commit']+'\n').encode(), 'detached compiler HEAD')
        expected = {r['path']:r for r in manifest['files']}
        need(len(expected) == len(manifest['files']) == 3546, 'whole compiler source count')
        rows = []
        for path in sorted(self.compiler_root.rglob('*')):
            relative = path.relative_to(self.compiler_root)
            if relative.parts[0] == '.git':
                continue
            info = path.lstat()
            need(not stat.S_ISLNK(info.st_mode), 'no compiler symlinks')
            if stat.S_ISDIR(info.st_mode):
                continue
            name = relative.as_posix()
            need(name in expected and not info.st_mode & 0o111, 'compiler file/mode namespace')
            raw = read(path,8*MIB)
            row = {'path':name,**identity(raw)}
            need(row == expected[name], 'compiler full file identity')
            rows.append(row)
            check_wall()
        rebuilt = canonical({'commit':manifest['commit'],'files':rows,'total_bytes':sum(r['bytes'] for r in rows)})
        need(rebuilt == read(self.inputs/'COMPILER_SOURCE_INVENTORY.json')
             and len(rows) == 3546 and manifest['total_bytes'] == 97229285, 'exact complete Path-ordered compiler inventory')
        return {'commit':manifest['commit'],'files':len(rows),'bytes':manifest['total_bytes'],'sha256':sha(rebuilt)}

    def approved(self, artifact=False):
        env, helper, cache = self.runtime, self.helper, self.cache
        approved = {}
        rows = (env['complete_stdlib_py_and_extension_inventory'] + env['mapped_binary_files']
                + env['linker_dependencies'] + helper['loaded_runtime_files']
                + helper['mapped_binary_files'] + helper['site_pth_files'])
        for row in rows:
            approved[row.get('resolved',str(Path(row['path']).resolve(strict=True)))] = row
        approved[env['python']['executable']['resolved']] = env['python']['executable']
        for row in cache['cache_candidates']+cache['python_path_archives']:
            if row['exists']:
                approved[row.get('resolved',str(Path(row['path']).resolve(strict=True)))] = row
        for row in self.compiler['files']:
            approved[str(self.compiler_root/row['path'])] = row
        for name,row in self.binding['files'].items():
            approved[str(self.inputs/name)] = row
        if artifact:
            receipt = strict(read(self.root/'evidence'/'BUILD_RECEIPT.private.json'))
            path = self.root/'evidence'/'forecast.so'
            approved[str(path)] = {'bytes':receipt['artifact_bytes'],'sha256':receipt['artifact_sha256']}
        return approved

    def observe_runtime(self, artifact=False):
        env = self.runtime
        need(sys.version == env['python']['version']
             and platform.python_implementation() == env['python']['implementation']
             and sys.implementation.cache_tag == env['python']['cache_tag'], 'Python identity')
        need(sys.flags.isolated == sys.flags.no_site == sys.flags.ignore_environment == 1
             and sys.dont_write_bytecode and sys.flags.optimize == 0, 'isolated flags')
        need(sys.pycache_prefix == str(self.root/'empty_bytecode')
             and not list((self.root/'empty_bytecode').iterdir()), 'no bytecode writes or reads from old cache')
        need({'system':platform.system(),'machine':platform.machine(),'byteorder':sys.byteorder,
              'pointer_bytes':ctypes.sizeof(ctypes.c_void_p),'long_bytes':ctypes.sizeof(ctypes.c_long)}
             == env['platform'], 'platform identity')
        need(sorted(os.sched_getaffinity(0)) == env['affinity'], 'frozen affinity')
        need(dict(os.environ) == self.binding['child_environment'], 'full child environment')
        match(env['python']['executable'])
        approved = self.approved(artifact)
        loaded, mapped = [], []
        seen = {}
        def inspect(filename):
            real = str(Path(filename).resolve(strict=True))
            need(real in approved, 'unfrozen runtime path: '+filename)
            if real not in seen:
                observed = runtime_identity(filename)
                need(all(observed[k] == approved[real][k] for k in ('bytes','sha256')), 'runtime byte identity')
                seen[real] = observed
            return seen[real]
        for name,module in sorted(sys.modules.items()):
            filename = getattr(module,'__file__',None)
            if filename and name != '__main__':
                loaded.append({'module':name,**inspect(filename)})
        with Path('/proc/self/maps').open('rb') as stream:
            map_data = stream.read(MIB+1)
        need(len(map_data) <= MIB, 'maps byte cap')
        for line in map_data.decode().splitlines():
            fields = line.split(None,5)
            if len(fields) == 6 and fields[5].startswith('/'):
                need(not fields[5].endswith(' (deleted)'), 'no deleted mappings')
                observed = inspect(fields[5])
                if observed['resolved'] not in {r['resolved'] for r in mapped}:
                    mapped.append(observed)
        need(len(loaded) <= 512 and len(mapped) <= 128, 'runtime observation count')
        return {'python':env['python'],'platform':env['platform'],'affinity':env['affinity'],
                'loaded_files':loaded,'mapped_files':mapped,'artifact_permitted':artifact}

    def full_runtime_guard(self, check_wall, artifact=False):
        env, helper, cache = self.runtime, self.helper, self.cache
        wanted = {r['path']:r for r in env['complete_stdlib_py_and_extension_inventory']}
        need(len(wanted) == len(env['complete_stdlib_py_and_extension_inventory'])
             == self.binding['runtime']['stdlib_count'], 'unique frozen stdlib count')
        actual, seen = {}, set()
        for root in env['stdlib_roots']:
            for path in sorted(Path(root).rglob('*')):
                relative = path.relative_to(root)
                if any(p in ('site-packages','dist-packages','__pycache__') for p in relative.parts):
                    continue
                if not path.is_file() or not (path.suffix == '.py' or '.so' in path.name):
                    continue
                row = runtime_identity(str(path))
                if row['resolved'] in seen:
                    continue
                seen.add(row['resolved'])
                need(str(path) in wanted and row == wanted[str(path)], 'whole stdlib file')
                actual[str(path)] = row
                check_wall()
        need(actual == wanted, 'whole stdlib namespace')
        for row in env['mapped_binary_files']+env['linker_dependencies']+helper['loaded_runtime_files']+helper['mapped_binary_files']:
            match(row)
            check_wall()
        pths = []
        for root in helper['system_site_directories']:
            if Path(root).is_dir():
                pths.extend(str(p) for p in sorted(Path(root).glob('*.pth')))
        need(sorted(pths) == sorted(r['path'] for r in helper['site_pth_files']), 'helper pth namespace')
        for row in helper['site_pth_files']:
            match(row)
        for row in cache['cache_candidates']+cache['python_path_archives']:
            path = Path(row['path'])
            need(path.exists() is row['exists'] and (row['exists'] or not path.is_symlink()), 'cache/path presence')
            if row['exists']:
                match(row)
            check_wall()
        observation = self.observe_runtime(artifact)
        observation.update(stdlib_files=len(actual),cache_candidates=len(cache['cache_candidates']))
        return observation

    def full(self, check_wall, artifact=False):
        result = {'payloads':self.inputs_guard(),'compiler':self.compiler_guard(check_wall),
                  'environment':self.full_runtime_guard(check_wall,artifact)}
        check_wall()
        return result
