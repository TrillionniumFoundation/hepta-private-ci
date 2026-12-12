"""Immutable public-input transport for the frozen four-candidate qualification.

New transport wrapper; scientific sources, parameters, targets and gates are
unchanged from the retained 2026-12-07 package. No unseen semantic prompts are
included. Every HTTP body is size-bounded and content-hash checked before import.
"""
import hashlib
import json
from pathlib import Path
import stat
import urllib.request

MAX_FILE = 32 * 1024 * 1024
EXPECTED_BUNDLE_SHA = '46a43dd35318eaaf59ff89fe32bac0e2f001a275333228a7fc08c9b593967d00'
EXPECTED_LOCK_SHA = 'ef03a42898f790111417f59fe45dbdfcbc67ba0607e75d0dda6e28c548fd3afe'
PUBLIC_INPUT_COMMIT = '5782a129a4bbd5286958e3ebe3505b0860424898'
BASE_URL = 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/' + PUBLIC_INPUT_COMMIT + '/qualification/decentralized_online_training_20261209/portability_inputs/'
PARTS = [
  {
    "path": "part_00.bin",
    "bytes": 524288,
    "sha256": "2a0d0a1cc7293c10d059ccdd092a8fd91b23756107e53570329a19f49774135f"
  },
  {
    "path": "part_01.bin",
    "bytes": 524288,
    "sha256": "4e6682554cb5954d5ac535dea51368cfdc110e5cbf028dcee1f592bc693a5f24"
  },
  {
    "path": "part_02.bin",
    "bytes": 524288,
    "sha256": "aeb053270f58031134c7e53db5c729e38d3af72d7846a2c7eea0959f28d927d4"
  },
  {
    "path": "part_03.bin",
    "bytes": 524288,
    "sha256": "591e5e67f569f5ead4b5041fc6cc15ac945b8d8700e723b17e64505c20fb8b43"
  },
  {
    "path": "part_04.bin",
    "bytes": 524288,
    "sha256": "f532dcfc91ec4e3494571c88a721ad95f25f0232d1a6b13fc72789b4701b26b0"
  },
  {
    "path": "part_05.bin",
    "bytes": 524288,
    "sha256": "8dd0be9dfcb427c003ac8f8154c79d984b0b4fa5841d0df7d89e6b63bf14b44d"
  },
  {
    "path": "part_06.bin",
    "bytes": 524288,
    "sha256": "341cdf1cbc3a0e22fcabe629e7d1da4015156156fb6042c115ceef063d5c0ad3"
  },
  {
    "path": "part_07.bin",
    "bytes": 524288,
    "sha256": "a306f4e59fc7013bcfe93a07952e3b003c9fac1a70b21a025a567425f2953353"
  },
  {
    "path": "part_08.bin",
    "bytes": 456152,
    "sha256": "4df9da10e26d5fabf965bc125bae6258aa8f7ba22a09abdccc9235f6169d94a3"
  }
]
EXPECTED_MANIFEST_SHA = '761316ebfa0da4c7f8f43f9f9115d8a4961b722c7ac738bed938d2b9910139fe'
EXPECTED_BINDING = {'source_commit': PUBLIC_INPUT_COMMIT, 'transport': 'immutable-public-github-nine-parts-v1'}

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def _require(condition, message):
    if not condition:
        raise ValueError(message)

def _read(path, maximum):
    with Path(path).open('rb') as stream:
        value = stream.read(maximum + 1)
    _require(len(value) <= maximum, 'bounded_file_read')
    return value

def _json(raw):
    return json.loads(raw)

