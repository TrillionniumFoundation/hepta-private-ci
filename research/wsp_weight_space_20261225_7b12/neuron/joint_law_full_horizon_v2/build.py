"""Package exact already-exposed inputs and source; never import scientific code."""
import ast
import hashlib
import io
import json
import sys
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def main():
    for name in ('SOURCE.py', 'SOURCE_BINDINGS.json', 'JOINT_LAW_INPUTS.private.zip', 'BUILD_RECEIPT.json', 'SOURCE_FREEZE.json'):
        assert not (ROOT / name).exists(), 'build is single-use'
    closure = json.loads((ROOT / 'DEPENDENCY_CLOSURE.json').read_bytes())
    local = {path.stem: path for path in (ROOT / 'code').glob('*.py')}
    assert set(local) == set(closure['modules'])
    for name, path in sorted(local.items()):
        raw = path.read_bytes()
        assert pin(raw) == closure['modules'][name]['pin']
        dependencies = set()
        for node in ast.walk(ast.parse(raw)):
            if isinstance(node, ast.Import):
                dependencies.update(item.name.split('.')[0] for item in node.names)
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0
                if node.module:
                    dependencies.add(node.module.split('.')[0])
        assert all(name in local or name in sys.stdlib_module_names for name in dependencies)
        assert sorted(name for name in dependencies if name in local) == closure['modules'][name]['local_imports']
    payload = {}
    for path in sorted((ROOT / 'code').glob('*.py')):
        raw = path.read_bytes()
        ast.parse(raw)
        assert b'__future__' not in raw
        payload[path.relative_to(ROOT).as_posix()] = raw
    for name in ('PROTOCOL.json', 'INPUT_PINS.json', 'OLD_INPUT_PROTOCOL.json', 'REUSED_SOURCE_PINS.json', 'REUSE_NODE066_PROVENANCE.json', 'DEPENDENCY_CLOSURE.json'):
        raw = (ROOT / name).read_bytes()
        json.loads(raw)
        payload[name] = raw
    bindings = {'schema': 'joint-law-full-horizon-source-bindings-v1',
        'files': {name: pin(raw) for name, raw in sorted(payload.items())},
        'qualification_and_actual_DP_at_build': 0}
    binding_raw = encoded(bindings)
    (ROOT / 'SOURCE_BINDINGS.json').write_bytes(binding_raw)
    payload['SOURCE_BINDINGS.json'] = binding_raw
    pins = json.loads((ROOT / 'INPUT_PINS.json').read_bytes())['files']
    for name, expected in pins.items():
        raw = (ROOT / 'inputs' / name).read_bytes()
        assert pin(raw) == expected
        payload['inputs/' + name] = raw
    reuse = json.loads((ROOT / 'REUSE_NODE066_PROVENANCE.json').read_bytes())
    for name, expected in reuse['files'].items():
        raw = (ROOT / 'inputs' / 'reuse_node66' / name).read_bytes()
        assert pin(raw) == expected
        payload['inputs/reuse_node66/' + name] = raw
    manifest = {'schema': 'joint-law-full-horizon-private-package-v1',
                'files': {name: pin(raw) for name, raw in sorted(payload.items())}}
    manifest_raw = encoded(manifest)
    assert sum(map(len, payload.values())) <= 8 * 1024**2
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted({**payload, 'MANIFEST.json': manifest_raw}.items()):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100600 << 16
            archive.writestr(item, raw)
    packed = buffer.getvalue()
    assert len(packed) <= 4 * 1024**2
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert set(archive.namelist()) == set(payload) | {'MANIFEST.json'}
        assert archive.read('MANIFEST.json') == manifest_raw
        for name, raw in payload.items():
            assert archive.read(name) == raw
    (ROOT / 'JOINT_LAW_INPUTS.private.zip').write_bytes(packed)
    template = (ROOT / 'launcher.py.in').read_text()
    source = template.replace('__ARCHIVE_PIN__', repr(pin(packed))).replace(
        '__MANIFEST_SHA256__', hashlib.sha256(manifest_raw).hexdigest()).encode()
    ast.parse(source)
    assert len(source) <= 262144
    (ROOT / 'SOURCE.py').write_bytes(source)
    receipt = {'schema': 'joint-law-full-horizon-build-receipt-v1',
        'source': pin(source), 'private_input_archive': pin(packed),
        'private_input_manifest': pin(manifest_raw), 'source_bindings': pin(binding_raw),
        'archive_file_count': len(payload) + 1, 'uncompressed_payload_bytes': sum(map(len, payload.values())),
        'all_archive_members_roundtrip_checked': True,
        'scientific_artifacts': [*('EVIDENCE_' + str(i).zfill(2) + '.zip' for i in range(14)),
            'SUMMARY.json', 'DISPATCH.json', 'child.stdout.txt', 'child.stderr.txt'],
        'artifact_payload_and_two_reserved_attestations_upper_bytes': 59 * 1024**2,
        'existing_actual_total_artifact_limit_bytes': 64 * 1024**2,
        'source_and_input_preparation_is_not_qualification': True,
        'new_Actor': 0, 'new_worlds': 0, 'new_DP': 0, 'gradient_updates': 0,
        'synthetic_qualification_runs': 0}
    (ROOT / 'BUILD_RECEIPT.json').write_bytes(encoded(receipt))
    paths = [*sorted((ROOT / 'code').glob('*.py')),
             *(ROOT / name for name in ('build.py', 'launcher.py.in', 'SOURCE.py', 'MATHEMATICS.zh.md',
               'PROTOCOL.json', 'INPUT_PINS.json', 'OLD_INPUT_PROTOCOL.json', 'REUSED_SOURCE_PINS.json',
               'SOURCE_BINDINGS.json', 'BUILD_RECEIPT.json', 'REUSE_NODE066_PROVENANCE.json',
               'CAPACITY_SOURCE_DIFF_DRAFT.json', 'RUNTIME_DESIGN_READONLY_REVIEW.json',
               'STRUCTURE_SOURCE_FREEZE.json', 'STRUCTURE_RESULT.json', 'inspect_structure.py',
               'DESIGN_DRAFT.json', 'MATHEMATICS_DRAFT.zh.md', 'DEPENDENCY_CLOSURE.json',
               'REVISION.json', 'EXACT_DIFF.txt', 'PREVIOUS_SOURCE_FREEZE.json',
               'PREFLIGHT_DEPENDENCY_BLOCKER.json'))]
    freeze = {'schema': 'joint-law-full-horizon-source-freeze-v1',
        'files': {path.relative_to(ROOT).as_posix(): pin(path.read_bytes()) for path in paths},
        'private_input_archive': pin(packed), 'private_files': pins,
        'source_build_SHA256': pin((ROOT / 'build.py').read_bytes())['sha256'],
        'qualification_runs_before_freeze': 0, 'actual_DP_runs_before_freeze': 0,
        'one_scientific_attempt_only': True}
    (ROOT / 'SOURCE_FREEZE.json').write_bytes(encoded(freeze))
    print(json.dumps({'source': receipt['source'], 'archive': receipt['private_input_archive'],
        'freeze': pin((ROOT / 'SOURCE_FREEZE.json').read_bytes()), 'files': len(freeze['files'])}))


if __name__ == '__main__':
    main()
