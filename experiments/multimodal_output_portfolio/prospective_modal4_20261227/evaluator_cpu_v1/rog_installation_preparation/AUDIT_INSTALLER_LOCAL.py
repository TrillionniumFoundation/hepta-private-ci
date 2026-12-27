"""Read-only file identities and AST of the installer; never import a candidate."""
from pathlib import Path, PurePosixPath
import ast
import base64
import gzip
import hashlib
import json

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
CANDIDATE = BASE / 'root_n7_cpu_port_v1' / 'candidate_v2'
checks = []

def record(name, condition, detail=None):
    checks.append({'name': name, 'passed': bool(condition), 'detail': detail})
    if not condition:
        raise ValueError(name)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def original(path):
    raw = path.read_bytes()
    return raw, pin(raw)

packet_raw, packet_pin = original(HERE / 'SOURCE_PACKET.json')
packet = json.loads(packet_raw)
gzip_raw, gzip_pin = original(HERE / 'SOURCE_PACKET.json.gz')
record('original_packet_pin', packet_pin == {'bytes': 1690697, 'sha256': 'ac00d81ff6556cc1a2482905bfd4cd4b1f8c9cc92b6461f024a9bfb5083a4e5d'})
record('original_gzip_pin', gzip_pin == {'bytes': 448238, 'sha256': 'ec8d8fd4a8cbf39a0d5589c6689b64fe06d96e699a05f19185b70293ad493244'})
record('lossless_packet_gzip', gzip.decompress(gzip_raw) == packet_raw)
record('exact_167_members', len(packet['files']) == 167)
record('published_source_commit', packet['publication_commit'] == 'bede995ea361e9920a2cc174345df42153e079d9')
record('fixed_install_root', packet['root'] == '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1')
expected = {}
for scope, filename, count, sha in (
    ('frozen_source', 'SOURCE_MANIFEST.json', 162, 'd7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a'),
    ('execution', 'EXECUTOR_MANIFEST.json', 3, '1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'),
):
    key = scope + '/' + filename
    raw = packet['files'][key]['original_utf8'].encode('utf-8')
    record(scope + '.manifest_sha', hashlib.sha256(raw).hexdigest() == sha)
    manifest = json.loads(raw)
    record(scope + '.member_count_without_self', len(manifest['files']) == count)
    expected[key] = pin(raw)
    expected.update({scope + '/' + k: v for k, v in manifest['files'].items()})
record('exact_manifest_namespace', set(expected) == set(packet['files']))
python_names = []
for name, item in sorted(packet['files'].items()):
    relative = PurePosixPath(name)
    record(name + '.safe_relative_name', not relative.is_absolute() and str(relative) == name and
           all(p not in ('', '.', '..') for p in name.split('/')) and '\\' not in name and '\x00' not in name)
    raw = item['original_utf8'].encode('utf-8')
    record(name + '.packet_manifest_bytes', pin(raw) == expected[name] == {'bytes': item['bytes'], 'sha256': item['sha256']})
    record(name + '.candidate_original_same_bytes', (CANDIDATE / name).read_bytes() == raw)
    if name.endswith('.py'):
        tree = ast.parse(raw, filename=str(CANDIDATE / name))
        compile(tree, str(CANDIDATE / name), 'exec', dont_inherit=True)
        python_names.append(name)
record('source_AST121', sum(n.startswith('frozen_source/') for n in python_names) == 121)
record('executor_AST2', sum(n.startswith('execution/') for n in python_names) == 2)
record('total_AST123', len(python_names) == 123)

script_raw, script_pin = original(HERE / 'PREPARE_SOURCE.py')
record('frozen_installer_sha', script_pin == {'bytes': 15085, 'sha256': 'eac7f9fe7cc6c24009c870ff36f234e1033a9bd07eaa10a0f5614ffe6ca9d04f'})
tree = ast.parse(script_raw, filename=str(HERE / 'PREPARE_SOURCE.py'))
compile(tree, str(HERE / 'PREPARE_SOURCE.py'), 'exec', dont_inherit=True)
imports = []
open_calls = []
mkdir_calls = []
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imports.extend(alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom):
        imports.append(node.module)
    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            record('installer.call.' + str(node.lineno), node.func.id not in ('eval', 'exec', '__import__'))
        elif isinstance(node.func, ast.Attribute):
            record('installer.attribute_call.' + str(node.lineno), node.func.attr not in ('system', 'Popen', 'run', 'import_module', 'urlopen', 'connect', 'load_model', 'from_pretrained'))
            if node.func.attr == 'open':
                open_calls.append({'line': node.lineno, 'expression': ast.unparse(node)})
                if not (isinstance(node.func.value, ast.Name) and node.func.value.id == 'os'):
                    record('installer.open_mode.' + str(node.lineno), bool(node.args) and isinstance(node.args[0], ast.Constant) and node.args[0].value in ('rb', 'xb') or
                           isinstance(node.func.value, ast.Name) and node.func.value.id == 'z' and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value == 'r')
            elif node.func.attr == 'mkdir':
                mkdir_calls.append({'line': node.lineno, 'expression': ast.unparse(node)})
                record('installer.mkdir_exclusive.' + str(node.lineno), any(k.arg == 'exist_ok' and isinstance(k.value, ast.Constant) and k.value.value is False for k in node.keywords))
