"""Independent byte/ZIP/AST checks only; imports no reviewed candidate module."""
from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import stat
import warnings
import zipfile

BASE = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
SOURCE = BASE / 'ndu_theory/joint_allocation_exact_v1'
DELIVERY = BASE / 'ndu_theory/joint_allocation_exact_v1_delivery'
OUT = BASE / 'repo_audit/joint_allocation_exact_peer_v1'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-joint-allocation-exact-29c21622-v1'
MF_SHA = 'bb681ca6819e71fb28cc6064ae03a733222fc16c2dd41cd5cc5eaff0c15536a0'
EXPECTED_DELIVERY = {
    'HANDOFF.json': (4174, 'dffe54c9d4ce664b81162e5dab9087a1cb541125601ba2fe113d4fd1a2aec264'),
    'SOURCE_ORIGINALS.zip': (130548, 'db186b152f60001ad44bf0f5b0a8577b10f7f9c3b5eb50d358a3cf52ece294bf'),
    'SOURCE_PACKET.json': (174418, '7beac5e733412430b5c86d713b98f11f28642fee3df983ea3316595e8855e514'),
    'INSTALL_SOURCE.py': (5814, '8593608f3abb4efcb5851b473d60a06694d0f52dfc397048a60e6165015fa805'),
    'INSTALL_NORMAL_REQUEST.json': (180737, '225f347b1218adafe8121e27c04c168a309cb73e980b48f40976aa3f61b7fd32'),
    'NORMAL_REQUEST.json': (772, '44bf697b86d8189336078021ebf42931d3d4a417cecc77820fc230bcfdbbf543'),
    'BUILD_NORMAL_REQUEST.json': (802, '5748f272f97e86910c05fb3d392c8258eb24585576d562d2eb41d475fb91ae3d'),
}
checks = []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(label, condition):
    if condition is not True:
        raise AssertionError(label)
    checks.append(label)


