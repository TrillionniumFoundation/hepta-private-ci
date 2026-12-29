"""Independent source/ZIP/AST identity inspection; never imports candidate code."""
from pathlib import Path, PurePosixPath
import ast
import base64
import difflib
import hashlib
import json
import stat
import sys
import zipfile

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = Path(__file__).resolve().parent
ROOTS = {
    'v1': BASE / 'ndu_portable_strict_values_v1',
    'v1r1': BASE / 'ndu_portable_strict_values_v1r1',
}
EXPECTED = {
    'v1': {
        'manifest': (4215, '45305736dcf10baedb70b63cf527d4c3240f5bf95c1347cb6cf4edf97cb40996'),
        'archive': (71097, '2942a5151be4ee9d55b8863452a1139da400f73a2180595e7796f87678b88a87'),
        'handoff': (1434, '9689fbf12c5d17e1c2671296569595fef89cf60cb801ec244d28ceeeace7d0e2'),
        'payloads': 26,
    },
    'v1r1': {
        'manifest': (5285, 'ddd9f6a2c5014f9c4c8de708ad7a85e64fa4042093d4f0416254fb27c9b12f4b'),
        'archive': (150881, '283eef8d57ac9eaf2694b1d8af36554c74553670a22e5091e070b0fb26010657'),
        'handoff': (1892, 'd1a8f853e5a798d508dec3d3e7aa9514955c4a21996c8b424a1b2cc6d0116e77'),
        'payloads': 32,
    },
}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def need(ok, text):
    if not ok:
        raise AssertionError(text)

def unique(pairs):
    d = {}
    for k, v in pairs:
        need(k not in d, 'Duplicate metadata key')
        d[k] = v
    return d

def load(b):
    return json.loads(b, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def pin(b, name):
    return {'name': name, 'bytes': len(b), 'sha256': sha(b)}

def safe_name(n):
    p = PurePosixPath(n)
    need(type(n) is str and n and '\\' not in n and not p.is_absolute()
         and all(x not in ('', '.', '..') for x in n.split('/')), 'Unsafe source member')

def finally_returns(tree):
    lines = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Try, ast.TryStar)):
            for item in n.finalbody:
                lines += [x.lineno for x in ast.walk(item) if isinstance(x, ast.Return)]
    return sorted(set(lines))

def inspect_package(label, root):
    ex = EXPECTED[label]
    mfraw = (root / 'SOURCE_MANIFEST.json').read_bytes()
    handraw = (root / 'HANDOFF.json').read_bytes()
    zraw = (root / 'SOURCE_ORIGINALS.zip').read_bytes()
    for what, data in [('manifest', mfraw), ('handoff', handraw), ('archive', zraw)]:
        need((len(data), sha(data)) == ex[what], label + ' ' + what + ' exact fixed identity')
    mf = load(mfraw)
    files = mf['files']
    need(len(files) == ex['payloads'], label + ' payload count')
    names = [x['name'] for x in files]
    need(len(set(names)) == len(names), label + ' unique payloads')
    expected = {x['name']: x for x in files}
    expected['SOURCE_MANIFEST.json'] = pin(mfraw, 'SOURCE_MANIFEST.json')
    bodies = {}
    parsed = []
    for name, item in expected.items():
        safe_name(name)
        b = (root / name).read_bytes()
        need(pin(b, name) == item, label + ' full source identity ' + name)
        bodies[name] = b
        if name.endswith('.py'):
            tree = ast.parse(b, filename=str(root / name))
            compile(tree, str(root / name), 'exec')
            parsed.append(dict(item, ast_compile_only=True,
                               return_inside_finally_lines=finally_returns(tree)))
    zip_rows = []
    with zipfile.ZipFile(root / 'SOURCE_ORIGINALS.zip') as z:
        need(z.namelist() == names + ['SOURCE_MANIFEST.json'], label + ' exact ordered ZIP namespace')
        need(len(z.infolist()) == len(expected), label + ' ZIP unique membership')
        for info in z.infolist():
            name = info.filename
            safe_name(name)
            need(not info.is_dir() and not (info.flag_bits & 1), 'Regular unencrypted ZIP member')
            mode = (info.external_attr >> 16) & 0o170000
            need(mode in (0, stat.S_IFREG), 'Regular ZIP mode')
            with z.open(info) as f:
                b = f.read()
                need(f.read(1) == b'', 'Source ZIP member EOF')
            need(b == bodies[name] and pin(b, name) == expected[name], 'ZIP complete byte/SHA/CRC equality')
            zip_rows.append(dict(expected[name], crc32=info.CRC, eof=True))
    packet_raw = (root / 'SOURCE_PACKET.json').read_bytes()
    packet = load(packet_raw)
    packet_members = packet['members']
    need([x['name'] for x in packet_members] == names + ['SOURCE_MANIFEST.json'], 'Exact packet order')
    for item in packet_members:
        b = base64.b64decode(item['base64'], validate=True)
        need(b == bodies[item['name']], 'Exact packet source bytes')
        need(all(item[k] == expected[item['name']][k] for k in ('bytes', 'sha256')), 'Exact packet pin')
    sourcepins = load(bodies['metadata/INPUT_PINS.json'])
    for name, item in sourcepins['sources'].items():
        b = bodies['origins/' + name]
        need(len(b) == item['bytes'] and sha(b) == item['sha256'], 'Original source/proof pin')
    p = sourcepins['portable_source_manifest']
    b = bodies['origins/PORTABLE_SOURCE_MANIFEST.original.json']
    need((len(b), sha(b)) == (p['bytes'], p['sha256']), 'Original portable source MF pin')
    return {'fixed_identities': {k: {'bytes': ex[k][0], 'sha256': ex[k][1]}
                                for k in ('manifest', 'handoff', 'archive')},
            'packet': pin(packet_raw, 'SOURCE_PACKET.json'),
            'payload_count': len(files), 'ZIP_members': zip_rows,
            'AST_compile_only': parsed,
            'input_pin_metadata': sourcepins,
            'actual_input_stream_read': False}, bodies

