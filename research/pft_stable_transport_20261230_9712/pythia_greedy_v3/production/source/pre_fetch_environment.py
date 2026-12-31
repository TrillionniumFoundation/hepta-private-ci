"""Read metadata and three source files before acquisition; no ML module imports."""
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import time


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path, cap):
    with Path(path).open('rb') as stream:
        raw = stream.read(cap + 1)
    require(len(raw) <= cap, 'environment_source_cap')
    return raw


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def verify_environment(source, receipt):
    started = time.monotonic()
    source = Path(source)
    record = {'status': 'checking', 'packages': {}, 'official_source_files': {},
        'scientific_module_imports_by_this_helper': 0, 'tokenizer_or_model_calls': 0,
        'scope': 'Distribution metadata, Python/machine and exact already known Transformers file bytes only; actual resolved classes are checked again inside scientific runner.'}
    receipt['pre_fetch_environment'] = record
    lock = json.loads(read(source / 'prepared/SOFTWARE_LOCK.json', 65536))
    report = json.loads(read(source / 'prepared/PREFLIGHT_REPORT.json', 65536))
    record['python'] = platform.python_version()
    record['machine'] = platform.machine()
    for name in ('numpy', 'torch', 'transformers', 'tokenizers', 'safetensors'):
        record['packages'][name] = importlib.metadata.version(name)
    require(all(record[key] == lock[key] for key in ('python', 'machine', 'packages')),
            'environment_version_lock_changed_before_acquisition')
    # A top-level find_spec locates the package without importing it. No
    # dotted-module lookup or class construction is performed here.
    spec = importlib.util.find_spec('transformers')
    require(spec is not None and spec.origin is not None, 'environment_transformers_spec_missing')
    root = Path(spec.origin).resolve().parent
    for alias, expected in report['official_before'].items():
        relative = Path(expected['source_relative_to_transformers'])
        require(not relative.is_absolute() and '..' not in relative.parts, 'environment_relative_source_path')
        path = root / relative
        require(path.resolve().is_relative_to(root), 'environment_source_escape')
        observed = identity(read(path, 65536))
        record['official_source_files'][alias] = observed
        require(observed == {k: expected[k] for k in ('bytes', 'sha256')},
                'environment_official_source_changed_before_acquisition')
    record['wall_seconds_before_return'] = time.monotonic() - started
    record['status'] = 'matched_readonly_environment_envelope'
    return record
