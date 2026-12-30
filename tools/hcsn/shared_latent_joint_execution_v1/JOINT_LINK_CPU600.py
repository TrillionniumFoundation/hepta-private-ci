"""Run the frozen joint-law and additive link menus once; preserve all original rows."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import traceback
import zipfile

ARCHIVES = {
    'v1': {'name': 'JOINT_LAW_SOURCE_ONLY_282018_v1.zip', 'bytes': 83246,
           'sha256': '340b132398e14223e21bdd135bfbcf589c4c623349279c7f9920ee32f9cf8b62', 'members': 21},
    'v11': {'name': 'JOINT_LAW_LINK_V11_SOURCE_ONLY_282018_v1.zip', 'bytes': 31538,
            'sha256': '9128e06620c98b7c6a6f16bdc1a704f34f4e937184d5e31dc121c75e57af424a', 'members': 11}}
PINS = {'v1': ('SOURCE_PINS.json', '8b8dc6d080f2c05df34beed71c60bdfe056097fd5a1b5ca18341fdf35ca24fff'),
        'v11': ('V11_SOURCE_PINS.json', '2dd2bfe6da283903fb6d8c0f9c61af303a5f002ab961c60d30a24c8193d9dbd2')}
PART_BYTES = 2 * 1024 * 1024
PARTS = ['JOINT_ACTUAL.part%03d' % i for i in range(16)]
LOGS = [label + suffix for label in ('V1', 'V1_SAVED', 'V11')
        for suffix in ('.stdout', '.stderr')]
COPIES = {'V1_QUALIFICATION.json': 'v1_actual/QUALIFICATION.json',
          'V1_SAVED_AUDIT_REPORT.json': 'v1_saved/AUDIT_REPORT.json',
          'V11_SUMMARY.json': 'v11_actual/SUMMARY.json',
          'C04_STEP.json': 'v11_actual/C04_STEP.json'}
ARTIFACTS = PARTS + LOGS + list(COPIES) + ['JOINT_MANIFEST.json', 'JOINT_RECEIPT.json']


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, raw, create=False):
    with path.open('xb' if create else 'wb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError('artifact full byte readback mismatch: ' + path.name)


def encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2) + '\n').encode()


def regular(path):
    if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('regular immutable input required')
    return path.read_bytes()


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main():
    root = Path.cwd().resolve()
    for name in ARTIFACTS:
        write(root / name, b'', create=True)
    receipt = {'schema': 'hepta.shared_latent_joint.wrapper.v1', 'state': 'STARTED',
               'source_archives': ARCHIVES, 'execution_location': 'external_owner_must_bind',
               'normal_provider_provenance_claimed_inside_wrapper': False,
               'native_model_calls': 0, 'training_steps': 0, 'optimizer_steps': 0,
               'source_identity_before': {}, 'processes': [], 'error': None}
    started = time.monotonic()
    success = False
    before = {}
    source = {}
    try:
        mount = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve()
        for key, spec in ARCHIVES.items():
            archive = regular(mount / spec['name'])
            if pin(archive) != {k: spec[k] for k in ('bytes', 'sha256')}:
                raise ValueError('externally frozen archive identity mismatch: ' + key)
            destination = root / ('source_' + key)
            destination.mkdir(mode=0o700)
            source[key] = destination
            with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
                members = zipped.infolist()
                if len(members) != spec['members'] or len(set(zipped.namelist())) != len(members):
                    raise ValueError('archive member set is not unique and complete')
                if zipped.testzip() is not None:
                    raise ValueError('complete archive CRC failure')
                before[key] = {}
                for member in members:
                    name = member.filename
                    if (Path(name).name != name or name in ('.', '..') or member.is_dir()
                            or member.file_size > 1048576):
                        raise ValueError('unexpected source archive path or size')
                    raw = zipped.read(name)
                    write(destination / name, raw, create=True)
                    before[key][name] = pin(raw)
            pname, digest = PINS[key]
            raw_pins = regular(destination / pname)
            if pin(raw_pins)['sha256'] != digest:
                raise ValueError('external source pin document mismatch')
            for item in json.loads(raw_pins)['files']:
                if before[key].get(item['path']) != {k: item[k] for k in ('bytes', 'sha256')}:
                    raise ValueError('pinned execution source mismatch')
        receipt['source_identity_before'] = before

        def run(label, argv):
            process = {'label': label, 'argv': argv, 'started': True,
                       'timeout_seconds': 120, 'returncode': None, 'timeout': False}
            receipt['processes'].append(process)
            launch = time.monotonic()
            try:
                with (root / (label + '.stdout')).open('wb') as out, (root / (label + '.stderr')).open('wb') as err:
                    completed = subprocess.run(argv, cwd=root, stdout=out, stderr=err,
                                               timeout=120, preexec_fn=child_limits)
                    process['returncode'] = completed.returncode
            except subprocess.TimeoutExpired:
                process['timeout'] = True
                raise
            finally:
                process['elapsed_seconds'] = time.monotonic() - launch
                for suffix in ('.stdout', '.stderr'):
                    if (root / (label + suffix)).stat().st_size > 65536:
                        raise ValueError('original execution log exceeded 64 KiB cap')
            if process['returncode'] != 0:
                raise RuntimeError(label + ' original frozen menu failed')

        python = [sys.executable, '-E', '-s', '-B']
        run('V1', python + [str(source['v1'] / 'run.py'), '--output', str(root / 'v1_actual')])
        run('V1_SAVED', python + [str(source['v1'] / 'VERIFY_SAVED.py'),
                                 '--input', str(root / 'v1_actual'),
                                 '--source-pins', str(source['v1'] / PINS['v1'][0]),
                                 '--source-pins-sha256', PINS['v1'][1],
                                 '--output', str(root / 'v1_saved')])
        run('V11', python + [str(source['v11'] / 'run_v11.py'),
                            '--v1-source', str(source['v1']), '--output', str(root / 'v11_actual')])
        after = {key: {name: pin(regular(source[key] / name)) for name in rows}
                 for key, rows in before.items()}
        receipt['source_identity_after'] = after
        receipt['source_unchanged'] = before == after
        for key, spec in ARCHIVES.items():
            if pin(regular(mount / spec['name'])) != {k: spec[k] for k in ('bytes', 'sha256')}:
                raise ValueError('source archive changed during execution')
        if before != after:
            raise ValueError('source changed during execution')
        a = json.loads((root / 'v1_actual/QUALIFICATION.json').read_bytes())
        b = json.loads((root / 'v1_saved/AUDIT_REPORT.json').read_bytes())
        c = json.loads((root / 'v11_actual/SUMMARY.json').read_bytes())
        if (a['state'] != 'PASS_FIXED_FINITE_ALGEBRA' or a['checks'] != 17090
                or a['failed_checks'] != 0 or b['status'] != 'PASS_SAVED_ARITHMETIC'
                or b['failures'] != 0 or c['status'] != 'PASS_FIXED_LINK_AND_C04'
                or c['checks'] != 419 or c['failed_checks'] != 0):
            raise ValueError('complete fixed qualification contract not met')
        receipt.update(state='COMPLETE_FIXED_JOINT_AND_LINK', v1_checks=a['checks'],
                       v1_saved_checks=b['checks'], v11_checks=c['checks'],
                       prescribed_controlled_law_updates=1, native_head_updates=0)
        success = True
    except Exception as error:
        receipt.update(state='FAILED_OR_BLOCKED', error={'type': type(error).__name__,
                       'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        rows = {}
        for directory in ('v1_actual', 'v1_saved', 'v11_actual'):
            location = root / directory
            if location.is_dir():
                for path in sorted(location.iterdir()):
                    raw = regular(path)
                    if len(raw) > 4194304:
                        raise ValueError('original result file exceeds declared full-file cap')
                    rows[str(path.relative_to(root))] = raw
        for name in LOGS:
            rows[name] = regular(root / name)
        for target, original in COPIES.items():
            if original in rows:
                write(root / target, rows[original])
        archive_buffer = io.BytesIO()
        with zipfile.ZipFile(archive_buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zipped:
            for name, raw in sorted(rows.items()):
                zipped.writestr(name, raw)
        complete = archive_buffer.getvalue()
        if len(complete) > len(PARTS) * PART_BYTES:
            raise ValueError('complete original output archive exceeds fixed part budget')
        with zipfile.ZipFile(io.BytesIO(complete)) as zipped:
            if set(zipped.namelist()) != set(rows) or zipped.testzip() is not None:
                raise ValueError('output archive member/CRC mismatch')
            if any(zipped.read(name) != raw for name, raw in rows.items()):
                raise ValueError('output archive full member roundtrip mismatch')
        for i, name in enumerate(PARTS):
            write(root / name, complete[i * PART_BYTES:(i + 1) * PART_BYTES])
        manifest = {'schema': 'hepta.shared_latent_joint.original_outputs.v1',
                    'complete_archive': pin(complete), 'all_rows_preserved': True,
                    'members': {name: pin(raw) for name, raw in sorted(rows.items())},
                    'parts': {name: pin(regular(root / name)) for name in PARTS}}
        write(root / 'JOINT_MANIFEST.json', encoded(manifest))
        receipt['elapsed_seconds'] = time.monotonic() - started
        receipt['artifact_pins'] = {name: pin(regular(root / name))
                                    for name in ARTIFACTS if name != 'JOINT_RECEIPT.json'}
        write(root / 'JOINT_RECEIPT.json', encoded(receipt))
    print(json.dumps({key: receipt.get(key) for key in
                     ('state', 'elapsed_seconds', 'v1_checks', 'v1_saved_checks', 'v11_checks', 'error')}))
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