def verify_inputs(manifest_sha, binding):
    _require(manifest_sha == EXPECTED_MANIFEST_SHA and binding == EXPECTED_BINDING, 'transport_identity')
    parts = []
    receipts = []
    for rec in PARTS:
        request = urllib.request.Request(BASE_URL + rec['path'], headers={'User-Agent': 'Hepta-frozen-portability-0910/1'})
        with urllib.request.urlopen(request, timeout=30) as response:
            _require(response.status == 200, 'public_input_http_status')
            value = response.read(rec['bytes'] + 1)
        _require(len(value) == rec['bytes'] and _sha(value) == rec['sha256'], 'public_input_part_identity')
        parts.append(value)
        receipts.append(dict(rec))
    bundle = b''.join(parts)
    _require(len(bundle) == 4650456 and _sha(bundle) == EXPECTED_BUNDLE_SHA, 'public_input_complete_identity')
    destination = Path.cwd() / 'frozen_bundle.zip'
    with destination.open('xb') as stream:
        stream.write(bundle)
    return {'SCIENCE_BUNDLE.zip': destination}, {'source_commit': PUBLIC_INPUT_COMMIT, 'transport': binding['transport'], 'parts': receipts, 'private_data_uploaded': False, 'source_and_candidates_unchanged': True}

"""Appended after the separately reviewed input guard and frozen constants."""
import io
import shutil
import sys
import time
import traceback
import zipfile


def _write_json(path, value):
    p = Path(path)
    q = p.with_name(p.name + '.tmp')
    with q.open('x') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')
    q.replace(p)


def _unpack_bundle(path, target):
    raw = _read(path, MAX_FILE)
    _require(_sha(raw) == EXPECTED_BUNDLE_SHA, 'bundle_recheck_identity')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        _require(len(names) == len(set(names)) and len(names) <= 500, 'bundle_member_count_or_duplicate')
        lock_raw = z.read('EXECUTION_LOCK.json')
        _require(_sha(lock_raw) == EXPECTED_LOCK_SHA, 'bundle_external_lock_identity')
        lock = _json(lock_raw)
        _require(set(names) == set(lock['files']) | {'EXECUTION_LOCK.json'}, 'bundle_exact_inventory')
        _require(sum(i.file_size for i in z.infolist()) <= MAX_FILE, 'bundle_total_input_extent')
        target.mkdir(exist_ok=False)
        for info in z.infolist():
            relative = Path(info.filename)
            _require(not relative.is_absolute() and '..' not in relative.parts and not info.is_dir(), 'bundle_member_path')
            _require(stat.S_ISREG(info.external_attr >> 16), 'bundle_member_not_regular')
            _require(0 <= info.file_size <= MAX_FILE, 'bundle_member_size')
            value = z.read(info)
            if info.filename == 'EXECUTION_LOCK.json':
                _require(value == lock_raw, 'bundle_lock_changed')
                mode = 0o644
            else:
                record = lock['files'][info.filename]
                _require(len(value) == record['bytes'] and _sha(value) == record['sha256'], 'bundle_member_content_identity')
                mode = int(record['mode'], 8)
                _require(mode in (0o644, 0o755), 'bundle_member_mode')
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as f:
                f.write(value)
            destination.chmod(mode)
    return {'files': len(names), 'input_lock_sha256': EXPECTED_LOCK_SHA,
            'bundle_sha256': EXPECTED_BUNDLE_SHA, 'extraction_create_only': True}


def _archive_science(science, base):
    """Six declared, bounded ZIP files, including valid empty trailing files."""
    per_zip_raw = 12 * 1024 * 1024
    groups = [[]]
    size = 0
    entries = []
    if science.exists():
        for path in sorted(science.rglob('*')):
            _require(not path.is_symlink(), 'evidence_symlink')
            if not path.is_file():
                continue
            amount = path.stat().st_size
            _require(amount <= per_zip_raw, 'evidence_individual_file_budget')
            if size + amount > per_zip_raw and groups[-1]:
                groups.append([]); size = 0
            _require(len(groups) <= 6, 'evidence_total_chunk_budget')
            value = _read(path, per_zip_raw)
            item = {'path': str(path.relative_to(science)), 'bytes': len(value), 'sha256': _sha(value),
                    'mode': oct(stat.S_IMODE(path.stat().st_mode)), 'chunk': len(groups)-1}
            entries.append(item); groups[-1].append((path, item)); size += amount
    while len(groups) < 6:
        groups.append([])
    archives = []
    for i, members in enumerate(groups):
        path = base / ('PORTABILITY_EVIDENCE_%02d.zip' % i)
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            for source, item in members:
                value = _read(source, per_zip_raw)
                _require(len(value) == item['bytes'] and _sha(value) == item['sha256'], 'evidence_changed_during_archive')
                info = zipfile.ZipInfo(item['path'])
                info.external_attr = (stat.S_IFREG | int(item['mode'], 8)) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=3)
        value = _read(path, MAX_FILE)
        archives.append({'name': path.name, 'bytes': len(value), 'sha256': _sha(value), 'files': len(members)})
    result = {'schema': 'colab-portability-complete-bounded-evidence-v1', 'complete_inventory': True,
              'files': entries, 'archives': archives, 'per_archive_raw_file_bytes_at_most': per_zip_raw,
              'runtime_maximum_artifact_bytes_unchanged': MAX_FILE,
              'large_checkpoint_written_or_archived': False}
    _write_json(base / 'PORTABILITY_EVIDENCE_MANIFEST.json', result)
    return result