allowed = {'ast','base64','gzip','hashlib','io','json','os','platform','re','resource','stat','sys','time','traceback','zipfile','pathlib'}
record('installer_stdlib_imports_only', set(imports) <= allowed)
record('installer_no_torch_numpy_transformers_imports', not set(imports) & {'torch', 'numpy', 'transformers'})

request_raw, request_pin = original(HERE / 'NORMAL_SOURCE_PREPARATION_REQUEST.json')
request = json.loads(request_raw)
record('request_unchanged_pin', request_pin == {'bytes': 629201, 'sha256': 'a3ccbd30d983ccf90e2f1a021434f30691e2f2315485c77e35b3b7cf55aad941'})
record('normal_exact_preparer_argv', request['args'] == ['-I', '-B', '-u', '-c', script_raw.decode()])
wire = json.loads(request['stdin'])
record('normal_preparer_original', wire['preparer_original_utf8'].encode() == script_raw and wire['preparer_sha256'] == script_pin['sha256'])
record('normal_original_source_gzip', base64.b64decode(wire['source_packet_gzip_base64'], validate=True) == gzip_raw)
record('normal_stdin_under1MiB', len(request['stdin'].encode()) == 613231 < 1 << 20)
record('normal_fixed_host_key', request['host'] == 'rog' and request['idempotency_key'] == 'ndu-n7-cpu-source-only-29c21622-v1')
record('normal_fixed_resources', request['timeout_seconds'] == 180 and request['cpu_quota_percent'] == 100 and request['memory_max_bytes'] == 512 << 20 and request['nice'] == 15)
transfer = json.loads((BASE / 'runtime_hia_cpu28_env_transport_rog_v1' / 'TRANSFER_PLAN.json').read_text())
record('same_ten_prerequisite_originals', packet['mirror_required'] == transfer['files'])
record('ten_prerequisites_only_metadata', len(packet['mirror_required']) == 10 and sum(r['bytes'] for r in packet['mirror_required']) == 1358324)

metadata_names = ['INTENT.json','PREPARER.original.py','SOURCE_PACKET.original.json','SOURCE_READBACK.json.gz',
                  'SOURCE_AFTER.json','STATIC_REPORT.json','FILE_MANIFEST.json','SOURCE_PREPARATION.original.zip',
                  'ARCHIVE_RECEIPT.json','PROCESS.json']
result = {
    'schema': 'ndu.n7.cpu.installer-local-audit.v1', 'passed': True, 'checks': checks,
    'all_check_count': len(checks), 'candidate_file_count': 167, 'candidate_total_bytes': sum(x['bytes'] for x in expected.values()),
    'AST_only': {'source': 121, 'executor': 2, 'installer': 1},
    'source_packet': packet_pin, 'installer': script_pin, 'normal_request': request_pin,
    'write_namespace': {'root': packet['root'], 'source_files': sorted(expected),
                        'success_metadata_files': ['source_preparation_v1/' + x for x in metadata_names],
                        'failure_extra': 'source_preparation_v1/FAILURE.json',
                        'success_regular_files_total': 177, 'archive_members': 174},
    'open_calls': open_calls, 'mkdir_calls': mkdir_calls, 'stdlib_imports': sorted(set(imports)),
    'scope': 'Static code and complete local byte identities. No installer execution or remote access.',
    'candidate_imports': 0, 'models_native_windows_media_targets': 0, 'remote_START': 0,
    'mirror_actual_complete': False, 'source_install_actual_complete': False,
}
out = HERE / 'LOCAL_INSTALLER_AUDIT.json'
raw = (json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
with out.open('xb') as f:
    f.write(raw)
print(json.dumps({'passed': True, 'checks': len(checks), 'report': {'path': str(out), **pin(raw)},
                  'AST_only': result['AST_only'], 'remote_START': 0}, sort_keys=True))