def main():
    results = {}
    bodies = {}
    for label, root in ROOTS.items():
        results[label], bodies[label] = inspect_package(label, root)
    old = bodies['v1']; new = bodies['v1r1']
    old_names = set(old) - {'SOURCE_MANIFEST.json'}
    new_names = set(new) - {'SOURCE_MANIFEST.json'}
    changed = sorted(n for n in old_names & new_names if old[n] != new[n])
    unchanged = sorted(n for n in old_names & new_names if old[n] == new[n])
    added = sorted(new_names - old_names)
    removed = sorted(old_names - new_names)
    need(changed == ['README_ZH.md', 'source/profile.py', 'source/run_once.py',
                     'templates/RUN_BINDING.template.json'], 'Exact minimal R1 change set')
    need(not removed and len(unchanged) == 22 and len(added) == 6, 'R1 complete inheritance')
    patch = ''.join(''.join(difflib.unified_diff(old[n].decode().splitlines(True),
                                              new[n].decode().splitlines(True),
                                              fromfile='V1/' + n, tofile='V1R1/' + n))
                    for n in changed).encode()
    need(patch == new['revision/MINIMAL_DIFF.patch'], 'Complete exact minimal diff')
    need(new['revision/V1_HANDOFF.original.json'] == (ROOTS['v1'] / 'HANDOFF.json').read_bytes(), 'Historical V1 handoff preserved')
    need(new['revision/V1_SOURCE_MANIFEST.original.json'] == old['SOURCE_MANIFEST.json'], 'Historical V1 MF preserved')
    need(new['revision/V1_SOURCE_ORIGINALS.original.zip'] == (ROOTS['v1'] / 'SOURCE_ORIGINALS.zip').read_bytes(), 'Historical V1 ZIP preserved')
    old_tree = ast.parse(old['source/run_once.py'])
    new_tree = ast.parse(new['source/run_once.py'])
    def functions(t):
        return {n.name: ast.dump(n, include_attributes=False) for n in t.body
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    of, nf = functions(old_tree), functions(new_tree)
    stable = sorted(k for k in of if of[k] == nf.get(k))
    need(stable == ['MathematicalDeadline', 'failure', 'source_state'], 'R1 untouched outer utility definitions')
    need(sorted(set(nf) - set(of)) == ['measurement_word'], 'R1 exactly one new metadata adapter')
    calls = [n for n in ast.walk(new_tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == 'measurement_word']
    need(len(calls) == 5, 'Exactly five measurement projections')
    result = {'schema': 'repo-audit.portable-strict-values.source-review.v1',
              'passed_metadata_and_AST': True, 'packages': results,
              'delta': {'changed': changed, 'unchanged': unchanged, 'added': added,
                        'removed': removed, 'measurement_adapter_call_sites': [x.lineno for x in calls],
                        'unchanged_top_level_outer_definitions': stable,
                        'exact_patch': pin(patch, 'revision/MINIMAL_DIFF.patch')},
              'scope': 'Only source/metadata/AST/complete source ZIP/packet bytes; no mathematical function, measurement adapter or candidate import/call.',
              'runtime': {'python': sys.version, 'candidate_imports': 0,
                          'candidate_or_interval_function_calls': 0,
                          'old_scientific_stream_body_reads': 0,
                          'H_or_model_or_native_or_remote_calls': 0},
              'warning_scope': 'Finally-return locations are recorded as a conditional Python3.14/zero-stderr compatibility issue, not an executed science failure.'}
    out = OUT / 'STATIC_REVIEW.json'
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with out.open('xb') as f:
        f.write(data)
    print(json.dumps({'passed': True, 'result': pin(data, str(out)),
                      'V1': {'payloads': results['v1']['payload_count'], 'zip_members': len(results['v1']['ZIP_members']),
                             'AST': len(results['v1']['AST_compile_only'])},
                      'V1R1': {'payloads': results['v1r1']['payload_count'], 'zip_members': len(results['v1r1']['ZIP_members']),
                               'AST': len(results['v1r1']['AST_compile_only'])},
                      'changed': changed, 'new_interval_calls': 0}))

if __name__ == '__main__':
    main()
