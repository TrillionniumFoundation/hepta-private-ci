#!/usr/bin/env python3
"""Formal HIA compile admission and separate, explicit existing owner intent.

This does not translate an App operation into a HIA opcode, execute the emitted
object, choose a model/backend, or grant a phone/display/input authority.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

COMMIT = 'd5d9b688768c22c5e19cb7756da96386085afb51'
REQUEST_SCHEMA = 'hepta.android.hia-bound-owner-request.v1'
CONSUMER = 'hepta.general-app-intent.v2'
TARGET = 'aarch64-linux-android'
BUDGETS = {'standard_5m_20r': (300000, 20), 'extended_10m_40r': (600000, 40)}

class Rejected(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise Rejected(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pairs(rows):
    out = {}
    for key, value in rows:
        require(key not in out, 'duplicate JSON member: ' + key)
        out[key] = value
    return out

def json_document(raw):
    require(type(raw) is bytes and len(raw) <= 32768, 'bounded request bytes required')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                          parse_constant=lambda x: (_ for _ in ()).throw(Rejected('nonfinite JSON')))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise Rejected('invalid UTF-8 request JSON') from error

def checked_request(raw):
    data = json_document(raw)
    keys = {'schema', 'consumer', 'owner', 'selected_target_sha256', 'budget_id'}
    require(type(data) is dict and set(data) == keys, 'exact request fields required')
    require(data['schema'] == REQUEST_SCHEMA, 'request schema differs')
    require(data['consumer'] == CONSUMER, 'only existing General App intent v2 is mapped; HTP316 TaskIR is not this consumer')
    require(type(data['owner']) is str, 'original owner text required')
    try:
        owner_bytes = data['owner'].encode('utf-8', errors='strict')
    except UnicodeError as error:
        raise Rejected('owner has invalid Unicode') from error
    # This framing bound is not a replacement for GeneralAppTaskIntent or TaskAuthorization.
    require(0 < len(owner_bytes) <= 4096, 'owner UTF-8 bound')
    require(type(data['selected_target_sha256']) is str and
            re.fullmatch('[0-9a-f]{64}', data['selected_target_sha256']) is not None,
            'explicit selected installation SHA required')
    require(data['budget_id'] in BUDGETS, 'existing budget ID required')
    return data, owner_bytes

def verify_source_closure(root):
    root = Path(root).resolve(strict=True)
    manifest = json.loads((root / 'SOURCE-MANIFEST.json').read_text('utf-8'))
    require(manifest['repository'] == 'TrillionniumFoundation/Hepta' and
            manifest['commit'] == COMMIT and
            manifest['scope'] == 'unchanged_required_hosted_module_closure_not_complete_repository',
            'pinned formal compiler closure required')
    listed = set()
    for row in manifest['files']:
        rel = Path(row['path'])
        require(not rel.is_absolute() and '..' not in rel.parts and row['path'] not in listed,
                'source manifest path')
        listed.add(row['path'])
        path = root / rel
        require(not path.is_symlink() and path.is_file(), 'ordinary source file required')
        raw = path.read_bytes()
        require(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'source bytes changed: ' + row['path'])
        require(hashlib.sha1(('blob ' + str(len(raw)) + '\0').encode() + raw).hexdigest() == row['git_blob'],
                'pinned Git blob differs: ' + row['path'])
    actual = {p.relative_to(root).as_posix() for p in (root / 'hepta').rglob('*.py')}
    require(actual == {p for p in listed if p.startswith('hepta/') and p.endswith('.py')},
            'formal module closure differs')
    return root, manifest

def verified_parts(source, request_raw, formal_root):
    require(type(source) is bytes and 0 < len(source) <= 1048576, 'bounded formal assembly required')
    request, owner_bytes = checked_request(request_raw)
    root, manifest = verify_source_closure(formal_root)
    # Never replace or mock the public parser, the complete Core verifier, or Android admission.
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program
    from hepta.hia_android_arm64_scalar import emit_android_arm64_scalar_object, android_arm64_scalar_object_profile
    for name in ('hepta.hia_agent_assembly', 'hepta.hia_program', 'hepta.hia_android_arm64_scalar'):
        require(Path(sys.modules[name].__file__).resolve().is_relative_to(root), 'loaded formal module origin differs')
    assembled = assemble_program(source, source_name='program.hia')
    checked = verify_program(assembled.canonical_bytes)
    require(checked.canonical_bytes == assembled.canonical_bytes, 'formal canonical Core changed')
    image = emit_android_arm64_scalar_object(checked, target=TARGET)
    verify_source_closure(root)
    data = json.loads(checked.canonical_bytes)
    fn = data['functions'][0]
    # All semantic/profile checks above are the original upstream implementation.
    refs = {
        'source': {'bytes': len(source), 'sha256': sha(source)},
        'core': {'bytes': len(checked.canonical_bytes), 'sha256': checked.sha256},
        'object': {'bytes': len(image.object_bytes), 'sha256': image.sha256},
        'request': {'bytes': len(request_raw), 'sha256': sha(request_raw)},
        'owner': {'bytes': len(owner_bytes), 'sha256': sha(owner_bytes)},
    }
    binding = {
        'schema': 'hepta.android.hia-bound-owner-build.v1',
        'formal_repository': manifest['repository'], 'formal_commit': COMMIT,
        'formal_closure_sha256': sha((root / 'SOURCE-MANIFEST.json').read_bytes()),
        'formal_checked': True, 'formal_verifier': 'hepta.hia_program.verify_program',
        'core_schema': data['schema'], 'target': TARGET,
        'entry': fn['name'], 'parameter_types': [p['type'] for p in fn['params']],
        'result_types': fn['returns'], 'effects': fn['effects'],
        'source_snapshot_sha256': image.source_snapshot_sha256,
        'android_profile': android_arm64_scalar_object_profile(),
        'references': refs, 'intent': request,
        'mapping': 'separate_explicit_original_owner_sidecar_to_existing_typed_admission',
        'owner_derived_from_hia_program': False,
        'hia_program_executed': False, 'phone_typed_admission_executed': False,
        'task_started': False, 'model_or_tool_authority_granted': False,
        'native_hia_loader_available': False,
    }
    return binding, checked.canonical_bytes, image.object_bytes

def java_binding(binding):
    r = binding['references']; request = binding['intent']
    # Fixed build-time linkage to one actually admitted formal artifact and owner.
    # This is NOT a runtime formal parser/verifier and cannot admit another HIA source.
    values = {'SOURCE_SHA256': r['source']['sha256'], 'CORE_SHA256': r['core']['sha256'],
              'OBJECT_SHA256': r['object']['sha256'], 'OWNER_SHA256': r['owner']['sha256'],
              'TARGET_SHA256': request['selected_target_sha256'], 'BUDGET_ID': request['budget_id'],
              'CONSUMER': CONSUMER, 'FORMAL_COMMIT': COMMIT}
    lines = ['package org.trillionnium.hepta.local;',
             '/** Generated only after original formal Core and Android profile admission. */',
             'final class HiaCompiledOwnerBinding {', '    private HiaCompiledOwnerBinding() { }']
    for k, v in values.items():
        lines.append('    static final String ' + k + ' = ' + json.dumps(v) + ';')
    for key, ref in [('SOURCE_BYTES', 'source'), ('CORE_BYTES', 'core'), ('OBJECT_BYTES', 'object')]:
        lines.append('    static final int ' + key + ' = ' + str(r[ref]['bytes']) + ';')
    lines.extend(['}', ''])
    return '\n'.join(lines)

def build(source, request_raw, formal_root, destination):
    binding, core, obj = verified_parts(source, request_raw, formal_root)
    out = Path(destination).absolute()
    require(not out.exists() and not out.is_symlink(), 'new output directory required')
    out.mkdir(parents=True, exist_ok=False)
    for name, raw in [('program.hia', source), ('core.json', core), ('program.o', obj), ('OWNER-REQUEST.json', request_raw)]:
        (out / name).write_bytes(raw)
    (out / 'HiaCompiledOwnerBinding.java').write_text(java_binding(binding), encoding='utf-8')
    (out / 'BINDING.json').write_text(json.dumps(binding, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return binding

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--formal-root', required=True, type=Path)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--request', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    a = parser.parse_args()
    binding = build(a.source.read_bytes(), a.request.read_bytes(), a.formal_root, a.output)
    print(json.dumps({'passed': True, 'binding': str(a.output / 'BINDING.json'),
                      'core_sha256': binding['references']['core']['sha256'],
                      'object_sha256': binding['references']['object']['sha256'],
                      'hia_program_executed': False, 'task_started': False}))

if __name__ == '__main__':
    main()
