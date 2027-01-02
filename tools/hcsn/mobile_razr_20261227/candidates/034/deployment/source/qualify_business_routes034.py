import ast
import copy
import hashlib
import json
from pathlib import Path
import runpy
import sys

ROOT = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
BUSINESS = ROOT / 'controller-business034-r1'
OUTPUT = ROOT / 'business-controller-qualification-r1'
APK = 'd44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
VERSION = '0.568766034.0-hcsn-local-bg'
SOURCE_DEX = Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766026-r1/controller/probe.dex')
DEX_PIN = {'bytes':111940, 'sha256':'c418464c4b9ed7ac55c9d444ca6428c0e7a3cc22bb05a238d6ea447cc377a489'}
EXPECTED = {
    'notes-r1': {'bytes':433313, 'sha256':'2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2'},
    'ctrip-r1': {'bytes':436251, 'sha256':'593e38809c02cce6583448440062d6f0d92e6f8ad5223c15384cb249db0928ec'},
}
def need(value, message):
    if not value:
        raise RuntimeError(message)

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()

def ref(path):
    path = Path(path)
    raw = path.read_bytes()
    return {'path':str(path), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}

def short(value):
    return {key:value[key] for key in ('bytes','sha256')}

def same_ref(value):
    need(ref(value['path']) == value, 'FROZEN_ACTUAL_FILE_CHANGED:' + value['path'])

def refusal(action):
    try:
        action()
    except (ValueError, RuntimeError, AssertionError) as error:
        return {'rejected':True,'error':str(error)}
    raise RuntimeError('EXPECTED_REFUSAL_DID_NOT_HAPPEN')

def no_external_execution(event, args):
    if event in ('subprocess.Popen','os.system','os.posix_spawn','os.posix_spawnp','os.exec',
                 'socket.connect','socket.bind'):
        raise RuntimeError('HOST_ONLY_QUALIFICATION_FORBIDS:' + event)

