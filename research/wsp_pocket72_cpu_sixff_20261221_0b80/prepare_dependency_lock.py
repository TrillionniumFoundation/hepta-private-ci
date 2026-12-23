"""Prepare a fixed wheel lock from saved official JSON; no network/target import."""
from pathlib import Path
import email
import hashlib
import json
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

ROOT = Path(__file__).resolve().parent
META = ROOT.parent / 'pocket72_local_fallback_metadata_v1'
ENV = {'implementation_name': 'cpython', 'implementation_version': '3.14.4',
       'os_name': 'posix', 'platform_machine': 'x86_64', 'platform_release': '',
       'platform_system': 'Linux', 'platform_version': '', 'python_full_version': '3.14.4',
       'platform_python_implementation': 'CPython', 'python_version': '3.14',
       'sys_platform': 'linux', 'extra': ''}


def selected(wheel):
    _, _, _, tags = parse_wheel_filename(wheel['filename'])
    for tag in tags:
        if tag.platform == 'any' and tag.interpreter == 'py3' and tag.abi == 'none':
            return True
        if tag.platform.startswith('manylinux') and tag.platform.endswith('_x86_64'):
            if tag.interpreter == 'cp314' and tag.abi == 'cp314':
                return True
            if tag.interpreter.startswith('cp') and tag.interpreter[2:].isdigit():
                if tag.abi == 'abi3' and 38 <= int(tag.interpreter[2:]) <= 314:
                    return True
    return False


def main():
    rows = {}; origins = []
    for name in ('DEPENDENCY_METADATA_RESULT.json', 'TRANSITIVE_METADATA_RESULT.json',
                 'CLOSURE_METADATA_RESULT.json', 'REMAINING_METADATA_RESULT.json'):
        raw = (META / name).read_bytes(); value = json.loads(raw)
        origins.append({'name': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                        'event': value['event']})
        for row in value['queries']:
            if row.get('complete'):
                key = canonicalize_name(row['name']); assert key not in rows
                rows[key] = {**row, 'metadata_event': value['event']}
    versions = {key: row['version'] for key, row in rows.items()}
    versions.update(torch='2.15.0+cpu', numpy='2.3.5')
    checks = []; wheels = []
    def check(name, text):
        req = Requirement(text)
        if req.marker is None or req.marker.evaluate(ENV):
            key = canonicalize_name(req.name)
            assert not req.extras and not req.url and key in versions
            assert Version(versions[key]) in req.specifier, (name, text)
            checks.append({'from': name, 'requirement': text, 'resolved': key,
                           'version': versions[key], 'satisfied': True})
    for name, row in rows.items():
        assert Version('3.14.4') in SpecifierSet(row['requires_python'] or '')
        chosen = [wheel for wheel in row['wheels'] if selected(wheel)]
        assert len(chosen) == 1, (name, [x['filename'] for x in chosen])
        wheel = chosen[0]; wn, wv, _, tags = parse_wheel_filename(wheel['filename'])
        assert wn == name and str(wv) == row['version'] and not wheel['yanked']
        assert wheel['url'].startswith('https://files.pythonhosted.org/')
        wheels.append({'name': name, 'version': row['version'], 'filename': wheel['filename'],
                       'url': wheel['url'], 'bytes': wheel['size'], 'sha256': wheel['digests']['sha256'],
                       'requires_python': row['requires_python'], 'requires_dist': row['requires_dist'] or [],
                       'metadata_event': row['metadata_event'], 'metadata_raw': row['raw'],
                       'tags': sorted(map(str, tags))})
        for text in row['requires_dist'] or []: check(name, text)
    message = email.message_from_bytes((META / 'torch-2.15.0-cpu.METADATA').read_bytes())
    for text in message.get_all('Requires-Dist', []): check('torch', text)
    reused = {
        'torch': {'version': '2.15.0+cpu',
                  'root': '/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/wheel_cp314_v2/pkg',
                  'metadata_sha256': '8bbf94c86c3be6cf586385861d476b78cb66d19b67fef49ece4f7d68ca428cc3',
                  'metadata_bytes': 35446},
        'numpy': {'version': '2.3.5', 'root': '/usr/lib/python3/dist-packages',
                  'metadata_sha256': '416e2240648c8132dd718a415fd97c0964038b85deec8f618a58ad13ebcce615',
                  'metadata_bytes': 7423}}
    lock = {'schema': 'hepta-pocket72-cpu-dependency-lock-v1', 'status': 'SOURCE_PREPARATION_NOT_INSTALLED',
            'target_environment': ENV, 'wheel_count': len(wheels),
            'wheel_bytes': sum(wheel['bytes'] for wheel in wheels),
            'wheels': sorted(wheels, key=lambda row: row['name']), 'reused': reused,
            'closure_checks': checks,
            'closure_scope': 'All non-extra Requires-Dist from official saved PyPI JSON plus observed Torch METADATA, evaluated for CPython3.14.4/Linux/x86_64/no extras. Actual wheel METADATA must match; native ABI and imports are later gates.',
            'official_metadata_results': origins, 'prior_partial_transport_event_preserved': True,
            'package_modules_imported_during_lock_generation': 0,
            'preparation_utility': 'Local packaging requirement/marker/version/wheel-name parser only; no downloaded target module.'}
    raw = (json.dumps(lock, sort_keys=True, indent=2) + '\n').encode()
    (ROOT / 'DEPENDENCY_LOCK.json').write_bytes(raw)
    print(json.dumps({'wheel_count': len(wheels), 'wheel_bytes': lock['wheel_bytes'],
                      'active_dependency_checks': len(checks), 'lock_bytes': len(raw),
                      'lock_sha256': hashlib.sha256(raw).hexdigest()}))


if __name__ == '__main__': main()