mf_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
check('frozen_manifest_pin', pin(mf_raw) == {'bytes': 6628, 'sha256': MF_SHA})
mf = json.loads(mf_raw)
check('source_only_not_actual', mf['source_only'] is True and mf['actual'] is None)
check('41_payload', len(mf['files']) == 41)
actual_names = {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()}
check('exact_source_namespace', actual_names == set(mf['files']) | {'SOURCE_MANIFEST.json'})
source_bytes = {'SOURCE_MANIFEST.json': mf_raw}
ast_rows = []
imports = {}
for name, expected in sorted(mf['files'].items()):
    path = SOURCE / name
    check('regular_source:' + name, path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    check('source_pin:' + name, pin(raw) == expected)
    source_bytes[name] = raw
    if name.endswith('.py'):
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter('always')
            tree = ast.parse(raw, filename=name)
            compile(tree, name, 'exec')
        check('AST_no_warning:' + name, len(ws) == 0)
        ast_rows.append({'path': name, **pin(raw), 'lines': len(raw.splitlines())})
        modules = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.extend(x.name for x in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.append(node.module or '')
        imports[name] = sorted(set(modules))
check('27_AST', len(ast_rows) == 27)
check('9_active_2_controls', sum(x['path'].startswith('source/') for x in ast_rows) == 9
      and sum(x['path'].startswith('controls/') for x in ast_rows) == 2)
check('independent_verifier_imports', imports['source/verification.py'] == ['fractions', 'rational'])
check('expanded_source_bound', sum(map(len, source_bytes.values())) == 338531)

delivery_rows = []
for name, (size, sha) in EXPECTED_DELIVERY.items():
    raw = (DELIVERY / name).read_bytes()
    check('delivery_pin:' + name, pin(raw) == {'bytes': size, 'sha256': sha})
    delivery_rows.append({'path': str(DELIVERY / name), **pin(raw)})
archive = (DELIVERY / 'SOURCE_ORIGINALS.zip').read_bytes()
zip_rows = []
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    infos = z.infolist()
    check('42_unique_ZIP_members', len(infos) == 42 and len({i.filename for i in infos}) == 42)
    check('ZIP_exact_namespace', {i.filename for i in infos} == set(source_bytes))
    check('no_ZIP_comment', z.comment == b'')
    for info in infos:
        check('regular_ZIP:' + info.filename, not info.is_dir() and not info.flag_bits & 1
              and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG))
        with z.open(info) as f:
            raw = f.read(info.file_size + 1)
            check('ZIP_EOF:' + info.filename, f.read(1) == b'')
        check('ZIP_CRC_SHA_bytes:' + info.filename, len(raw) == info.file_size
              and raw == source_bytes[info.filename])
        zip_rows.append({'path': info.filename, **pin(raw), 'CRC32': info.CRC})
packet_raw = (DELIVERY / 'SOURCE_PACKET.json').read_bytes()
packet = json.loads(packet_raw)
check('packet_exact_keys', set(packet) == {'schema', 'source_manifest', 'archive', 'payload_count'})
check('packet_source_identity', packet['source_manifest'] == pin(mf_raw) and packet['payload_count'] == 41)
check('packet_archive_original', base64.b64decode(packet['archive']['base64'], validate=True) == archive
      and {k: packet['archive'][k] for k in ('bytes', 'sha256')} == pin(archive))
installer = (DELIVERY / 'INSTALL_SOURCE.py').read_bytes()
check('installer_original', installer == source_bytes['controls/INSTALL_SOURCE.py'])
install = json.loads((DELIVERY / 'INSTALL_NORMAL_REQUEST.json').read_bytes())
check('formal_install_stdin', install['stdin'].encode() == packet_raw and 'stdin_text' not in install)
check('formal_install_code', install['args'] == ['-I', '-B', '-S', '-c', installer.decode()])
check('formal_install_envelope', {k: v for k, v in install.items() if k not in ('stdin', 'args')} == {
    'host': 'desktop', 'executable': '/usr/bin/python3', 'cwd': str(Path(REMOTE).parent),
    'idempotency_key': 'ndu-joint-allocation-exact-source-install-29c21622-v1',
    'timeout_seconds': 90, 'memory_max_bytes': 256 << 20, 'cpu_quota_percent': 100, 'nice': 15})
template = json.loads(source_bytes['templates/NORMAL_REQUEST.template.json'])
normal = json.loads((DELIVERY / 'NORMAL_REQUEST.json').read_bytes())
expected = dict(template)
expected['args'] = ['-I', '-B', '-S', REMOTE + '/source_package/source/run_once.py',
                    '--root', REMOTE + '/source_package', '--source-sha', MF_SHA,
                    '--output', REMOTE + '/first_exact_v1']
check('exact_scientific_normal', normal == expected)
check('normal_fixed_budget', normal['timeout_seconds'] == 90 and normal['memory_max_bytes'] == 256 << 20)
build = json.loads((DELIVERY / 'BUILD_NORMAL_REQUEST.json').read_bytes())
check('metadata_builder_arguments', build['args'] == ['-I', '-B', '-S',
      REMOTE + '/source_package/controls/BUILD_REQUEST.py', '--source', REMOTE + '/source_package',
      '--source-sha', MF_SHA, '--output', REMOTE + '/finalized_metadata_v1'])
check('metadata_builder_envelope', {k: v for k, v in build.items() if k != 'args'} == {
    'host': 'desktop', 'executable': '/usr/bin/python3', 'cwd': REMOTE,
    'idempotency_key': 'ndu-joint-allocation-exact-build-request-29c21622-v1',
    'timeout_seconds': 45, 'memory_max_bytes': 256 << 20, 'cpu_quota_percent': 100, 'nice': 15})

scope = json.loads(source_bytes['SOURCE_SCOPE.json'])
inheritance = []
for row in scope['originals']:
    copy = source_bytes[row['copy']]
    original = Path(row['source']).read_bytes()
    check('inherited_complete_bytes:' + row['copy'], copy == original
          and pin(copy) == {k: row[k] for k in ('bytes', 'sha256')})
    inheritance.append({'path': row['copy'], 'origin': row['source'], **pin(copy)})
check('20_inherited_originals', len(inheritance) == 20)
case_tree = ast.parse(source_bytes['source/cases.py'])
case_counts = {}
for node in case_tree.body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in ('CASES', 'NEGATIVE_CONTROLS'):
                check('literal_finite_cases:' + target.id, isinstance(node.value, (ast.Tuple, ast.List)))
                case_counts[target.id] = len(node.value.elts)
check('six_cases_two_controls_AST', case_counts == {'CASES': 6, 'NEGATIVE_CONTROLS': 2})
fixed = json.loads(source_bytes['metadata/FIXED_COUNTS.json'])
check('fixed_counts', fixed['synthetic_cases'] == 6 and fixed['faces_per_case'] == 162
      and fixed['total_faces'] == 972 and fixed['complete_records'] == 34
      and fixed['positive_boolean_conditions'] == 120 and fixed['negative_control_expected_rejections'] == 2
      and fixed['success_archive_members'] == 42 and fixed['actual'] is None and fixed['J1_calls'] == 0)
status = json.loads(source_bytes['metadata/ACTUAL_STATUS.json'])
check('frozen_actual_null', status['actual'] is None and status['J1_runtime_implemented'] is False
      and status['root_normal_started'] is False)
result = {'schema': 'repo-audit.joint-allocation-exact.peer-metadata.v1', 'passed': True,
          'source_manifest': pin(mf_raw), 'checks': len(checks), 'check_names': checks,
          'payload_count': 41, 'ZIP_members': 42, 'AST_count': 27, 'AST_warnings': 0,
          'source_expanded_bytes': sum(map(len, source_bytes.values())), 'AST': ast_rows,
          'ZIP_members_read_in_full': zip_rows, 'delivery_pins': delivery_rows,
          'inherited_originals': inheritance, 'active_imports': {k:v for k,v in imports.items() if k.startswith('source/')},
          'solver_verifier_fixture_model_native_codec_interval_installer_calls': 0,
          'H_or_ref_operations': 0, 'actual_qualification': None,
          'mathematical_checks_are_written_hand_derivations_not_executed_functions': True}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / 'METADATA_CHECK.json').write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
print(json.dumps({k: result[k] for k in ('passed','checks','payload_count','ZIP_members','AST_count','AST_warnings')}, sort_keys=True))
