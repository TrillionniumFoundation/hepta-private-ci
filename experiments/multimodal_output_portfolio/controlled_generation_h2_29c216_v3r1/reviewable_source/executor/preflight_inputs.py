"""One source-only existing-host byte probe; never opens an NPZ as arrays."""
from pathlib import Path
import argparse, hashlib, importlib.metadata, json, os, platform, resource
import shutil, signal, stat, sys, time, traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
import h2_io as io
import h2_qualification_contract as Q


def full_file(descriptor):
    if (set(descriptor) != {'path', 'bytes', 'sha256'} or
            not Path(descriptor['path']).is_absolute() or
            type(descriptor['bytes']) is not int or not 0 <= descriptor['bytes'] <= 16 << 20):
        raise ValueError('Exact bounded existing input file descriptor')
    io.digest(descriptor['sha256'])
    fd = os.open(descriptor['path'], os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size != descriptor['bytes']:
            raise ValueError('Existing regular exact-size input')
        digest = hashlib.sha256(); count = 0
        while True:
            part = os.read(fd, 1 << 20)
            if not part: break
            count += len(part)
            if count > descriptor['bytes']: raise ValueError('Changed input length')
            digest.update(part)
        after = os.fstat(fd)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns)
        if identity(before) != identity(after): raise ValueError('Input changed during read')
    finally:
        os.close(fd)
    returned = {'path': descriptor['path'], 'bytes': count, 'sha256': digest.hexdigest(),
                'nlink': before.st_nlink, 'mode': stat.S_IMODE(before.st_mode)}
    return returned


def main():
    p = argparse.ArgumentParser()
    for name in ('root', 'source-sha', 'output'): p.add_argument('--' + name, required=True)
    a = p.parse_args(); root = Path(a.root).resolve(strict=True)
    output = io.directory(a.output, exclusive=True)
    writer = io.Writer(output, file_cap=8 << 20, count_cap=96, total_cap=8 << 20)
    writer.json('REQUEST.json', vars(a)); began = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (35, 40))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def timeout(signum, frame): raise TimeoutError('Source-only preflight signal ' + str(signum))
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout); signal.alarm(50)
    before = None; checks = []; error = None; secondary = []; environment = None; disk = None
    try:
        before = io.source_inventory(root, a.source_sha, Q.SOURCE_CAP)
        writer.json('SOURCE_BEFORE.json', before)
        declaration = io.read_json(root / 'metadata/HOST_INPUTS.json', Q.META_CAP)
        if (declaration['schema'] != 'ndu.H2.existing-host-input-pins.v3' or
                declaration['host'] != 'rog' or declaration['count'] != 24 or
                len(declaration['files']) != 24 or declaration['new_target_paths'] != [] or
                declaration['actual_preflight_result'] is not None):
            raise ValueError('Fixed original 24 public/owner/environment files')
        lock = declaration['original_environment']
        environment = {'executable': sys.executable, 'resolved_executable': str(Path(sys.executable).resolve()),
            'version': sys.version.split()[0], 'implementation': platform.python_implementation(),
            'system': platform.system(), 'machine': platform.machine(), 'byteorder': sys.byteorder,
            'numpy_distribution_version': importlib.metadata.version('numpy'),
            'numpy_imported': 'numpy' in sys.modules}
        writer.json('ENVIRONMENT_METADATA.json', environment)
        if (environment['resolved_executable'] != str(Path(lock['python']['path']).resolve()) or
                any(environment[key] != lock[key] for key in
                    ('version', 'implementation', 'system', 'machine', 'byteorder')) or
                environment['numpy_distribution_version'] != lock['numpy_version'] or
                environment['numpy_imported']):
            raise ValueError('The exact original ROG CPU environment is required')
        for index, row in enumerate(declaration['files']):
            writer.json('%02d.REQUEST.json' % index, row)
            value = full_file(row['file'])
            writer.json('%02d.RETURN.json' % index, value)
            if {k: value[k] for k in ('path', 'bytes', 'sha256')} != row['file']:
                raise ValueError('Full existing input byte identity at index ' + str(index))
            if row['role'] == 'native_executable' and not os.access(row['file']['path'], os.X_OK):
                raise ValueError('Original native file is not executable')
            checks.append({'index': index, 'role': row['role'], 'file': row['file']})
        use = shutil.disk_usage(output)
        disk = {'path': str(output), 'free_bytes': use.free, 'required_free_bytes': Q.MIN_FREE,
                'future_runtime_rechecks_disk': True, 'compression_ratio_assumed': False}
        writer.json('DISK.json', disk)
        if use.free < Q.MIN_FREE: raise ValueError('Insufficient declared H2 evidence/archive capacity')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        try:
            after = io.source_inventory(root, a.source_sha, Q.SOURCE_CAP)
            writer.json('SOURCE_AFTER.json', after)
            if before is not None and after != before: raise ValueError('Frozen source changed')
        except BaseException as exc:
            secondary.append({'phase': 'source_after', 'error': repr(exc)})
    result = {'schema': 'ndu.H2.existing-host-preflight.v3', 'passed': error is None and not secondary,
        'source_manifest_sha256': a.source_sha, 'checks': checks, 'environment': environment, 'disk': disk,
        'error': error, 'preservation_errors': secondary, 'wall_seconds': time.monotonic() - began,
        'new_model_native_codec_encoder_target_calls': 0, 'npz_or_embedding_numeric_decodes': 0,
        'source_only_not_scientific_admission': True, 'automatic_retry': False}
    writer.json('RESULT.json', result)
    print(json.dumps({'passed': result['passed'], 'files_checked': len(checks),
                      'result_sha256': io.sha(io.read_file(output / 'RESULT.json', 8 << 20))}), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
