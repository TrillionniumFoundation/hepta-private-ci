"""Capture one fresh native field instance and audit saved bits on normal compute."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

PREBUILT_PIN = {'bytes': 626011, 'sha256': 'bf6e5d2c4efe24bf4620808a70526663023d47e245589b7011df834c26936e44'}
BINARY_PIN = {'bytes': 1301424, 'sha256': 'ff97e2cca665883f9a3a0a1309874c97b2c810e0dc026af2f6672e6bd2c36316'}
SOURCE_PIN = {'bytes': 44512, 'sha256': 'cdf09f369c08a368a0c21a8b4b8fab9587aae8a1d40b17cb1c7210dfc524dd0c'}
BUILD_PIN = {'bytes': 2862, 'sha256': '0049b0ef6764e7730c744524632654dc3f1786aa225ed4f2215e5775ca7ac290'}
VERIFIER_PIN = {'bytes': 6961, 'sha256': '85b2d04ee1d0aca2a88cabef26e7c8c8fb9ac76fca6f406c50874df1bf04d195'}
FIXTURE_PIN = {'bytes': 1526, 'sha256': '5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de'}
ARTIFACTS = ['NATIVE_FIELDS.json', 'FIELDS_SAVED_AUDIT.json', 'FIELD_CAPTURE_RECEIPT.json',
             'ORIGINAL_BUILD_RECEIPT.json', 'COLLECT.stdout', 'COLLECT.stderr', 'AUDIT.stdout', 'AUDIT.stderr']
OUTER_MEMBERS = {'BUILD_RECEIPT.json', 'SOURCE_ONLY.zip', 'qvi_fields_collect',
                 'BUILD.stdout', 'BUILD.stderr', 'RUSTC_VERSION.stdout', 'RUSTC_VERSION.stderr',
                 'PROGRAM_HEADERS.stdout', 'PROGRAM_HEADERS.stderr', 'DYNAMIC.stdout', 'DYNAMIC.stderr'}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def checked(path, expected):
    if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('regular immutable input required')
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError('external input pin mismatch: ' + path.name)
    return raw


def write(path, raw, create=False):
    with path.open('xb' if create else 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError('full artifact byte readback mismatch')


def main():
    root = Path.cwd().resolve()
    for name in ARTIFACTS:
        write(root / name, b'', create=True)
    receipt = {'schema': 'hepta.qvi.fields.normal-cpu600.v1', 'status': 'STARTED',
               'prebuilt_archive': PREBUILT_PIN, 'binary': BINARY_PIN, 'source_archive': SOURCE_PIN,
               'build_receipt': BUILD_PIN, 'capture_process_started': 0, 'saved_audit_process_started': 0,
               'capture_returncode': None, 'saved_audit_returncode': None,
               'model_forward_calls': 0, 'derivative_calls': 0, 'training_steps': 0,
               'prior_native_run_field_identity_claimed': False,
               'source_level_constructor_instances_if_capture_succeeds': 1,
               'hardware_primitive_call_count_claimed': False, 'floating_or_libm_error_bound': None}
    success = False
    try:
        mount = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
        archive_path = mount / 'FIELDS_PREBUILT.private.zip'
        archive = checked(archive_path, PREBUILT_PIN)
        fixture = mount / 'teacher.hcsnq'
        checked(fixture, FIXTURE_PIN)
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            if len(zipped.infolist()) != 11 or set(zipped.namelist()) != OUTER_MEMBERS:
                raise ValueError('outer archive member set mismatch')
            if zipped.testzip() is not None:
                raise ValueError('outer archive complete CRC check failed')
            binary, build, source = [zipped.read(n) for n in ('qvi_fields_collect', 'BUILD_RECEIPT.json', 'SOURCE_ONLY.zip')]
        if pin(binary) != BINARY_PIN or pin(build) != BUILD_PIN or pin(source) != SOURCE_PIN:
            raise ValueError('build-to-binary or source archive pin mismatch')
        build_data = json.loads(build)
        if (build_data['status'] != 'BUILT_STATIC_NOT_EXECUTED' or build_data['binary'] != BINARY_PIN
                or not build_data['source_and_compiler_unchanged'] or not build_data['static_linkage_verified']):
            raise ValueError('external normal build provenance is incomplete')
        with zipfile.ZipFile(io.BytesIO(source)) as zipped:
            if len(zipped.infolist()) != 13 or len(set(zipped.namelist())) != 13 or zipped.testzip() is not None:
                raise ValueError('inner reviewed source archive mismatch')
            verifier = zipped.read('VERIFY_FIELDS_SAVED.py')
        if pin(verifier) != VERIFIER_PIN:
            raise ValueError('independent saved verifier source changed')
        staged, actual = root / 'field_capture_inputs', root / 'field_capture_actual'
        staged.mkdir(mode=0o700); actual.mkdir(mode=0o700)
        executable, verify_path = staged / 'qvi_fields_collect', staged / 'VERIFY_FIELDS_SAVED.py'
        write(executable, binary, create=True); executable.chmod(0o700)
        write(verify_path, verifier, create=True)
        write(root / 'ORIGINAL_BUILD_RECEIPT.json', build)

        def run(label, argv, timeout):
            with (root / (label + '.stdout')).open('wb') as out, (root / (label + '.stderr')).open('wb') as err:
                completed = subprocess.run(argv, cwd=actual, stdout=out, stderr=err, timeout=timeout)
                out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
            for suffix in ('.stdout', '.stderr'):
                if (root / (label + suffix)).stat().st_size > 65536:
                    raise ValueError('fixed capture/audit log cap exceeded')
            return completed.returncode

        snapshot = actual / 'NATIVE_FIELDS.json'
        receipt['capture_process_started'] = 1
        receipt['capture_returncode'] = run('COLLECT', [str(executable), str(snapshot)], 30)
        if receipt['capture_returncode'] != 0:
            raise RuntimeError('native field capture failed')
        snap = snapshot.read_bytes()
        if not 0 < len(snap) <= 16384:
            raise ValueError('complete field snapshot byte cap')
        snapshot_pin = pin(snap)
        receipt['actual_snapshot'] = snapshot_pin
        write(root / 'NATIVE_FIELDS.json', snap)
        audit = actual / 'FIELDS_SAVED_AUDIT.json'
        receipt['saved_audit_process_started'] = 1
        argv = [sys.executable, '-I', '-S', '-B', str(verify_path), '--snapshot', str(snapshot),
                '--snapshot-bytes', str(len(snap)), '--snapshot-sha256', snapshot_pin['sha256'],
                '--model-fixture', str(fixture), '--output', str(audit)]
        receipt['saved_audit_returncode'] = run('AUDIT', argv, 30)
        if audit.exists():
            audit_raw = audit.read_bytes()
            if len(audit_raw) > 65536:
                raise ValueError('saved audit report byte cap')
            write(root / 'FIELDS_SAVED_AUDIT.json', audit_raw)
            receipt['actual_saved_audit'] = pin(audit_raw)
        if receipt['saved_audit_returncode'] != 0:
            raise RuntimeError('independent saved-bit/header verification failed')
        saved = json.loads(audit_raw)
        if saved['checks'] != 124 or saved['failed'] != 0 or saved['receipt_only_checks'] != 3:
            raise ValueError('complete saved verifier result does not match the fixed menu')
        checked(archive_path, PREBUILT_PIN); checked(fixture, FIXTURE_PIN)
        checked(executable, BINARY_PIN); checked(verify_path, VERIFIER_PIN)
        if snapshot.read_bytes() != snap:
            raise ValueError('native snapshot changed during saved verification')
        receipt.update(status='NEW_NATIVE_FIELDS_CAPTURED_SAVED_BITS_VERIFIED', saved_checks=124,
                       saved_failures=0, receipt_only_saved_checks=3, captured_f64_values=105,
                       source_and_binary_unchanged=True, actual_snapshot_unchanged=True)
        success = True
    except Exception as error:
        receipt.update(status='CAPTURE_OR_SAVED_AUDIT_FAILED_OR_BLOCKED',
                       error_type=type(error).__name__, error=str(error))
    receipt['artifact_pins'] = {name: pin((root / name).read_bytes())
                                for name in ARTIFACTS if name != 'FIELD_CAPTURE_RECEIPT.json'}
    write(root / 'FIELD_CAPTURE_RECEIPT.json', (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'status': receipt['status'], 'actual_snapshot': receipt.get('actual_snapshot'),
                      'saved_checks': receipt.get('saved_checks'), 'saved_failures': receipt.get('saved_failures'),
                      'prior_native_run_field_identity_claimed': False, 'error': receipt.get('error')}))
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
