"""Independent metadata/AST-only delta checks; never imports candidate code."""
import ast
import base64
import copy
import gzip
import hashlib
import json
from pathlib import Path
import resource
import time
import zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1')
OLD = ROOT / 'runtime_hia_direct_text_pipeline_v1'
NEW = ROOT / 'runtime_hia_direct_text_pipeline_v2'
OUT = ROOT / 'repo_audit_direct_text_pipeline_v2_delta_peer_v1/metadata_attempt2'
checks = []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def ck(name, value, details=None):
    checks.append({'name': name, 'passed': bool(value), 'details': details})
    if not value:
        raise AssertionError(name)


def load(path):
    return json.loads(path.read_bytes())


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (50, 55))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    started = time.monotonic()
    oldraw = (OLD / 'source/SOURCE_MANIFEST.json').read_bytes()
    newraw = (NEW / 'source/SOURCE_MANIFEST.json').read_bytes()
    ck('old_manifest', pin(oldraw)['sha256'] == '9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc')
    ck('new_manifest', pin(newraw)['sha256'] == '833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c')
    old, new = json.loads(oldraw)['files'], json.loads(newraw)['files']
    ck('same148_names', len(new) == 148 and set(old) == set(new))
    bodies = {}
    changes = []
    ast_files = []
    for name in sorted(new):
        a, b = (OLD / 'source' / name).read_bytes(), (NEW / 'source' / name).read_bytes()
        ck('old_identity:' + name, pin(a) == old[name])
        ck('new_identity:' + name, pin(b) == new[name])
        bodies[name] = b
        if a != b:
            changes.append(name)
        if name.endswith('.py'):
            ast.parse(b, filename=name)
            ast_files.append(name)
    ck('exactly_three_changed', changes == ['execute_once.py', 'run_fixed.py', 'runtime_contract.py'], changes)
    ck('145_payloads_identical', len(new) - len(changes) == 145)
    ck('83_python_AST', len(ast_files) == 83)
    transformations = {}
    for name in ['execute_once.py', 'run_fixed.py']:
        a = ast.parse((OLD / 'source' / name).read_bytes())
        b = ast.parse(bodies[name])
        f = next(n for n in a.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        tries = [(i, n) for i, n in enumerate(f.body) if isinstance(n, ast.Try) and n.finalbody]
        ck(name + ':one_main_finally', len(tries) == 1)
        i, node = tries[0]
        ck(name + ':old_final_statement_return', isinstance(node.finalbody[-1], ast.Return))
        ret = node.finalbody.pop()
        f.body.insert(i + 1, ret)
        ck(name + ':exact_AST_transposition', ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False))
        bad = []
        for n in ast.walk(b):
            if isinstance(n, ast.Try):
                for statement in n.finalbody:
                    bad.extend(x.lineno for x in ast.walk(statement) if isinstance(x, (ast.Return, ast.Break, ast.Continue)))
        ck(name + ':no_finally_escape', not bad, bad)
        transformations[name] = {'old': old[name], 'new': new[name], 'change': 'last finally return moved immediately after same try'}
    a = ast.parse((OLD / 'source/runtime_contract.py').read_bytes())
    b = ast.parse(bodies['runtime_contract.py'])
    identity_names = {'PROFILE', 'OPERATION_KEY', 'SOURCE_ROOT', 'OUTPUT_ROOT'}
    old_ids, new_ids = {}, {}
    for tree, ids in [(a, old_ids), (b, new_ids)]:
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in identity_names:
                ids[n.targets[0].id] = ast.literal_eval(n.value)
                n.value = ast.Constant(value='IDENTITY_ONLY')
    ck('only_four_runtime_identity_literals', set(old_ids) == identity_names and set(new_ids) == identity_names and ast.dump(a) == ast.dump(b))
    ck('all_four_runtime_identities_differ', all(old_ids[k] != new_ids[k] for k in identity_names))
    report = load(NEW / 'metadata/FINAL_STATIC_REPORT.json')
    for key, count in [('unchanged_inherited_files', 94), ('same_saved_input_payloads', 37)]:
        rows = report[key]
        ck(key + ':count', len(rows) == count)
        for row in rows:
            name = row['name']
            ck(key + ':' + name, name not in changes and pin(bodies[name]) == {k: row[k] for k in ['bytes', 'sha256']})
    bodies['SOURCE_MANIFEST.json'] = newraw
    packet_raw = (NEW / 'SOURCE_PACKET.json').read_bytes()
    packet = json.loads(packet_raw)
    ck('packet_namespace149', set(packet['files']) == set(bodies))
    for name, desc in packet['files'].items():
        raw = base64.b64decode(desc['base64'], validate=True)
        ck('packet:' + name, raw == bodies[name] and pin(raw) == {k: desc[k] for k in ['bytes', 'sha256']})
    zipraw = (NEW / 'SOURCE.original.zip').read_bytes()
    ck('zip_whole_pin', pin(zipraw) == {'bytes': 530268, 'sha256': 'eb6f8ad47ff0e37ef9043471ad4307c267fbf0ccba801a4c1a2c99ad79f99b0a'})
    with zipfile.ZipFile(NEW / 'SOURCE.original.zip') as z:
        ck('ZIP149_unique_exact_namespace', len(z.namelist()) == 149 and len(set(z.namelist())) == 149 and set(z.namelist()) == {'source/' + name for name in bodies})
        for info in z.infolist():
            ck('zip_plain:' + info.filename, not info.is_dir() and not info.flag_bits & 1)
            with z.open(info) as f:
                raw = f.read(info.file_size + 1)
                ck('zip_SHA_CRC_EOF:' + info.filename, raw == bodies[info.filename.removeprefix('source/')] and not f.read(1))
    preparer = (NEW / 'metadata/PREPARE_SOURCE.py').read_bytes()
    ast.parse(preparer)
    wire_raw = (NEW / 'metadata/SOURCE_INSTALL_WIRE.json').read_bytes()
    wire = json.loads(wire_raw)
    ck('wire_preparer_exact', wire['preparer_utf8'].encode() == preparer)
    packed = base64.b64decode(wire['packet_gzip_base64'], validate=True)
    ck('gzip_exact_packet', gzip.decompress(packed) == packet_raw)
    req = load(NEW / 'metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json')
    ck('normal_exact_wire', req['stdin'].encode() == wire_raw)
    ck('normal_exact_installer', req['args'] == ['-I', '-B', '-u', '-c', preparer.decode()])
    plan = load(NEW / 'metadata/PREPARATION_PLAN.json')
    ck('normal_install_key', req['idempotency_key'] == plan['request_key'] == 'ndu-direct-text-static15-source-29c21622-20261227-v2')
    ck('normal_install_resources', req['timeout_seconds'] == 120 and req['memory_max_bytes'] == 512 << 20 and req['cpu_quota_percent'] == 100 and req['nice'] == 15)
    for key, raw in [('preparer', preparer), ('wire', wire_raw), ('source_packet', packet_raw), ('gzip', packed), ('source_manifest', newraw)]:
        ck('plan:' + key, pin(raw) == plan[key])
    ck('packet_and_plan_root', packet['runtime_root'] == plan['runtime_root'] == new_ids['SOURCE_ROOT'].removesuffix('/source'))
    # The installer AST differs only in frozen identities and the new output basename.
    oa = ast.parse((OLD / 'metadata/PREPARE_SOURCE.py').read_bytes())
    nb = ast.parse(preparer)
    allowed_assigns = {'ROOT', 'SOURCE_SHA', 'PACKET_SHA', 'PACKET_BYTES', 'GZIP_SHA', 'GZIP_BYTES'}
    for tree in [oa, nb]:
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in allowed_assigns:
                n.value = ast.Constant(value='FROZEN_IDENTITY')
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                n.value = n.value.replace('source_preparation_v1', 'source_preparation_VERSION').replace('source_preparation_v2', 'source_preparation_VERSION')
    ck('installer_only_identity_delta', ast.dump(oa) == ast.dump(nb))
    normal = load(NEW / 'metadata/NORMAL_START.template.json')
    ck('science_normal_root_key', normal['cwd'] == plan['runtime_root'] and normal['idempotency_key'] == new_ids['OPERATION_KEY'])
    ck('science_normal_unchanged_caps', normal['timeout_seconds'] == 360 and normal['memory_max_bytes'] == 2 << 30 and normal['cpu_quota_percent'] == 100 and normal['nice'] == 15)
    ck('science_entry_manifest', normal['args'][3] == new_ids['SOURCE_ROOT'] + '/execute_once.py' and normal['args'][5] == pin(newraw)['sha256'])
    oldpeer = ROOT / 'repo_audit_direct_text_pipeline_source_peer_v1'
    for name, expected in [('HANDOFF.json','ca552f717d7d9b587fe269f4be304142c622108fa3e159041e5523b8c2dc7ed1'),('REVIEW_ZH.md','4b23210c6b3689d0ce4e578d781661d06ce2c7a9a1a3c525fe45bc933200d392')]:
        ck('old_peer_unchanged:' + name, pin((oldpeer/name).read_bytes())['sha256'] == expected)
    result = {'schema': 'repo-audit.static15.v2-delta.metadata.v1', 'passed': True,
              'checks': checks, 'check_count': len(checks), 'changed': transformations,
              'old_manifest': pin(oldraw), 'new_manifest': pin(newraw), 'old_identities': old_ids,
              'new_identities': new_ids, 'AST_source_files': ast_files, 'installer_AST': True,
              'archive': pin(zipraw), 'packet': pin(packet_raw), 'elapsed_seconds': time.monotonic() - started,
              'candidate_imports': 0, 'candidate_functions_or_fixtures': 0, 'scientific_calls': 0,
              'actual_Python314_compile_or_runtime_verified': False}
    (OUT/'METADATA_AND_AST_REVIEW.json').write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ['passed','check_count','elapsed_seconds','candidate_imports','scientific_calls','actual_Python314_compile_or_runtime_verified']}, sort_keys=True))


if __name__ == '__main__':
    main()