sys.addaudithook(no_external_execution)
need(not OUTPUT.exists(), 'NEW_QUALIFICATION_OUTPUT_REQUIRED')
need(short(ref(SOURCE_DEX)) == DEX_PIN, 'EXACT_EXISTING_HELPER_REQUIRED')
routes = []
clis = []
for route in ('notes-r1','ctrip-r1'):
    root = BUSINESS / route
    directory = root / 'controller'
    result_path = root / 'RESULT.json'
    migration = json.loads(result_path.read_text())
    need(migration['passed'] is True and migration['phone_operations'] == 0
         and migration['controller_executed'] is False and migration['business_success_claimed'] is False,
         'ACTUAL_HOST_ONLY_MIGRATION_REQUIRED')
    for item in migration['files']:
        same_ref(item)
    entry = Path(migration['controller_entry']['path'])
    same_ref(migration['controller_entry'])
    need(short(ref(entry)) == EXPECTED[route], 'FROZEN_BUSINESS_ENTRY_REQUIRED')
    binding_path = Path(migration['binding']['path'])
    same_ref(migration['binding'])
    binding = json.loads(binding_path.read_text())
    support_path = directory / 'htp316_controller_support034_functional.py'
    support = runpy.run_path(str(support_path), run_name='qualification_support034')
    need(support['binding'](binding, migration['binding']['sha256']) == binding,
         'ACTUAL_COMPLETE_BINDING_POSITIVE')
    wrong_apk = copy.deepcopy(binding)
    wrong_apk['product']['apk']['sha256'] = '0' * 64
    wrong_apk['deployment']['apk_sha256'] = '0' * 64
    wrong_apk['signature_verification']['apk_sha256'] = '0' * 64
    bad_apk_result = refusal(lambda: support['binding'](
        wrong_apk, hashlib.sha256(support['encoded'](wrong_apk)).hexdigest()))
    wrong_proof = copy.deepcopy(binding)
    wrong_proof['functional_successor']['proof']['product']['version_code'] = 568766032
    bad_proof_result = refusal(lambda: support['binding'](
        wrong_proof, hashlib.sha256(support['encoded'](wrong_proof)).hexdigest()))
    source = entry.read_text()
    tree = ast.parse(source)
    function = next(node for node in tree.body if isinstance(node,ast.FunctionDef)
                    and node.name == '_exact_product_runtime_preparation_maximum')
    context = {}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(entry), 'exec'), context)
    cap = context[function.name]
    state = {'version_code':568766034,'version_name':VERSION,'apk_sha256':APK,
             'target_package':'ctrip.android.view','target_user':10}
    identity = {'target':{'package':'ctrip.android.view'}}
    expected_cap = 30000 if route == 'ctrip-r1' else 21500
    need(cap(state,identity,True) == expected_cap, 'EXACT_ROUTE_PREPARATION_CAP')
    cap_tests = [{'case':'actual034-ctrip-handoff','maximum_ms':expected_cap}]
    for field, value in [('version_code',568766032),('version_name','wrong'),
                         ('apk_sha256','0'*64),('target_user',0),
                         ('target_package','com.philkes.notallyx')]:
        changed = dict(state)
        changed[field] = value
        need(cap(changed,identity,True) == 21500, 'CAP_SCOPE_ESCAPE:' + field)
        cap_tests.append({'case':'wrong-' + field,'maximum_ms':21500})
    need(cap(state,identity,False) == 21500 and cap(state,{'target':{}},True) == 21500,
         'EXACT_RUNTIME_HANDOFF_AND_TARGET_REQUIRED')
    cap_tests.extend([{'case':'no-runtime-handoff','maximum_ms':21500},
                      {'case':'wrong-identity-target','maximum_ms':21500}])
    notes_contract = runpy.run_path(str(directory / 'htp316/htp316_receipt_contract.py'),
                                   run_name='qualification_notes034')
    gpu_scope = runpy.run_path(str(directory / 'edit1gpu034_functional_scope.py'),
                              run_name='qualification_gpu034')
    note_args = (notes_contract['PROFILE'],'npu','com.philkes.notallyx',10,'general')
    flight_args = (gpu_scope['PROFILE'],'gpu','ctrip.android.view',10,'general')
    need(notes_contract['admitted'](*note_args) is True
         and gpu_scope['admitted'](*flight_args) is True, 'ACTUAL_SEPARATE_ABI_POSITIVES')
    need(notes_contract['admitted'](*flight_args) is False
         and gpu_scope['admitted'](*note_args) is False, 'CROSS_ABI_MUST_REFUSE')
    need(notes_contract['admitted'](*note_args[:3],0,note_args[4]) is False
         and gpu_scope['admitted'](*flight_args[:3],0,flight_args[4]) is False,
         'USER_ZERO_MUST_REFUSE')
    sessions = directory / 'sessions'
    need(sessions.is_dir() and not list(sessions.iterdir()), 'NEW_EMPTY_SESSIONS_REQUIRED')
    package = note_args[2] if route == 'notes-r1' else flight_args[2]
    profile = note_args[0] if route == 'notes-r1' else flight_args[0]
    compute = 'npu' if route == 'notes-r1' else 'gpu'
    session = sessions / ('acceptance034-notes-r1' if route == 'notes-r1' else 'acceptance034-ctrip-r1')
    argv = ['/usr/bin/python3','-I','-B',str(entry),'create',
            '--session',str(session),'--dex',str(SOURCE_DEX),'--ordinary-main-vd',
            '--selection-mode','general','--target-package',package,'--target-user','10',
            '--expected-profile',profile,'--expected-compute',compute,'--apk-sha256',APK,
            '--version-code','568766034','--version-name',VERSION,
            '--instruction','<ROOT_TASK_INSTRUCTION>']
    clis.append({'route':route,'argv':argv,'session_path_exists':False,
                 'instruction_placeholder_must_be_replaced':True,
                 'installation_must_be_observed_by_original_guard':True,
                 'capture_argv':['/usr/bin/python3','-I','-B',str(entry),'capture','--session',str(session)],
                 'release_argv':['/usr/bin/python3','-I','-B',str(entry),'release','--session',str(session)],
                 'coordinate_actions_require_fresh_original_inspection':True})
    routes.append({'route':route,'migration':ref(result_path),'controller_entry':ref(entry),
                   'binding':ref(binding_path),'support':ref(support_path),
                   'actual_files_rechecked':len(migration['files']),
                   'complete_binding_positive':True,'wrong_apk':bad_apk_result,
                   'wrong_frozen_proof':bad_proof_result,'cap_tests':cap_tests,
                   'separate_abi_positive_cases':2,'cross_abi_refusal_cases':2,
                   'user_zero_refusal_cases':2,'new_empty_sessions':str(sessions),
                   'sessions_created':0,'controller_executed':False})
OUTPUT.mkdir()
cli_path = OUTPUT / 'FRESH-SESSION-CLI.json'
cli_path.write_bytes(encoded({'schema':'hepta.034.business-fresh-session-cli.v1',
    'phone_operations':0,'executed':False,'helper':ref(SOURCE_DEX),'routes':clis}))
report = {'schema':'hepta.034.business-controller-host-qualification.v1','passed':True,
    'source':ref(__file__),'phone_operations':0,'external_process_operations':0,
    'controller_executed':False,'sessions_created':0,'installation_observed':False,
    'business_success_claimed':False,'helper':ref(SOURCE_DEX),'routes':routes,
    'fresh_cli':ref(cli_path)}
result = OUTPUT / 'RESULT.json'
result.write_bytes(encoded(report))
print(json.dumps({'result':ref(result),'fresh_cli':ref(cli_path),'passed':True,
                  'phone_operations':0,'controller_executed':False,
                  'route_summary':[{'route':x['route'],'actual_files_rechecked':x['actual_files_rechecked'],
                                    'cap_tests':len(x['cap_tests'])}for x in routes]}))