def _bootstrap_main():
    base = Path.cwd()
    science = base / 'science'
    package = base / 'science_inputs'
    started = time.monotonic()
    record = {'schema': 'colab-old-training-portability-bootstrap-v1', 'entrypoint_argv_count': len(sys.argv),
              'execution_complete': False, 'source_guard_before_import': False, 'failure': None,
              'all_four_candidates_retained': True, 'fresh_model_output_calls': 0,
              'runtime_caps_modified': False, 'model_file_written': False}
    exit_code = 2
    try:
        inputs, receipt = verify_inputs(EXPECTED_MANIFEST_SHA, EXPECTED_BINDING)
        _require(set(inputs) == {'SCIENCE_BUNDLE.zip'}, 'exact_portability_input_set')
        record['input_verification'] = receipt
        record['source_guard_before_import'] = True
        record['package_extraction'] = _unpack_bundle(inputs['SCIENCE_BUNDLE.zip'], package)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(package / 'source'))
        import portability_runner
        _require(Path(portability_runner.__file__).resolve() == package / 'source/portability_runner.py', 'runner_module_origin')
        exit_code = portability_runner.main(package, science, EXPECTED_LOCK_SHA)
        record['science_exit_code'] = exit_code
        record['execution_complete'] = exit_code == 0
    except Exception as exc:
        record['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        exit_code = 2
    finally:
        result = science / 'PORTABILITY_RESULT.json'
        if result.is_file():
            shutil.copyfile(result, base / 'PORTABILITY_RESULT.json')
        else:
            _write_json(base / 'PORTABILITY_RESULT.json', {'execution_complete': False, 'integrity_passed': False,
                'runner_started': science.exists(), 'failure': record['failure'], 'fresh_model_output_calls': 0})
        try:
            manifest = _archive_science(science, base)
            record['evidence_files'] = len(manifest['files'])
            record['evidence_archives'] = manifest['archives']
            record['evidence_manifest_sha256'] = _sha((base / 'PORTABILITY_EVIDENCE_MANIFEST.json').read_bytes())
        except Exception as exc:
            record['evidence_pack_failure'] = {'type': type(exc).__name__, 'message': str(exc)}
            record['execution_complete'] = False
            exit_code = 2
            if not (base / 'PORTABILITY_EVIDENCE_MANIFEST.json').exists():
                _write_json(base / 'PORTABILITY_EVIDENCE_MANIFEST.json', {'complete_inventory': False, 'failure': record['evidence_pack_failure']})
            for i in range(6):
                p = base / ('PORTABILITY_EVIDENCE_%02d.zip' % i)
                if not p.exists():
                    with zipfile.ZipFile(p, 'x'):
                        pass
        record['whole_bootstrap_seconds'] = time.monotonic() - started
        _write_json(base / 'BOOTSTRAP_RESULT.json', record)
        print(json.dumps({'bootstrap_execution_complete': record['execution_complete'], 'science_exit_code': exit_code,
                          'fresh_model_output_calls': 0, 'evidence_files': record.get('evidence_files'),
                          'elapsed_seconds': record['whole_bootstrap_seconds']}, allow_nan=False), flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(_bootstrap_main())

