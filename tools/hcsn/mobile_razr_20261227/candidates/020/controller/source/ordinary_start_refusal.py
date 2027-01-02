"""Read-only consumer for an original GeneralAppStartAttempt memory rejection.
The producer record grants no task, input, cleanup, retry, or business success.
Only the original driver can execute its existing owned-display release.
Import performs no I/O.
"""
import hashlib
import json
import math
import re
import shlex
from pathlib import Path

PROTOCOL = 'hepta.ordinary-start-attempt-consumer.v1'
PRODUCER_SCHEMA = 'hepta.general-app-start-attempt.v1'
PRODUCT_VERSION = 568766020
PRODUCT_NAME = '0.568766020.0-hcsn-local-bg'
PKG = 'org.trillionnium.hepta.local'
COMPONENT = PKG + '/' + PKG + '.BackgroundControlActivity'
UID = 10481
ATTEMPT = r'[0-9a-f]{32}'
UUID = r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
BASE = 'files/general-app-start-attempts-v1'
MAX_RECORD = 65536
MAX_AGE_MS = 900000

# Complete HOST evidence from two bounded whole-directory observations.
# One slot is reserved before Start; capacity is never an input/retry permit.
HISTORY_SCHEMA = 'hepta.start-attempt.complete-history.v2'
MAX_HISTORY_ENTRIES = 4096
MAX_PREEXISTING_ATTEMPTS = MAX_HISTORY_ENTRIES - 1
MAX_HISTORY_PACKET_BYTES = 2 * 1024 * 1024
MAX_HISTORY_SECONDS = 20.0
MAX_START_BASELINE_BYTES = 256 * 1024
HISTORY_PROOF_FIELDS = set('schema status entry_count reads canonical packet_bytes_total started_host_monotonic finished_host_monotonic deadline_host_monotonic max_entries max_packet_bytes max_total_seconds complete same_complete_history_identity atomic_snapshot_claimed input_authorized cleanup_authorized automatic_retry'.split())
REQUEST_FIELDS = set('schema attempt_id instruction_present instruction_sha256 started_elapsed_ms started_wall_ms binding business_task_created input_authority cleanup_authority'.split())
DECISION_FIELDS = set('schema attempt_id request_sha256 request stage outcome publication_semantics decided_elapsed_ms decided_wall_ms admitted_task_id business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry reason error_class this_attempt_created_run this_attempt_requested_foreground_service this_attempt_dispatched_worker this_attempt_launched_target_app this_attempt_requested_model reason_code memory'.split())
BINDING_FIELDS = set('source selection_mode selected_target_sha256 budget_id budget_saved app_uid app_pid process_instance package version_code version_name last_update_time boot_count runtime_generation_id configuration_source_known configuration_file_present configuration_bytes configuration_sha256 runtime_configuration controller'.split())
CONTROLLER_FIELDS = set('component task_id display_id validated generation display_name host_display_unique_id_reference unique_id_observed_by_app'.split())
CONFIG_FIELDS = set('model_profile model_sha256 compute context_tokens threads visual_observation_only minimum_available_bytes'.split())
MEMORY_FIELDS = set('available_bytes minimum_available_bytes measurement_valid low_memory source kernel_status'.split())
FALSE_DECISION_FIELDS = tuple('business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry this_attempt_created_run this_attempt_requested_foreground_service this_attempt_dispatched_worker this_attempt_launched_target_app this_attempt_requested_model'.split())


# Unbound source retains its historical identity; only a normal future binding enables this domain.
NOTE_SYNTAX_FIRST_PRODUCT_VERSION = 546
NOTE_SYNTAX_PROTOCOL = PROTOCOL + '.note-syntax-rejection.v1'
NOTE_SYNTAX_REASON = 'NotallyX 笔记指令需清楚分开一个标题和一段正文；多应用、附加动作或歧义内容请拆开，正文也可用引号标明。'
NOTE_SYNTAX_DECISION_FIELDS = DECISION_FIELDS - {'reason_code','memory'}


# Explicit mapping of the unchanged StartAttempt metadata to the actual HCSN
# source ABI. Metadata alone does not verify embedded weight bytes or GPU work.
HCSN_SOURCE = {'schema':'hepta.local-runtime.hcsn.v1',
    'model_profile':'hepta-hcsn-razr-edit1-gles','compute':'gpu',
    'checkpoint_sha256':'cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced',
    'edit_epoch':1,'feature_abi':'hepta.razr.hcsn.features32.v1',
    'input_features':32,'state_values':64,'output_heads':28,'worker_threads':1}
HCSN_PRODUCER_CONFIGURATION = {'model_profile':HCSN_SOURCE['model_profile'],
    'model_sha256':HCSN_SOURCE['checkpoint_sha256'],'compute':'gpu',
    'context_tokens':0,'threads':1,'visual_observation_only':False,'minimum_available_bytes':67108864}
HCSN_UI_MODEL_FIRST_PRODUCT_VERSION = 568766007
HCSN_UI_MODEL_PROTOCOL = PROTOCOL+'.hcsn-ui-model-file-rejection.v1'
HCSN_UI_MODEL_REASON = '所选本机模型文件尚未导入。'
HCSN_UI_MODEL_DECISION_FIELDS = DECISION_FIELDS - {'reason_code','memory'}

NPU_HCSN_SOURCE = dict(HCSN_SOURCE,
    schema='hepta.local-runtime.hcsn-npu-business.v1',
    model_profile='hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business', compute='npu',
    provider='qnn-htp-private-2.37-retire-drain', native_schema='hepta.hcsn-qnn-native-retire-drain.v1',
    native_library_sha256='05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922',
    artifact_manifest_sha256='48a9ca6df5969225ec6ca889d9f3a8b6ff031c292b10345aa2617b93e1c1f653',
    cancellation_mode='retire-and-drain')
NPU_HCSN_PRODUCER_CONFIGURATION = dict(HCSN_PRODUCER_CONFIGURATION,
    model_profile=NPU_HCSN_SOURCE['model_profile'], compute='npu', minimum_available_bytes=268435456)

def require_hcsn_configuration(config,runtime):
    if type(runtime) is dict and runtime.get('model_profile') == NPU_HCSN_SOURCE['model_profile']:
        need(set(runtime) == set(NPU_HCSN_SOURCE)
             and all(type(runtime[k]) is type(v) and runtime[k] == v for k,v in NPU_HCSN_SOURCE.items()),
             'exact NPU source schema/provider/native/cancellation ABI required')
        need(type(config) is dict and set(config) == CONFIG_FIELDS == set(NPU_HCSN_PRODUCER_CONFIGURATION)
             and all(type(config[k]) is type(v) and config[k] == v
                     for k,v in NPU_HCSN_PRODUCER_CONFIGURATION.items()),
             'original StartAttempt NPU metadata differs from exact source ABI')
        return {'source_abi_bound':True, 'producer_metadata_bound':True,
            'embedded_weight_bytes_verified':False, 'gpu_inference_verified':False,
            'npu_inference_verified':False, 'asset_verification_required_independently':True}
    need(type(runtime) is dict and set(runtime)==set(HCSN_SOURCE)
         and all(type(runtime[k]) is type(v) and runtime[k]==v for k,v in HCSN_SOURCE.items()),
         'exact HCSN source schema/checkpoint/epoch/feature-state-head ABI required')
    need(type(config) is dict and set(config)==CONFIG_FIELDS==set(HCSN_PRODUCER_CONFIGURATION)
         and all(type(config[k]) is type(v) and config[k]==v
                 for k,v in HCSN_PRODUCER_CONFIGURATION.items()),
         'original StartAttempt HCSN metadata differs from exact source ABI')
    return {'source_abi_bound':True,'producer_metadata_bound':True,
        'embedded_weight_bytes_verified':False,'gpu_inference_verified':False,
        'asset_verification_required_independently':True}

def _hcsn_ui_model_domain(outcome):
    return (type(PRODUCT_VERSION) is int and PRODUCT_VERSION in (568766007,568766008,568766009,568766010,568766011,568766012,568766013,568766014,568766016,568766017,568766018,568766019,568766020)
        and outcome.get('stage')=='UI_PREPARATION'
        and outcome.get('error_class')=='java.lang.IllegalStateException'
        and outcome.get('reason')==HCSN_UI_MODEL_REASON)

def _note_syntax_domain(outcome):
    return (type(PRODUCT_VERSION) is int and PRODUCT_VERSION >= NOTE_SYNTAX_FIRST_PRODUCT_VERSION
        and outcome.get('stage') == 'SESSION_ADMISSION_CHECKS'
        and outcome.get('error_class') == 'java.lang.IllegalArgumentException'
        and outcome.get('reason') == NOTE_SYNTAX_REASON)

def need(value, message):
    if not value:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def integer(value, name, minimum=0):
    need(type(value) is int and minimum <= value < (1 << 63), 'exact integer ' + name)
    return value

def identifier(value, pattern, name):
    need(type(value) is str and re.fullmatch(pattern, value) is not None, 'canonical ' + name)
    return value

def decode(raw, maximum, allow_float=False):
    need(type(raw) is bytes and 0 < len(raw) <= maximum, 'complete bounded JSON required')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def bad(value):
        raise ValueError('noninteger or nonfinite JSON scalar')
    result = json.loads(raw.decode('utf-8','strict'), object_pairs_hook=pairs,
        parse_float=float if allow_float else bad, parse_constant=bad)
    need(type(result) is dict, 'JSON object required')
    return result

MAIN_VD_MODE = 'ordinary_main_vd_v1'
MAIN_COMPONENT = PKG + '/' + PKG + '.MainActivity'
MAIN_CONTROLLER_FIELDS = CONTROLLER_FIELDS

def controller_component(state):
    mode = state.get('controller_entry_mode')
    need(mode is None or type(mode) is str and mode == MAIN_VD_MODE,
         'unknown original controller entry mode')
    if mode is None:
        return COMPONENT
    need(state.get('selection_mode') == 'general' and type(state.get('target_user')) is int
         and state['target_user'] == 10, 'ordinary Main is the original General work-profile entry only')
    return MAIN_COMPONENT

def require_controller_observation(binding, expected, state):
    if controller_component(state) == MAIN_COMPONENT:
        controller = binding['controller']; task = expected['controller_task']
        need(type(controller) is dict and set(controller) == MAIN_CONTROLLER_FIELDS
             and controller['validated'] is True
             and controller['component'] == MAIN_COMPONENT
             and type(controller['task_id']) is int and controller['task_id'] == task['task_id']
             and type(controller['display_id']) is int and controller['display_id'] == state['display_id']
             and controller['display_id'] > 1
             and controller['generation'] == state['generation']
             and controller['display_name'] == expected['display_name']
             and controller['host_display_unique_id_reference'] == expected['display_unique_id']
             and controller['unique_id_observed_by_app'] is False, 'original Main VD observation differs')
        return
    controller=binding['controller'];task=expected['controller_task']
    need(type(controller) is dict and set(controller) == CONTROLLER_FIELDS
         and controller['validated'] is True and controller['component'] == COMPONENT
         and type(controller['task_id']) is int and controller['task_id'] == task['task_id']
         and type(controller['display_id']) is int and controller['display_id'] == state['display_id']
         and controller['generation'] == state['generation']
         and controller['display_name'] == expected['display_name']
         and controller['host_display_unique_id_reference'] == expected['display_unique_id']
         and controller['unique_id_observed_by_app'] is False, 'owned controller observation differs')

def _binding(expected, state, negative=False):
    need(state.get('start_refusal_protocol') == PROTOCOL
         and state.get('selection_mode') == 'general'
         and type(state.get('version_code')) is int and state['version_code'] == PRODUCT_VERSION
         and state.get('version_name') == PRODUCT_NAME,
         'new exactly bound producer/controller required')
    need(type(expected) is dict and expected.get('schema') == PROTOCOL + '.expectation'
         and expected.get('captured_before_start') is True, 'pre-Start expectation required')
    for name in ('session_id','host_boot','phone_boot','apk_sha256','version_code','version_name',
                 'instruction_sha256','generation','display_id'):
        need(expected.get(name) == state.get(name), 'pre-Start identity changed: ' + name)
    identifier(state.get('apk_sha256'), '[0-9a-f]{64}', 'bound APK SHA256')
    need(expected.get('controller_task') == state.get('task')
         and expected.get('display_unique_id') == state['bound_display_readback']['display_unique_id']
         and expected.get('display_name') == state['bound_display_readback']['display_name'],
         'original controller task/display binding changed')
    need(expected.get('controller_entry_mode') == state.get('controller_entry_mode'),
         'controller entry mode changed after pre-Start baseline')
    task = expected['controller_task']
    need(type(task) is dict and type(task.get('uid')) is int and task['uid'] == UID
         and type(task.get('user_id')) is int and task['user_id'] == 0
         and task.get('component') == controller_component(state) and task.get('display_id') == state['display_id']
         and task.get('generation') == state['generation'] and task.get('phone_boot') == state['phone_boot'],
         'exact controller Activity required')
    integer(task.get('task_id'), 'controller task', 1)
    integer(state.get('display_id'), 'owned display', 2)
    identifier(state.get('generation'), UUID, 'owned generation')
    need(type(state.get('instruction')) is str
         and digest(state['instruction'].encode()) == state['instruction_sha256'], 'raw instruction changed')
    need(state.get('start_attempted') is True and state.get('general_start_dispatch_attempted') is True,
         'original single-use Start dispatch marker required')
    if negative:
        need(state.get('business_start_observed') is False
             and state.get('general_start_observed') in (None, False)
             and state.get('business_task_id') is None and state.get('general_task_id') is None,
             'negative receipt conflicts with an observed business task')
    previous = expected.get('preexisting_attempts')
    need(type(previous) is list and len(previous) <= MAX_PREEXISTING_ATTEMPTS and len(previous) == len(set(previous)),
         'complete pre-Start attempt inventory required')
    for item in previous:
        identifier(item, ATTEMPT, 'preexisting attempt')
    settings = state.get('start_settings')
    need(type(settings) is dict and settings.get('mode') == 'general'
         and expected.get('runtime') == settings.get('current_runtime')
         and expected.get('runtime_source_sha256') == settings['files']['runtime']['sha256']
         and expected.get('runtime_source_bytes') == settings['files']['runtime']['bytes']
         and expected.get('selection') == {'automatic':settings['general_automatic'],
             'target_sha256':None if settings['selected_entry'] is None else settings['selected_entry']['target_sha256'],
             'budget':settings['task_budget']},
         'pre-Start runtime/selection identity changed')


def validate(request_raw, outcome_raw, expected, state, current, attempt_id):
    """Pure validation; current must come from the driver's read-only adapter."""
    _binding(expected, state, negative=True)
    identifier(attempt_id, ATTEMPT, 'new attempt')
    need(attempt_id not in expected['preexisting_attempts'], 'historical attempt cannot close a new Start')
    request, outcome = decode(request_raw,32768), decode(outcome_raw,MAX_RECORD)
    need(set(request) == REQUEST_FIELDS and set(outcome) == DECISION_FIELDS, 'exact producer fields required')
    need(request['schema'] == PRODUCER_SCHEMA and outcome['schema'] == PRODUCER_SCHEMA + '.decision'
         and request['attempt_id'] == outcome['attempt_id'] == attempt_id
         and outcome['request_sha256'] == digest(request_raw) and outcome['request'] == request,
         'original request/decision binding differs')
    need(request['instruction_present'] is True and request['instruction_sha256'] == state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created','input_authority','cleanup_authority')),
         'request instruction or no-authority assertions differ')
    need(outcome['outcome'] == 'REJECTED_BEFORE_HANDOFF' and outcome['stage'] == 'MEMORY_ADMISSION'
         and outcome['publication_semantics'] == 'write_ahead_decision_not_caller_acknowledgement'
         and outcome['admitted_task_id'] is None and all(outcome[k] is False for k in FALSE_DECISION_FIELDS)
         and outcome['reason_code'] == 'MEMORY_ADMISSION_REJECTED'
         and outcome['error_class'] == PKG + '.GeneralAppStartMemory$Refusal',
         'typed original pre-Run memory rejection required')
    need(type(outcome['reason']) is str and 0 < len(outcome['reason']) <= 2048
         and '\x00' not in outcome['reason'], 'bounded original refusal reason required')
    binding = request['binding']
    need(type(binding) is dict and set(binding) == BINDING_FIELDS, 'complete producer binding observations required')
    need(binding['source'] == 'user_button' and binding['package'] == PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == PRODUCT_VERSION
         and binding['version_name'] == PRODUCT_NAME,
         'producer App/install/source identity differs')
    integer(binding['last_update_time'],'installation update',1)
    integer(binding['boot_count'],'observed boot count')
    identifier(binding['process_instance'],UUID,'producer process instance')
    identifier(binding['runtime_generation_id'],ATTEMPT,'immutable runtime generation')
    selection=expected['selection']
    need(type(selection['automatic']) is bool and binding['selection_mode'] == ('automatic' if selection['automatic'] else 'selected')
         and (selection['automatic'] or binding['selected_target_sha256'] == selection['target_sha256'])
         and binding['budget_saved'] is True and binding['budget_id'] == selection['budget']['budget_id'],
         'producer target mode, installation or task budget differs')
    if selection['automatic'] and binding['selected_target_sha256'] is not None:
        identifier(binding['selected_target_sha256'],'[0-9a-f]{64}','non-authoritative saved automatic selection')
    require_controller_observation(binding, expected, state)


    need(binding['configuration_source_known'] is True and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes']
         and binding['configuration_sha256'] == expected['runtime_source_sha256']
         and current.get('runtime_source_sha256') == expected['runtime_source_sha256']
         and current.get('runtime') == expected['runtime'], 'runtime source/configuration changed')
    config=binding['runtime_configuration'];runtime=expected['runtime']
    require_hcsn_configuration(config,runtime)
    memory=outcome['memory']
    need(type(memory) is dict and set(memory) == MEMORY_FIELDS
         and type(memory['available_bytes']) is int and -(1 << 63) < memory['available_bytes'] < (1 << 63)
         and type(memory['minimum_available_bytes']) is int
         and memory['minimum_available_bytes'] == config['minimum_available_bytes']
         and type(memory['measurement_valid']) is bool and type(memory['low_memory']) is bool
         and (not memory['measurement_valid'] or memory['low_memory']
              or memory['available_bytes'] < memory['minimum_available_bytes']),
         'original memory sample does not establish the unchanged admission rejection')
    for key in ('source','kernel_status'):
        need(type(memory[key]) is str and 0 < len(memory[key]) <= 1024 and '\x00' not in memory[key],
             'bounded original memory observation: '+key)
    started=integer(request['started_elapsed_ms'],'Start elapsed')
    decided=integer(outcome['decided_elapsed_ms'],'decision elapsed')
    integer(request['started_wall_ms'],'Start wall',1)
    integer(outcome['decided_wall_ms'],'decision wall',1)
    before,now=expected['phone_elapsed'],current['phone_elapsed']
    for value in (before,now):
        need(type(value) is dict and type(value.get('lower_ms')) is int and type(value.get('upper_ms')) is int
             and 0 <= value['lower_ms'] < value['upper_ms'] and value['upper_ms']-value['lower_ms'] <= 1000,
             'bounded phone elapsed observation required')
    need(before['lower_ms'] <= started <= decided < now['upper_ms']
         and decided-started <= 15000 and now['lower_ms']-decided <= MAX_AGE_MS
         and now['lower_ms'] >= before['lower_ms'], 'decision predates Start, is stale, or clock regressed')
    process=current.get('app_process')
    need(process == expected['app_process'] and process.get('uid') == UID
         and process.get('pid') == binding['app_pid'] and process.get('cmdline') == PKG
         and type(process.get('start_ticks')) is int and process['start_ticks'] > 0,
         'actual App PID/UID/start identity changed')
    frozen={'schema':PROTOCOL+'.bound-record','attempt_id':attempt_id,
        'request_sha256':digest(request_raw),'outcome_sha256':digest(outcome_raw),
        'runtime_generation':binding['runtime_generation_id'],'process_instance':binding['process_instance'],
        'app_process':process,'instruction_sha256':state['instruction_sha256'],
        'session_id':state['session_id'],'generation':state['generation'],'display_id':state['display_id']}
    previous=state.get('start_refusal_binding')
    need(previous is None or previous == frozen, 'accepted original attempt was replaced')
    return outcome,frozen


def validate_note_syntax(request_raw, outcome_raw, expected, state, current, attempt_id):
    """Pure validation; current must come from the driver's read-only adapter."""
    need(type(PRODUCT_VERSION) is int and PRODUCT_VERSION >= NOTE_SYNTAX_FIRST_PRODUCT_VERSION,
         'new Note rejection domain requires a normally bound successor product')
    _binding(expected, state, negative=True)
    identifier(attempt_id, ATTEMPT, 'new attempt')
    need(attempt_id not in expected['preexisting_attempts'], 'historical attempt cannot close a new Start')
    request, outcome = decode(request_raw,32768), decode(outcome_raw,MAX_RECORD)
    need(set(request) == REQUEST_FIELDS and set(outcome) == NOTE_SYNTAX_DECISION_FIELDS, 'exact producer fields required')
    need(request['schema'] == PRODUCER_SCHEMA and outcome['schema'] == PRODUCER_SCHEMA + '.decision'
         and request['attempt_id'] == outcome['attempt_id'] == attempt_id
         and outcome['request_sha256'] == digest(request_raw) and outcome['request'] == request,
         'original request/decision binding differs')
    need(request['instruction_present'] is True and request['instruction_sha256'] == state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created','input_authority','cleanup_authority')),
         'request instruction or no-authority assertions differ')
    need(outcome['outcome'] == 'REJECTED_BEFORE_HANDOFF' and outcome['stage'] == 'SESSION_ADMISSION_CHECKS'
         and outcome['publication_semantics'] == 'write_ahead_decision_not_caller_acknowledgement'
         and outcome['admitted_task_id'] is None and all(outcome[k] is False for k in FALSE_DECISION_FIELDS)
         and _note_syntax_domain(outcome),
         'exact original Note syntax rejection before handoff required')
    need(type(outcome['reason']) is str and 0 < len(outcome['reason']) <= 2048
         and '\x00' not in outcome['reason'], 'bounded original refusal reason required')
    binding = request['binding']
    need(type(binding) is dict and set(binding) == BINDING_FIELDS, 'complete producer binding observations required')
    need(binding['source'] == 'user_button' and binding['package'] == PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == PRODUCT_VERSION
         and binding['version_name'] == PRODUCT_NAME,
         'producer App/install/source identity differs')
    integer(binding['last_update_time'],'installation update',1)
    integer(binding['boot_count'],'observed boot count')
    identifier(binding['process_instance'],UUID,'producer process instance')
    identifier(binding['runtime_generation_id'],ATTEMPT,'immutable runtime generation')
    selection=expected['selection']
    need(type(selection['automatic']) is bool and binding['selection_mode'] == ('automatic' if selection['automatic'] else 'selected')
         and (selection['automatic'] or binding['selected_target_sha256'] == selection['target_sha256'])
         and binding['budget_saved'] is True and binding['budget_id'] == selection['budget']['budget_id'],
         'producer target mode, installation or task budget differs')
    if selection['automatic'] and binding['selected_target_sha256'] is not None:
        identifier(binding['selected_target_sha256'],'[0-9a-f]{64}','non-authoritative saved automatic selection')
    require_controller_observation(binding, expected, state)


    need(binding['configuration_source_known'] is True and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes']
         and binding['configuration_sha256'] == expected['runtime_source_sha256']
         and current.get('runtime_source_sha256') == expected['runtime_source_sha256']
         and current.get('runtime') == expected['runtime'], 'runtime source/configuration changed')
    config=binding['runtime_configuration'];runtime=expected['runtime']
    require_hcsn_configuration(config,runtime)
    started=integer(request['started_elapsed_ms'],'Start elapsed')
    decided=integer(outcome['decided_elapsed_ms'],'decision elapsed')
    integer(request['started_wall_ms'],'Start wall',1)
    integer(outcome['decided_wall_ms'],'decision wall',1)
    before,now=expected['phone_elapsed'],current['phone_elapsed']
    for value in (before,now):
        need(type(value) is dict and type(value.get('lower_ms')) is int and type(value.get('upper_ms')) is int
             and 0 <= value['lower_ms'] < value['upper_ms'] and value['upper_ms']-value['lower_ms'] <= 1000,
             'bounded phone elapsed observation required')
    need(before['lower_ms'] <= started <= decided < now['upper_ms']
         and decided-started <= 15000 and now['lower_ms']-decided <= MAX_AGE_MS
         and now['lower_ms'] >= before['lower_ms'], 'decision predates Start, is stale, or clock regressed')
    process=current.get('app_process')
    need(process == expected['app_process'] and process.get('uid') == UID
         and process.get('pid') == binding['app_pid'] and process.get('cmdline') == PKG
         and type(process.get('start_ticks')) is int and process['start_ticks'] > 0,
         'actual App PID/UID/start identity changed')
    frozen={'schema':NOTE_SYNTAX_PROTOCOL+'.bound-record','attempt_id':attempt_id,
        'request_sha256':digest(request_raw),'outcome_sha256':digest(outcome_raw),
        'runtime_generation':binding['runtime_generation_id'],'process_instance':binding['process_instance'],
        'app_process':process,'instruction_sha256':state['instruction_sha256'],
        'session_id':state['session_id'],'generation':state['generation'],'display_id':state['display_id']}
    frozen.update(producer_version_code=PRODUCT_VERSION,producer_version_name=PRODUCT_NAME,
        apk_sha256=state['apk_sha256'],refusal_domain='NOTE_OWNER_SYNTAX')
    previous=state.get('start_refusal_binding')
    need(previous is None or previous == frozen, 'accepted original attempt was replaced')
    return outcome,frozen

def validate_hcsn_ui_model(request_raw, outcome_raw, expected, state, current, attempt_id):
    """Pure validation; current must come from the driver's read-only adapter."""
    need(type(PRODUCT_VERSION) is int and PRODUCT_VERSION >= HCSN_UI_MODEL_FIRST_PRODUCT_VERSION,
         'HCSN UI rejection requires its exactly bound product')
    _binding(expected, state, negative=True)
    identifier(attempt_id, ATTEMPT, 'new attempt')
    need(attempt_id not in expected['preexisting_attempts'], 'historical attempt cannot close a new Start')
    request, outcome = decode(request_raw,32768), decode(outcome_raw,MAX_RECORD)
    need(set(request) == REQUEST_FIELDS and set(outcome) == HCSN_UI_MODEL_DECISION_FIELDS, 'exact producer fields required')
    need(request['schema'] == PRODUCER_SCHEMA and outcome['schema'] == PRODUCER_SCHEMA + '.decision'
         and request['attempt_id'] == outcome['attempt_id'] == attempt_id
         and outcome['request_sha256'] == digest(request_raw) and outcome['request'] == request,
         'original request/decision binding differs')
    need(request['instruction_present'] is True and request['instruction_sha256'] == state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created','input_authority','cleanup_authority')),
         'request instruction or no-authority assertions differ')
    need(outcome['outcome'] == 'REJECTED_BEFORE_HANDOFF' and outcome['stage'] == 'UI_PREPARATION'
         and outcome['publication_semantics'] == 'write_ahead_decision_not_caller_acknowledgement'
         and outcome['admitted_task_id'] is None and all(outcome[k] is False for k in FALSE_DECISION_FIELDS)
         and _hcsn_ui_model_domain(outcome),
         'exact HCSN legacy file-path rejection before handoff required')
    need(type(outcome['reason']) is str and 0 < len(outcome['reason']) <= 2048
         and '\x00' not in outcome['reason'], 'bounded original refusal reason required')
    binding = request['binding']
    need(type(binding) is dict and set(binding) == BINDING_FIELDS, 'complete producer binding observations required')
    need(binding['source'] == 'user_button' and binding['package'] == PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == PRODUCT_VERSION
         and binding['version_name'] == PRODUCT_NAME,
         'producer App/install/source identity differs')
    integer(binding['last_update_time'],'installation update',1)
    integer(binding['boot_count'],'observed boot count')
    identifier(binding['process_instance'],UUID,'producer process instance')
    identifier(binding['runtime_generation_id'],ATTEMPT,'immutable runtime generation')
    selection=expected['selection']
    need(type(selection['automatic']) is bool and binding['selection_mode'] == ('automatic' if selection['automatic'] else 'selected')
         and (selection['automatic'] or binding['selected_target_sha256'] == selection['target_sha256'])
         and binding['budget_saved'] is True and binding['budget_id'] == selection['budget']['budget_id'],
         'producer target mode, installation or task budget differs')
    if selection['automatic'] and binding['selected_target_sha256'] is not None:
        identifier(binding['selected_target_sha256'],'[0-9a-f]{64}','non-authoritative saved automatic selection')
    require_controller_observation(binding, expected, state)


    need(binding['configuration_source_known'] is True and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes']
         and binding['configuration_sha256'] == expected['runtime_source_sha256']
         and current.get('runtime_source_sha256') == expected['runtime_source_sha256']
         and current.get('runtime') == expected['runtime'], 'runtime source/configuration changed')
    config=binding['runtime_configuration'];runtime=expected['runtime']
    require_hcsn_configuration(config,runtime)
    started=integer(request['started_elapsed_ms'],'Start elapsed')
    decided=integer(outcome['decided_elapsed_ms'],'decision elapsed')
    integer(request['started_wall_ms'],'Start wall',1)
    integer(outcome['decided_wall_ms'],'decision wall',1)
    before,now=expected['phone_elapsed'],current['phone_elapsed']
    for value in (before,now):
        need(type(value) is dict and type(value.get('lower_ms')) is int and type(value.get('upper_ms')) is int
             and 0 <= value['lower_ms'] < value['upper_ms'] and value['upper_ms']-value['lower_ms'] <= 1000,
             'bounded phone elapsed observation required')
    need(before['lower_ms'] <= started <= decided < now['upper_ms']
         and decided-started <= 15000 and now['lower_ms']-decided <= MAX_AGE_MS
         and now['lower_ms'] >= before['lower_ms'], 'decision predates Start, is stale, or clock regressed')
    process=current.get('app_process')
    need(process == expected['app_process'] and process.get('uid') == UID
         and process.get('pid') == binding['app_pid'] and process.get('cmdline') == PKG
         and type(process.get('start_ticks')) is int and process['start_ticks'] > 0,
         'actual App PID/UID/start identity changed')
    frozen={'schema':HCSN_UI_MODEL_PROTOCOL+'.bound-record','attempt_id':attempt_id,
        'request_sha256':digest(request_raw),'outcome_sha256':digest(outcome_raw),
        'runtime_generation':binding['runtime_generation_id'],'process_instance':binding['process_instance'],
        'app_process':process,'instruction_sha256':state['instruction_sha256'],
        'session_id':state['session_id'],'generation':state['generation'],'display_id':state['display_id']}
    frozen.update(producer_version_code=PRODUCT_VERSION,producer_version_name=PRODUCT_NAME,
        apk_sha256=state['apk_sha256'],refusal_domain='HCSN_UI_MODEL_FILE_MISSING',embedded_asset_integrity_claimed=False)
    previous=state.get('start_refusal_binding')
    need(previous is None or previous == frozen, 'accepted original attempt was replaced')
    return outcome,frozen


def release_note_syntax_admission(observation,state,now):
    value=observation.get('start_refusal')
    need(type(value) is dict and value.get('schema') == NOTE_SYNTAX_PROTOCOL+'.observation'
         and value.get('validated') is True and value.get('current_fixed_markers_absent') is True
         and value.get('current_app_process_rechecked') is True and value.get('current_owned_workers_absent') is True
         and value.get('original_handoff_absent') is True and type(value.get('binding')) is dict
         and value['binding'].get('schema') == NOTE_SYNTAX_PROTOCOL+'.bound-record'
         and value['binding'] == state.get('start_refusal_binding')
         and value.get('business_task_created') is False
         and value.get('cleanup_authorized') is False and value.get('input_authorized') is False,
         'fresh complete original pre-Run rejection observation required')
    need(type(PRODUCT_VERSION) is int and PRODUCT_VERSION >= NOTE_SYNTAX_FIRST_PRODUCT_VERSION
         and type(state.get('version_code')) is int and state['version_code'] == PRODUCT_VERSION
         and state.get('version_name') == PRODUCT_NAME
         and value['binding'].get('producer_version_code') == PRODUCT_VERSION
         and value['binding'].get('producer_version_name') == PRODUCT_NAME
         and value['binding'].get('apk_sha256') == state.get('apk_sha256')
         and value['binding'].get('refusal_domain') == 'NOTE_OWNER_SYNTAX'
         and value.get('reason') == NOTE_SYNTAX_REASON
         and value.get('error_class') == 'java.lang.IllegalArgumentException'
         and value.get('refusal_stage') == 'SESSION_ADMISSION_CHECKS'
         and value.get('outer_ui_release_only') is True
         and value.get('start_permission_restored') is False
         and value.get('automatic_retry_authorized') is False,
         'exact successor Note rejection domain; no Start or App cleanup authority')
    at=value.get('observed_host_monotonic')
    need(type(at) in (int,float) and math.isfinite(at) and type(now) in (int,float)
         and math.isfinite(now) and 0 <= at <= now < at+15, 'rejection cleanup observation is stale')
    need(state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('general_start_observed') in (None,False) and state.get('business_start_observed') is False,
         'business task evidence conflicts with rejection')
    return value

def release_hcsn_ui_model_admission(observation,state,now):
    value=observation.get('start_refusal')
    need(type(value) is dict and value.get('schema') == HCSN_UI_MODEL_PROTOCOL+'.observation'
         and value.get('validated') is True and value.get('current_fixed_markers_absent') is True
         and value.get('current_app_process_rechecked') is True and value.get('current_owned_workers_absent') is True
         and value.get('original_handoff_absent') is True and type(value.get('binding')) is dict
         and value['binding'].get('schema') == HCSN_UI_MODEL_PROTOCOL+'.bound-record'
         and value['binding'] == state.get('start_refusal_binding')
         and value.get('business_task_created') is False
         and value.get('cleanup_authorized') is False and value.get('input_authorized') is False,
         'fresh complete original pre-Run rejection observation required')
    need(type(PRODUCT_VERSION) is int and PRODUCT_VERSION >= HCSN_UI_MODEL_FIRST_PRODUCT_VERSION
         and type(state.get('version_code')) is int and state['version_code'] == PRODUCT_VERSION
         and state.get('version_name') == PRODUCT_NAME
         and value['binding'].get('producer_version_code') == PRODUCT_VERSION
         and value['binding'].get('producer_version_name') == PRODUCT_NAME
         and value['binding'].get('apk_sha256') == state.get('apk_sha256')
         and value['binding'].get('refusal_domain') == 'HCSN_UI_MODEL_FILE_MISSING'
         and value.get('reason') == HCSN_UI_MODEL_REASON
         and value.get('error_class') == 'java.lang.IllegalStateException'
         and value.get('refusal_stage') == 'UI_PREPARATION'
         and value['binding'].get('embedded_asset_integrity_claimed') is False
         and value.get('outer_ui_release_only') is True
         and value.get('start_permission_restored') is False
         and value.get('automatic_retry_authorized') is False,
         'exact HCSN UI pre-handoff rejection; no Start or App cleanup authority')
    at=value.get('observed_host_monotonic')
    need(type(at) in (int,float) and math.isfinite(at) and type(now) in (int,float)
         and math.isfinite(now) and 0 <= at <= now < at+15, 'rejection cleanup observation is stale')
    need(state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('general_start_observed') in (None,False) and state.get('business_start_observed') is False,
         'business task evidence conflicts with rejection')
    return value


def release_admission(observation,state,now):
    value=observation.get('start_refusal')
    if type(value) is dict and value.get('schema') == HCSN_UI_MODEL_PROTOCOL+'.observation':
        return release_hcsn_ui_model_admission(observation,state,now)
    if type(value) is dict and value.get('schema') == PRE_ADMISSION_FAILURE_PROTOCOL+'.observation':
        return release_pre_admission_failure(observation,state,now)
    if type(value) is dict and value.get('schema') == NOTE_SYNTAX_PROTOCOL+'.observation':
        return release_note_syntax_admission(observation,state,now)
    need(type(value) is dict and value.get('schema') == PROTOCOL+'.observation'
         and value.get('validated') is True and value.get('current_fixed_markers_absent') is True
         and value.get('current_app_process_rechecked') is True and value.get('current_owned_workers_absent') is True
         and value.get('original_handoff_absent') is True and type(value.get('binding')) is dict
         and value['binding'].get('schema') == PROTOCOL+'.bound-record'
         and value['binding'] == state.get('start_refusal_binding')
         and value.get('business_task_created') is False
         and value.get('cleanup_authorized') is False and value.get('input_authorized') is False,
         'fresh complete original pre-Run rejection observation required')
    at=value.get('observed_host_monotonic')
    need(type(at) in (int,float) and math.isfinite(at) and type(now) in (int,float)
         and math.isfinite(now) and 0 <= at <= now < at+15, 'rejection cleanup observation is stale')
    need(state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('general_start_observed') in (None,False) and state.get('business_start_observed') is False,
         'business task evidence conflicts with rejection')
    return value

MODEL_PINS = {'bonsai2-9b-q2_0': {'expected_model_sha256': '1f884aa56aacd2bbbb2e4b7abaead2b1102b74a9c75a23fc33dab916813a384d', 'minimum_available_bytes': 6442450944, 'model_bytes': 2556640128, 'runtime_admission_available': True}, 'gemma4-e2b-qat-q4_0': {'expected_model_sha256': 'fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634', 'minimum_available_bytes': 5368709120, 'model_bytes': 3349516256, 'runtime_admission_available': True}, 'gemma4-e2b-qat-q4_0-vl': {'expected_model_sha256': 'fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634', 'minimum_available_bytes': 6442450944, 'model_bytes': 3349516256, 'runtime_admission_available': True}, 'gemma4-e4b-qat-q4_0': {'expected_model_sha256': '676c35070db6dbe52f93e9c864ee0fba4eddea94b9c875d9cb10daff453fbaee', 'minimum_available_bytes': 7516192768, 'model_bytes': 5154941280, 'runtime_admission_available': True}, 'gui-owl-1.5-2b-instruct-i1-q4_0-q8-projector': {'expected_model_sha256': '8562873885a8e90ac4541340f2ceb8b95407fa223741cac63afa9c0934b39c3a', 'minimum_available_bytes': 4831838208, 'model_bytes': 1056784160, 'runtime_admission_available': True}, 'gui-owl-1.5-4b-instruct-i1-q4_0': {'expected_model_sha256': 'c71f372d2e2b71f173622f1966ac6a1bc60da1c2dbdd6d92534ab6f83724b8df', 'minimum_available_bytes': 6442450944, 'model_bytes': 2375774624, 'runtime_admission_available': True}, 'lfm2.5-8b-a1b-q4_0': {'expected_model_sha256': '48ed1465d761311b2fd57b7fb46cf969a20b3a8281945b04e10f52bd1609e715', 'minimum_available_bytes': 7516192768, 'model_bytes': 4844678368, 'runtime_admission_available': True}, 'lfm3-1.7b-qad-q4_0': {'expected_model_sha256': '43a7d09a0e9cba91b63eb7052488b9564569bddfd65754d2e426465e572a7452', 'minimum_available_bytes': 3221225472, 'model_bytes': 1049615680, 'runtime_admission_available': True}, 'lfm3-vl-2b-qad-q4_0': {'expected_model_sha256': '621c455376cb96a20891697deb9975c6fb47dd5ea98ed3ad1f3b7e8f24f0b1e6', 'minimum_available_bytes': 4294967296, 'model_bytes': 1049615648, 'runtime_admission_available': True}, 'minicpm47-35b-a3b-mobi047': {'expected_model_sha256': 'a1e700ae07b0d46ccf06b3fc65da503ef3adaeaa149b741a3da04fb48d8f2f83', 'minimum_available_bytes': 5368709120, 'model_bytes': 1662732800, 'runtime_admission_available': True}, 'minicpm5-2b-q4_k_m': {'expected_model_sha256': 'ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd', 'minimum_available_bytes': 3221225472, 'model_bytes': 1561318368, 'runtime_admission_available': True}, 'nanbeige4.2-3b-q4_k_m': {'expected_model_sha256': 'b92d2e35c9876b0c4bc671996360204f4149d0546c23d5954d5eb3b106c81f24', 'minimum_available_bytes': 6442450944, 'model_bytes': 2684023968, 'runtime_admission_available': True}, 'nemotron-3.5-bolt-e4b-q4_k_m': {'expected_model_sha256': 'c8af2b8aea10a690a1d9491db744a9446660173cb38fc489612b556615a69612', 'minimum_available_bytes': 8589934592, 'model_bytes': 6180446208, 'runtime_admission_available': True}, 'orvena-4b-q4_k_m': {'expected_model_sha256': 'c5d6df6e9a0828fa3068dfc6f6ca2ff6c4d950adc7e60e4b7202ece61595aa57', 'minimum_available_bytes': 5368709120, 'model_bytes': 2783447904, 'runtime_admission_available': True}, 'qwen3.5-4b-fraqtl-q4_0-v2': {'expected_model_sha256': 'b1f0dd85921d06f8e2a908ba6d1d65e1644ba3e06701812fb2bc3279e5fcaa67', 'minimum_available_bytes': 5368709120, 'model_bytes': 2583180384, 'runtime_admission_available': True}, 'qwen3.5-4b-q4_0': {'expected_model_sha256': '298fcb5fe7a77ccc79745ae24751560c5ac56874caff4bb39b1f2055bd72b8bb', 'minimum_available_bytes': 5368709120, 'model_bytes': 2583221408, 'runtime_admission_available': True}, 'qwen3.5-9b-q4_0': {'expected_model_sha256': '17670346b4260ddcb0173965145155885024f3c9a4a24389a3370751edbcde24', 'minimum_available_bytes': 8589934592, 'model_bytes': 5379417312, 'runtime_admission_available': True}, 'qwen4-35b-a3b-q3k-compact-v2-mobi054': {'expected_model_sha256': '944068e329925dd0464acd5de9926478df389358bfff83e3fdce5c323bca1984', 'minimum_available_bytes': 8421225472, 'model_bytes': 13408242336, 'runtime_admission_available': True}, 'sico-gui-2b-q4_k_m': {'expected_model_sha256': '17c2f3b6e21f91e6ed774569f4fafff2da89bd42ac83e405afb3d276b04cd5cc', 'minimum_available_bytes': 4831838208, 'model_bytes': 1286904448, 'runtime_admission_available': True}, 'sico-gui-4b-q4_0': {'expected_model_sha256': '5038943f1ac81f928b3a99428bff791c9549200ff920a20d4bd98b93cb67cdc4', 'minimum_available_bytes': 6442450944, 'model_bytes': 2634336864, 'runtime_admission_available': True}, 'spark-x2.6-4b-q4_k_m': {'expected_model_sha256': '91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9', 'minimum_available_bytes': 5368709120, 'model_bytes': 3543441312, 'runtime_admission_available': True}}

# Closed LiteRT configurations from ModelProfile and LocalRuntimeConfig.
# Admission identity only; this table grants no model or business qualification.
MODEL_PINS.update({
    'gemma4-e2b-litert021-gpu-text': {
        'expected_model_sha256': '3bbd6af6e175fec302cf1a0ebbbf13a0dd15a446215e20abec980042d9f27415',
        'minimum_available_bytes': 3758096384, 'model_bytes': 2481831936,
        'runtime_admission_available': True,
        'configuration': {'compute': 'gpu', 'context_tokens': 4096, 'threads': 4}},
    'gemma4-e2b-litert021-gpu-text-2k': {
        'expected_model_sha256': '3bbd6af6e175fec302cf1a0ebbbf13a0dd15a446215e20abec980042d9f27415',
        'minimum_available_bytes': 3489660928, 'model_bytes': 2481831936,
        'runtime_admission_available': True,
        'configuration': {'compute': 'gpu', 'context_tokens': 2048, 'threads': 4}},
})


# Fixed Mini5 profile metadata; all existing admission and benchmark-marker gates are retained.
MODEL_PINS.update({
    'minicpm5-moe15b-q3k-compact-r1': {
        'expected_model_sha256': 'e92a5cdc9b483e4e1d87225f6facbacb1c66822973acdfd1c6a966d4dd6970be',
        'minimum_available_bytes': 6979321856, 'model_bytes': 986587680,
        'runtime_admission_available': True,
        'configuration': {'compute': 'npu', 'context_tokens': 8192, 'threads': 4}},
})


def _private_script(phone,script,label,optional=False):
    phone.scripts.add(script)
    rc,raw=phone.command(['run-as',PKG,'sh','-c',script],label,
                         allowed=(0,40) if optional else (0,))
    return None if rc==40 else raw

def _parents(attempt_id=None):
    paths=['files',BASE]
    if attempt_id is not None:
        identifier(attempt_id,ATTEMPT,'private attempt directory')
        paths.append(BASE+'/'+attempt_id)
    parts=[]
    for path in paths:
        q=shlex.quote(path)
        parts.append('[ -d '+q+' ] && [ ! -L '+q+' ] && [ "$(stat -c %u '+q+')" = '+str(UID)+' ] || exit 41')
        if path!='files':
            parts.append('[ "$(stat -c %a '+q+')" = 700 ] || exit 42')
    return '; '.join(parts)

def _inventory_script():
    """Read only: fixed parents, canonical names, batched stat, explicit EOF."""
    q=shlex.quote(BASE)
    form="%d|%i|%u|%g|%a|%h|%s|%Y|%Z|%f"
    stat_files="stat -c "+shlex.quote(form)+" files"
    stat_base="stat -c "+shlex.quote(form)+" "+q
    return '; '.join([
        'LC_ALL=C; export LC_ALL',
        '[ -d files ] && [ ! -L files ] && [ "$(stat -c %u files)" = '+str(UID)+' ] || exit 41',
        'hepta_files_before=$('+stat_files+') || exit 41',
        'if [ ! -e '+q+' ] && [ ! -L '+q+' ]; then '
            'hepta_files_after=$('+stat_files+') || exit 41; '
            '[ ! -e '+q+' ] && [ ! -L '+q+' ] || exit 45; '
            'printf "hepta-start-history-v2|absent|0\\nroot-before|files|%s\\nroot-after|files|%s\\ncomplete|0\\n" '
            '"$hepta_files_before" "$hepta_files_after"; exit 0; fi',
        _parents(),
        'hepta_base_before=$('+stat_base+') || exit 41',
        'for hepta_hidden in '+q+'/.[!.]* '+q+'/..?*; do '
            '[ ! -e "$hepta_hidden" ] && [ ! -L "$hepta_hidden" ] || exit 43; done',
        'set -- '+q+'/*; if [ "$#" -eq 1 ] && [ ! -e "$1" ] && [ ! -L "$1" ]; then set --; fi',
        'hepta_count=$#; [ "$hepta_count" -le '+str(MAX_HISTORY_ENTRIES)+' ] || exit 44',
        'for hepta_item in "$@"; do '
            '[ -d "$hepta_item" ] && [ ! -L "$hepta_item" ] || exit 43; '
            'hepta_id=${hepta_item##*/}; [ "${#hepta_id}" -eq 32 ] || exit 43; '
            'case "$hepta_id" in *[!0-9a-f]*) exit 43;; esac; done',
        'printf "hepta-start-history-v2|present|%s\\nroot-before|files|%s\\nroot-before|'+BASE+'|%s\\n" '
            '"$hepta_count" "$hepta_files_before" "$hepta_base_before"',
        'if [ "$hepta_count" -gt 0 ]; then stat -c '+shlex.quote('entry|%n|'+form)+' "$@" || exit 43; fi',
        'hepta_base_after=$('+stat_base+') || exit 41',
        'hepta_files_after=$('+stat_files+') || exit 41',
        'printf "root-after|'+BASE+'|%s\\nroot-after|files|%s\\ncomplete|%s\\n" '
            '"$hepta_base_after" "$hepta_files_after" "$hepta_count"'
    ])

def _inventory_stat(parts,private_directory):
    need(len(parts)==10, 'complete history stat fields required')
    for value in parts[:4]+parts[5:9]:
        need(re.fullmatch(r'(?:0|[1-9][0-9]{0,19})',value) is not None
             and int(value)<(1<<64), 'canonical bounded history stat integer required')
    need(re.fullmatch(r'[0-7]{3,4}',parts[4]) is not None
         and re.fullmatch(r'[0-9a-f]{1,8}',parts[9]) is not None,
         'canonical history directory mode required')
    mode=int(parts[9],16)
    need(mode&0xf000==0x4000 and int(parts[4],8)==mode&0xfff
         and int(parts[2])==UID and int(parts[1])>0 and int(parts[5])>0,
         'history directory owner/type/identity differs')
    need(not private_directory or parts[4]=='700', 'private history directory mode differs')
    return tuple(parts)

def _parse_inventory(raw):
    need(type(raw) is bytes and 0<len(raw)<=MAX_HISTORY_PACKET_BYTES
         and raw.endswith(b'\n') and b'\x00' not in raw, 'complete bounded history packet required')
    lines=raw.decode('ascii','strict').splitlines()
    need(all(0<len(line)<=384 for line in lines), 'bounded nonempty history packet rows required')
    head=lines[0].split('|')
    need(len(head)==3 and head[0]=='hepta-start-history-v2'
         and head[1] in ('absent','present')
         and re.fullmatch(r'(?:0|[1-9][0-9]{0,3})',head[2]) is not None,
         'complete history packet header required')
    count=int(head[2]);status=head[1]
    need(count<=MAX_HISTORY_ENTRIES and (status=='present' or count==0), 'history entry limit or absence differs')
    need(len(lines)==count+(6 if status=='present' else 4)
         and lines[-1]=='complete|'+str(count), 'history packet incomplete/count/footer differs')
    def row(line,kind,path,private):
        fields=line.split('|')
        need(len(fields)==12 and fields[:2]==[kind,path], 'history row kind/path differs')
        return _inventory_stat(fields[2:],private)
    files_before=row(lines[1],'root-before','files',False)
    files_after=row(lines[-2],'root-after','files',False)
    files_identity=files_before[:5]+files_before[9:]
    need(files_identity==files_after[:5]+files_after[9:], 'history files parent identity changed during complete read')
    base_before=None
    ids=[];identities=set();entries=[]
    if status=='present':
        base_before=row(lines[2],'root-before',BASE,True)
        base_after=row(lines[-3],'root-after',BASE,True)
        need(base_before==base_after and base_before[:2]!=files_before[:2],
             'history parent changed or aliases its files parent')
        for line in lines[3:3+count]:
            fields=line.split('|')
            need(len(fields)==12 and fields[0]=='entry' and fields[1].startswith(BASE+'/'),
                 'complete history entry row required')
            item=identifier(fields[1][len(BASE)+1:],ATTEMPT,'history attempt directory')
            value=_inventory_stat(fields[2:],True)
            need(value[:2] not in identities, 'duplicate/aliased history directory identity')
            identities.add(value[:2]);ids.append(item);entries.append((item,value))
        need(ids==sorted(set(ids)), 'complete ordered unique history directory names required')
    return status,ids,entries,(files_identity,base_before)

def _inventory_reference(ref,api,expected_ids,parent,outer_started):
    """Recheck already captured HOST evidence; never perform a phone read."""
    proof=decode(api.read_reference(ref),65536,allow_float=True)
    need(set(proof)==HISTORY_PROOF_FIELDS and proof['schema']==HISTORY_SCHEMA
         and proof['complete'] is True and proof['same_complete_history_identity'] is True
         and all(proof[k] is False for k in ('atomic_snapshot_claimed','input_authorized','cleanup_authorized','automatic_retry')),
         'exact no-authority complete history proof required')
    path=Path(ref['path']);suffix='-attempt-inventory-proof.json'
    need(path.parent==parent and path.name.endswith(suffix), 'history proof is outside original baseline directory')
    label=path.name[:-len(suffix)]
    need(re.fullmatch(r'[a-zA-Z0-9-]{1,120}',label) is not None, 'canonical history proof label required')
    refs=proof['reads']
    need(type(refs) is list and len(refs)==2, 'exactly two complete history reads required')
    raws=[];parsed=[]
    for index,item in enumerate(refs,1):
        need(type(item) is dict and item.get('path')==str(parent/(label+'-inventory-pass-'+str(index)+'.txt')),
             'original whole history packet reference differs')
        raw=api.read_reference(item);parsed.append(_parse_inventory(raw));raws.append(raw)
    need(parsed[0]==parsed[1], 'complete history identities/metadata disagree')
    status,ids,_,_=parsed[0]
    need(type(expected_ids) is list and ids==expected_ids and proof['status']==status
         and type(proof['entry_count']) is int and proof['entry_count']==len(ids)
         and type(proof['packet_bytes_total']) is int and proof['packet_bytes_total']==sum(map(len,raws))
         and proof['packet_bytes_total']<=2*MAX_HISTORY_PACKET_BYTES,
         'history proof does not bind complete original IDs/bytes')
    canonical=(status+'\n'+''.join(item+'\n' for item in ids)).encode('ascii')
    canonical_ref=proof['canonical']
    need(type(canonical_ref) is dict and canonical_ref.get('path')==str(parent/(label+'-attempt-inventory.txt'))
         and api.read_reference(canonical_ref)==canonical, 'canonical history differs from complete packets')
    times=[proof[k] for k in ('started_host_monotonic','finished_host_monotonic','deadline_host_monotonic')]
    need(all(type(t) in (int,float) and math.isfinite(t) for t in times)
         and type(outer_started) in (int,float) and math.isfinite(outer_started)
         and 0<=outer_started<=times[0]<=times[1]<times[2]
         and times[2]==min(times[0]+MAX_HISTORY_SECONDS,outer_started+900.0)
         and proof['max_entries']==MAX_HISTORY_ENTRIES
         and proof['max_packet_bytes']==MAX_HISTORY_PACKET_BYTES
         and proof['max_total_seconds']==MAX_HISTORY_SECONDS,
         'complete history proof exceeded its unchanged outer/time bounds')
    return proof

def _inventory(phone,out,label,api):
    need(re.fullmatch(r'[a-zA-Z0-9-]{1,120}',label) is not None, 'canonical complete history label required')
    started=api.monotonic();outer=phone.state.get('host_started_monotonic')
    need(type(started) in (int,float) and math.isfinite(started)
         and type(outer) in (int,float) and math.isfinite(outer)
         and 0<=outer<=started<outer+900.0, 'original outer history observation deadline expired')
    deadline=min(started+MAX_HISTORY_SECONDS,outer+900.0)
    script=_inventory_script();phone.scripts.add(script)
    reads=[];raws=[];parsed=[];last=started
    for index in (1,2):
        now=api.monotonic()
        need(last<=now<deadline, 'complete history clock regressed or total deadline expired')
        _,raw=phone.command(['run-as',PKG,'sh','-c',script],label+'-inventory-pass-'+str(index),
                            timeout=deadline-now,allowed=(0,))
        ended=api.monotonic()
        need(now<=ended<deadline, 'complete history read exceeded original total deadline')
        parsed.append(_parse_inventory(raw));raws.append(raw);last=ended
        path=out/(label+'-inventory-pass-'+str(index)+'.txt');api.put(path,raw);reads.append(api.reference(path))
    need(parsed[0]==parsed[1], 'complete history changed between required reads; no retry')
    status,ids,_,_=parsed[0]
    canonical=out/(label+'-attempt-inventory.txt')
    api.put(canonical,(status+'\n'+''.join(item+'\n' for item in ids)).encode('ascii'))
    finished=api.monotonic();need(last<=finished<deadline, 'complete history proof exceeded original deadline')
    proof={'schema':HISTORY_SCHEMA,'status':status,'entry_count':len(ids),'reads':reads,
        'canonical':api.reference(canonical),'packet_bytes_total':sum(map(len,raws)),
        'started_host_monotonic':started,'finished_host_monotonic':finished,'deadline_host_monotonic':deadline,
        'max_entries':MAX_HISTORY_ENTRIES,'max_packet_bytes':MAX_HISTORY_PACKET_BYTES,'max_total_seconds':MAX_HISTORY_SECONDS,
        'complete':True,'same_complete_history_identity':True,'atomic_snapshot_claimed':False,
        'input_authorized':False,'cleanup_authorized':False,'automatic_retry':False}
    path=out/(label+'-attempt-inventory-proof.json');api.put(path,api.encoded(proof))
    ref=api.reference(path);_inventory_reference(ref,api,ids,out,outer)
    need(finished<=api.monotonic()<deadline, 'complete history proof verification exceeded original deadline')
    return ids,ref

def _same_inventory(before_ref,after_ref,api):
    before=decode(api.read_reference(before_ref),65536,allow_float=True)
    after=decode(api.read_reference(after_ref),65536,allow_float=True)
    need(set(before)==HISTORY_PROOF_FIELDS and set(after)==HISTORY_PROOF_FIELDS
         and before['schema']==after['schema']==HISTORY_SCHEMA
         and _parse_inventory(api.read_reference(before['reads'][0]))==_parse_inventory(api.read_reference(after['reads'][0])),
         'complete Start history identity/metadata changed during verification')


def _metadata(phone,attempt_id,name,label):
    need(name in ('request.json','outcome.json','handoff.json'),'fixed producer filename required')
    path=BASE+'/'+identifier(attempt_id,ATTEMPT,'private attempt')+'/'+name;q=shlex.quote(path)
    script=(_parents(attempt_id)+'; if [ ! -e '+q+' ] && [ ! -L '+q+' ]; then exit 40; fi; '
            '[ -f '+q+' ] && [ ! -L '+q+' ] || exit 41; '
            "stat -c '%d|%i|%u|%g|%a|%h|%s|%Y|%Z' "+q)
    raw=_private_script(phone,script,label,optional=True)
    if raw is None:return None
    need(len(raw)<=512,'bounded private metadata required')
    values=raw.decode('ascii','strict').strip().split('|')
    need(len(values)==9 and all(re.fullmatch('[0-9]+',x) for x in values),'complete private stat required')
    fields=list(map(int,values))
    need(fields[2]==UID and values[4]=='600' and fields[5]==1,'producer file owner/mode/link count differs')
    return fields

def _file(phone,out,label,attempt_id,name,api,publish=True):
    before=_metadata(phone,attempt_id,name,label+'-stat-before')
    if before is None:return None,None
    maximum=32768 if name=='request.json' else MAX_RECORD
    need(0<before[6]<=maximum,'private producer file size outside bound')
    q=shlex.quote(BASE+'/'+attempt_id+'/'+name)
    script=_parents(attempt_id)+'; [ -f '+q+' ] && [ ! -L '+q+' ] || exit 41; head -c '+str(maximum+1)+' '+q
    raw=_private_script(phone,script,label+'-bytes')
    after=_metadata(phone,attempt_id,name,label+'-stat-after')
    need(before==after and len(raw)==before[6] and len(raw)<=maximum,'producer bytes/stat changed during read')
    ref={'private_name':name,'bytes':len(raw),'sha256':digest(raw),'stat':before}
    if publish:
        path=out/(label+'-'+name);api.put(path,raw);ref['evidence']=api.reference(path)
    return raw,ref


def _elapsed(phone,out,label,api):
    _,raw=phone.command(['cat','/proc/uptime'],label+'-elapsed')
    need(len(raw)<=128,'bounded elapsed read required')
    parts=raw.decode('ascii','strict').strip().split()
    need(len(parts)==2 and all(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',x) for x in parts),
         'complete kernel uptime required')
    whole,sep,fraction=parts[0].partition('.')
    lower=int(whole)*1000+int((fraction+'000')[:3])
    width=1000 if not sep else max(1,10**max(0,3-len(fraction)))
    path=out/(label+'-elapsed.txt');api.put(path,raw)
    return {'lower_ms':lower,'upper_ms':lower+width,'source':api.reference(path)}

def _process(phone,state,out,label,api,require_no_workers):
    _,raw=phone.command(['ps','-A','-o','UID,PID,PPID,ARGS'],label+'-processes')
    text=raw.decode('utf-8','strict')
    census=api.main_worker_census(text,state,require_owned_helper=False)
    rows=[]
    for line in text.splitlines()[1:]:
        if not line.strip():continue
        a=line.split(None,3)
        need(len(a)==4 and all(x.isdigit() for x in a[:3]),'complete process identity row required')
        rows.append({'uid':int(a[0]),'pid':int(a[1]),'ppid':int(a[2]),'cmdline':a[3]})
    own=[row for row in rows if row['uid']==UID]
    main=[row for row in own if row['cmdline']==PKG]
    need(len(main)==1,'exact Hepta main process unavailable or ambiguous')
    if require_no_workers:
        need(own==main and not census['busy'],'current App worker or native/broker process is not absent')
    value=dict(main[0]);pid=value['pid'];q=shlex.quote('/proc/'+str(pid)+'/stat')
    stat_raw=_private_script(phone,'head -c 8193 '+q,label+'-main-stat')
    need(0<len(stat_raw)<=8192,'bounded main process stat required')
    stat_text=stat_raw.decode('utf-8','strict').strip();close=stat_text.rfind(')')
    need(close>0 and stat_text.startswith(str(pid)+' ('),'same main PID stat required')
    fields=stat_text[close+1:].split()
    need(len(fields)>=20 and fields[0] not in ('Z','X','x')
         and fields[1].isdigit() and int(fields[1])==value['ppid']
         and fields[19].isdigit() and int(fields[19])>0,'live main process birth identity required')
    value['start_ticks']=int(fields[19])
    api.put(out/(label+'-processes.txt'),raw);api.put(out/(label+'-main-stat.txt'),stat_raw)
    api.put(out/(label+'-process-census.json'),api.encoded({'main':value,'census':census,
        'same_uid_worker_absence_required':require_no_workers}))
    return value

def capture_before_start(phone,state,out,settings,api):
    need(state.get('start_refusal_protocol')==PROTOCOL and state.get('selection_mode')=='general'
         and state.get('start_attempted') is False and not state.get('general_start_dispatch_attempted'),
         'capture belongs only to an original unconsumed General Start')
    need(state.get('version_code')==PRODUCT_VERSION and state.get('version_name')==PRODUCT_NAME,
         'candidate producer version is not bound')
    original=api.read_reference(settings['files']['runtime'])
    need(phone.private('files/model/runtime-config.json')==original,'runtime changed before Start baseline')
    process=_process(phone,state,out,'before-start-refusal',api,False)
    ids,inventory=_inventory(phone,out,'before-start-refusal',api)
    need(len(ids)<=MAX_PREEXISTING_ATTEMPTS, 'complete history has no reserved slot for one original Start')
    elapsed=_elapsed(phone,out,'before-start-refusal',api)
    value={name:state[name] for name in ('session_id','host_boot','phone_boot','apk_sha256','version_code',
        'version_name','instruction_sha256','generation','display_id')}
    value.update(schema=PROTOCOL+'.expectation',captured_before_start=True,app_process=process,
        controller_task=state['task'],display_unique_id=state['bound_display_readback']['display_unique_id'],
        display_name=state['bound_display_readback']['display_name'],runtime=settings['current_runtime'],
        runtime_source_sha256=digest(original),runtime_source_bytes=len(original),
        selection={'automatic':settings['general_automatic'],
            'target_sha256':None if settings['selected_entry'] is None else settings['selected_entry']['target_sha256'],
            'budget':settings['task_budget']},
        preexisting_attempts=ids,inventory=inventory,phone_elapsed=elapsed,
        captured_host_monotonic=api.monotonic(),session_path=str(out.parent))
    if state.get('controller_entry_mode') is not None:
        need(controller_component(state) == MAIN_COMPONENT, 'exact original Main mode required')
        value['controller_entry_mode'] = MAIN_VD_MODE
    path=out/'START-ATTEMPT-BASELINE.json';api.put(path,api.encoded(value))
    return api.reference(path)

def _expectation(state,out,api):
    ref=state.get('start_refusal_expectation')
    need(type(ref) is dict and type(ref.get('path')) is str,'original Start baseline reference required')
    path=Path(ref['path'])
    need(path.name=='START-ATTEMPT-BASELINE.json' and path.parent.parent==out.parent,
         'baseline belongs to another controller session')
    value=decode(api.read_reference(ref),MAX_START_BASELINE_BYTES,allow_float=True)
    need(value.get('session_path')==str(out.parent),'baseline session path changed')
    _binding(value,state)
    _inventory_reference(value['inventory'],api,value['preexisting_attempts'],path.parent,state['host_started_monotonic'])
    at=value.get('captured_host_monotonic');now=api.monotonic()
    need(type(at) in (int,float) and math.isfinite(at) and 0<=at<=now<at+MAX_AGE_MS/1000,
         'original Start baseline is stale')
    return value


def observe(phone,state,out,label,observation,api):
    if state.get('start_refusal_protocol')!=PROTOCOL or not state.get('general_start_dispatch_attempted'):
        return None
    business=(state.get('general_task_id') is not None or state.get('business_task_id') is not None
              or state.get('general_start_observed') is True or state.get('business_start_observed') is True)
    if business:
        need(state.get('start_refusal_binding') is None,'business task appeared after a bound rejection')
        return None
    expected=_expectation(state,out,api)
    ids,inventory=_inventory(phone,out,label+'-rejection-before',api)
    old=set(expected['preexisting_attempts'])
    need(old.issubset(ids),'original attempt history disappeared during this Start')
    new=[item for item in ids if item not in old]
    def pending(phase):
        need(state.get('start_refusal_binding') is None,'bound rejection evidence is now missing or contradictory')
        value={'schema':PROTOCOL+'.observation','validated':False,'observed_phase':phase,
            'business_result_claimed':False,'cleanup_authorized':False,'input_authorized':False,'inventory':inventory}
        api.put(out/(label+'-START-ATTEMPT-OBSERVATION.json'),api.encoded(value))
        return value
    if not new:return pending('NO_NEW_ATTEMPT_RECORD')
    need(len(new)==1,'multiple new Start attempts are ambiguous')
    attempt_id=new[0]
    request_raw,request_ref=_file(phone,out,label+'-original',attempt_id,'request.json',api)
    outcome_raw,outcome_ref=_file(phone,out,label+'-original',attempt_id,'outcome.json',api)
    if request_raw is None or outcome_raw is None:return pending('ORIGINAL_ATTEMPT_INCOMPLETE')
    outcome=decode(outcome_raw,MAX_RECORD)
    if outcome.get('outcome')=='ADMITTED':
        return _observe_admitted(phone,state,out,label,observation,api,expected,ids,inventory,
            attempt_id,request_raw,request_ref,outcome_raw,outcome_ref)
    if outcome.get('outcome')=='FAILED_AFTER_HANDOFF_BEFORE_ADMISSION':
        return _observe_pre_admission_failure(phone,state,out,label,observation,api,expected,ids,inventory,
            attempt_id,request_raw,request_ref,outcome_raw,outcome_ref)
    if outcome.get('outcome')!='REJECTED_BEFORE_HANDOFF':
        return pending('ORIGINAL_ATTEMPT_NOT_A_PRE_HANDOFF_REJECTION')
    note_syntax=_note_syntax_domain(outcome)
    hcsn_ui_model=_hcsn_ui_model_domain(outcome)
    if not note_syntax and not hcsn_ui_model and (outcome.get('stage')!='MEMORY_ADMISSION' or outcome.get('reason_code')!='MEMORY_ADMISSION_REJECTED'):
        return pending('PRE_HANDOFF_REJECTION_OUTSIDE_THIS_MEMORY_CONSUMER')
    need(_metadata(phone,attempt_id,'handoff.json',label+'-handoff-before') is None,
         'a pre-Run rejection cannot coexist with a handoff')
    api.require_idle(observation)
    general=observation.get('general')
    need(type(general) is dict and general.get('task_id') is None and general.get('active_present') is False
         and general.get('files')=={} and general.get('recovery_ids')==[],
         'current General task/resource history conflicts with pre-Run rejection')
    before_process=_process(phone,state,out,label+'-rejection-before',api,True)
    runtime_raw=phone.private('files/model/runtime-config.json')
    need(runtime_raw==api.read_reference(state['start_settings']['files']['runtime'])
         and digest(runtime_raw)==observation['files']['runtime']['sha256'],
         'runtime source changed after the current App observation')
    runtime=api.runtime_configuration(decode(runtime_raw,65536))
    absent=[]
    for relative in ('files/general-app.active.v1.json','files/background-session.active.json',
                     'files/web-helper.active.json','files/control-session.interrupted.json',
                     'files/background-permission-interrupted.json','files/qualification-scope.json',
                     'files/local-tool-benchmark-pending.json'):
        need(phone.private(relative,True) is None,'current active/interruption/qualification marker exists')
        absent.append(relative)
    control_raw=phone.private('files/control-session.json')
    need(control_raw==api.read_reference(observation['files']['control'])
         and observation['control'].get('task_id')==state.get('pre_start_task_id'),
         'idle control changed or adopted another task after Start')


    rerequest,_=_file(phone,out,label+'-reread',attempt_id,'request.json',api,False)
    reoutcome,_=_file(phone,out,label+'-reread',attempt_id,'outcome.json',api,False)
    need(rerequest==request_raw and reoutcome==outcome_raw,'original request/decision changed during current checks')
    need(_metadata(phone,attempt_id,'handoff.json',label+'-handoff-after') is None,
         'handoff appeared during rejection verification')
    after_ids,after_inventory=_inventory(phone,out,label+'-rejection-after',api)
    need(after_ids==ids,'Start attempt inventory changed during verification')
    _same_inventory(inventory,after_inventory,api)
    after_process=_process(phone,state,out,label+'-rejection-after',api,True)
    need(after_process==before_process,'main process identity changed during current checks')
    elapsed=_elapsed(phone,out,label+'-rejection-after',api)
    current={'app_process':after_process,'runtime':runtime,'runtime_source_sha256':digest(runtime_raw),
             'phone_elapsed':elapsed}
    if hcsn_ui_model:
        outcome,bound=validate_hcsn_ui_model(request_raw,outcome_raw,expected,state,current,attempt_id)
        state['start_refusal_binding']=bound
        value={'schema':HCSN_UI_MODEL_PROTOCOL+'.observation','validated':True,'binding':bound,
            'request':request_ref,'outcome':outcome_ref,'reason':outcome['reason'],
            'business_task_created':False,'business_success_claimed':False,
            'cleanup_authorized':False,'input_authorized':False,'current_fixed_markers_absent':True,
            'current_app_process_rechecked':True,'current_owned_workers_absent':True,'original_handoff_absent':True,
            'fixed_markers_reread':absent,'inventory_before':inventory,'inventory_after':after_inventory,
            'runtime_generation_source':'first exact new producer request, pinned on later reads',
            'publication_semantics':outcome['publication_semantics'],
            'observed_host_monotonic':api.monotonic(),'phone_elapsed':elapsed}
        value.update(refusal_stage=outcome['stage'],error_class=outcome['error_class'],
            outer_ui_release_only=True,start_permission_restored=False,automatic_retry_authorized=False)
    elif note_syntax:
        outcome,bound=validate_note_syntax(request_raw,outcome_raw,expected,state,current,attempt_id)
        state['start_refusal_binding']=bound
        value={'schema':NOTE_SYNTAX_PROTOCOL+'.observation','validated':True,'binding':bound,
            'request':request_ref,'outcome':outcome_ref,'reason':outcome['reason'],
            'business_task_created':False,'business_success_claimed':False,
            'cleanup_authorized':False,'input_authorized':False,'current_fixed_markers_absent':True,
            'current_app_process_rechecked':True,'current_owned_workers_absent':True,'original_handoff_absent':True,
            'fixed_markers_reread':absent,'inventory_before':inventory,'inventory_after':after_inventory,
            'runtime_generation_source':'first exact new producer request, pinned on later reads',
            'publication_semantics':outcome['publication_semantics'],
            'observed_host_monotonic':api.monotonic(),'phone_elapsed':elapsed}
        value.update(refusal_stage=outcome['stage'],error_class=outcome['error_class'],
            outer_ui_release_only=True,start_permission_restored=False,automatic_retry_authorized=False)
    else:
        outcome,bound=validate(request_raw,outcome_raw,expected,state,current,attempt_id)
        state['start_refusal_binding']=bound
        value={'schema':PROTOCOL+'.observation','validated':True,'binding':bound,
            'request':request_ref,'outcome':outcome_ref,'reason':outcome['reason'],'memory':outcome['memory'],
            'business_task_created':False,'business_success_claimed':False,
            'cleanup_authorized':False,'input_authorized':False,'current_fixed_markers_absent':True,
            'current_app_process_rechecked':True,'current_owned_workers_absent':True,'original_handoff_absent':True,
            'fixed_markers_reread':absent,'inventory_before':inventory,'inventory_after':after_inventory,
            'runtime_generation_source':'first exact new producer request, pinned on later reads',
            'publication_semantics':outcome['publication_semantics'],
            'observed_host_monotonic':api.monotonic(),'phone_elapsed':elapsed}
    api.put(out/(label+'-START-ATTEMPT-OBSERVATION.json'),api.encoded(value))
    return value

# ADMITTED is a read locator, not input, cleanup, retry or business authority.
ADMITTED_FIELDS = set('schema attempt_id request_sha256 request stage outcome publication_semantics decided_elapsed_ms decided_wall_ms admitted_task_id business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry'.split())
ADMITTED_FALSE = tuple('business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry'.split())

def validate_admitted_locator(request_raw,outcome_raw,expected,state,inventory_ids):
    """Pure original-record join. No live authority is created or extended."""
    _binding(expected,state)
    need(state.get('start_refusal_binding') is None, 'ADMITTED conflicts with a bound rejection')
    request=decode(request_raw,32768);outcome=decode(outcome_raw,MAX_RECORD)
    need(set(request)==REQUEST_FIELDS and set(outcome)==ADMITTED_FIELDS, 'exact admitted producer fields required')
    attempt_id=identifier(request.get('attempt_id'),ATTEMPT,'admitted attempt')
    need(type(inventory_ids) is list and len(inventory_ids)<=MAX_HISTORY_ENTRIES
         and len(inventory_ids)==len(set(inventory_ids)), 'complete unique attempt inventory required')
    for item in inventory_ids:identifier(item,ATTEMPT,'observed attempt')
    old=set(expected['preexisting_attempts'])
    need(old.issubset(inventory_ids) and set(inventory_ids)-old=={attempt_id},
         'ADMITTED is not the unique new attempt after this baseline')
    need(request['schema']==PRODUCER_SCHEMA and outcome['schema']==PRODUCER_SCHEMA+'.decision'
         and outcome['attempt_id']==attempt_id and outcome['request']==request
         and outcome['request_sha256']==digest(request_raw), 'original admitted request bytes differ')
    need(request['instruction_present'] is True and request['instruction_sha256']==state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created','input_authority','cleanup_authority')),
         'admitted instruction or no-authority fields differ')
    need(outcome['stage']=='SESSION_ADMISSION' and outcome['outcome']=='ADMITTED'
         and outcome['publication_semantics']=='write_ahead_decision_not_caller_acknowledgement'
         and all(outcome[k] is False for k in ADMITTED_FALSE), 'admitted record asserts authority or another phase')
    located_task_id=identifier(outcome['admitted_task_id'],ATTEMPT,'admitted task locator')
    prior=state.get('general_pre_start_task_ids')
    need(type(prior) is list and len(prior)<=8 and len(prior)==len(set(prior)), 'original General task baseline required')
    for item in prior:identifier(item,ATTEMPT,'preexisting task')
    need(located_task_id not in prior, 'admitted task predates original Start')
    for key in ('general_task_id','business_task_id'):
        need(state.get(key) in (None,located_task_id), 'admitted task conflicts with '+key)
    binding = request['binding']
    need(type(binding) is dict and set(binding) == BINDING_FIELDS, 'complete producer binding observations required')
    need(binding['source'] == 'user_button' and binding['package'] == PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == PRODUCT_VERSION
         and binding['version_name'] == PRODUCT_NAME,
         'producer App/install/source identity differs')
    integer(binding['last_update_time'],'installation update',1)
    integer(binding['boot_count'],'observed boot count')
    identifier(binding['process_instance'],UUID,'producer process instance')
    identifier(binding['runtime_generation_id'],ATTEMPT,'immutable runtime generation')
    selection=expected['selection']
    need(type(selection['automatic']) is bool and binding['selection_mode'] == ('automatic' if selection['automatic'] else 'selected')
         and (selection['automatic'] or binding['selected_target_sha256'] == selection['target_sha256'])
         and binding['budget_saved'] is True and binding['budget_id'] == selection['budget']['budget_id'],
         'producer target mode, installation or task budget differs')
    if selection['automatic'] and binding['selected_target_sha256'] is not None:
        identifier(binding['selected_target_sha256'],'[0-9a-f]{64}','non-authoritative saved automatic selection')
    require_controller_observation(binding, expected, state)


    need(binding['configuration_source_known'] is True and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes']
         and binding['configuration_sha256'] == expected['runtime_source_sha256'], 'runtime source/configuration changed')
    config=binding['runtime_configuration'];runtime=expected['runtime']
    require_hcsn_configuration(config,runtime)

    before=expected['phone_elapsed']
    need(type(before) is dict and type(before.get('lower_ms')) is int and type(before.get('upper_ms')) is int
         and 0<=before['lower_ms']<before['upper_ms'] and before['upper_ms']-before['lower_ms']<=1000,
         'original bounded phone elapsed interval required')
    started=integer(request['started_elapsed_ms'],'original Start elapsed')
    decided=integer(outcome['decided_elapsed_ms'],'original admission elapsed')
    integer(request['started_wall_ms'],'original Start wall',1)
    integer(outcome['decided_wall_ms'],'original admission wall',1)
    need(before['upper_ms']<=started<=decided and decided-started<=MAX_AGE_MS,
         'admission predates original baseline or exceeds original interval')
    at=expected['captured_host_monotonic'];sent=state.get('start_attempted_at_host_monotonic')
    need(type(at) in (int,float) and type(sent) in (int,float) and math.isfinite(at) and math.isfinite(sent)
         and 0<=at<=sent<at+MAX_AGE_MS/1000, 'original Start dispatch did not follow this baseline')
    return {'schema':PROTOCOL+'.admitted-locator','attempt_id':attempt_id,'task_id':located_task_id,
        'request_sha256':digest(request_raw),'outcome_sha256':digest(outcome_raw),
        'owner_sha256':state['instruction_sha256'],'runtime_generation':binding['runtime_generation_id'],
        'process_instance':binding['process_instance'],'session_id':state['session_id'],
        'controller_generation':state['generation'],'controller_task_id':expected['controller_task']['task_id'],
        'controller_display_id':state['display_id'],'admitted_elapsed_ms':decided,
        'business_success_claimed':False,'model_inference_claimed':False,
        'input_authorized':False,'cleanup_authorized':False,'automatic_retry':False,
        'original_lease_extended':False,'record_use':'read_locator_only'}

def validate_admitted_handoff(handoff_raw,request_raw,outcome_raw):
    request=decode(request_raw,32768);outcome=decode(outcome_raw,MAX_RECORD)
    handoff=decode(handoff_raw,MAX_RECORD)
    need(set(handoff)==ADMITTED_FIELDS and handoff['schema']==PRODUCER_SCHEMA+'.decision'
         and handoff['attempt_id']==request['attempt_id']==outcome['attempt_id']
         and handoff['request']==request and handoff['request_sha256']==digest(request_raw)
         and handoff['stage']=='SESSION_HANDOFF' and handoff['outcome']=='HANDOFF_STARTED'
         and handoff['publication_semantics']=='write_ahead_decision_not_caller_acknowledgement'
         and handoff['admitted_task_id'] is None and all(handoff[k] is False for k in ADMITTED_FALSE),
         'original immutable handoff does not join admitted attempt')
    at=integer(handoff['decided_elapsed_ms'],'original handoff elapsed')
    integer(handoff['decided_wall_ms'],'original handoff wall',1)
    need(request['started_elapsed_ms']<=at<=outcome['decided_elapsed_ms'], 'original handoff order differs')

def admitted_record_join(locator,task,request,owner,terminal):
    if locator is None:return
    need(type(locator) is dict and locator.get('schema')==PROTOCOL+'.admitted-locator'
         and locator.get('task_id')==task and locator.get('record_use')=='read_locator_only'
         and all(locator.get(k) is False for k in ('business_success_claimed','model_inference_claimed',
             'input_authorized','cleanup_authorized','automatic_retry','original_lease_extended')),
         'admitted locator cannot grant task effects or completion')
    for value in (request,owner,terminal):
        if value is not None:
            need(value.get('task_id')==task and value.get('runtime_generation')==locator['runtime_generation'],
                 'original task/runtime generation differs from admitted locator')

def admitted_task(observation,state):
    if type(observation) is not dict or observation.get('schema')!=PROTOCOL+'.admitted-observation':return None
    locator=observation.get('locator')
    admitted_record_join(locator,locator.get('task_id') if type(locator) is dict else None,None,None,None)
    need(locator['session_id']==state['session_id'] and locator['owner_sha256']==state['instruction_sha256']
         and locator['controller_generation']==state['generation']
         and locator['controller_task_id']==state['task']['task_id']
         and locator['controller_display_id']==state['display_id']
         and state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('start_refusal_binding') is None, 'admitted locator disagrees with original controller')
    return locator['task_id']

def _observe_admitted(phone,state,out,label,observation,api,expected,ids,inventory,
                      attempt_id,request_raw,request_ref,outcome_raw,outcome_ref):
    general=observation.get('general')
    need(type(general) is dict and general.get('task_id') is None and general.get('active_present') is False
         and general.get('files')=={} and general.get('recovery_ids')==[],
         'admitted discovery requires unknown task and absent fixed active journal')
    locator=validate_admitted_locator(request_raw,outcome_raw,expected,state,ids)
    handoff_raw,handoff_ref=_file(phone,out,label+'-original',attempt_id,'handoff.json',api)
    need(handoff_raw is not None, 'original ADMITTED handoff evidence missing')
    validate_admitted_handoff(handoff_raw,request_raw,outcome_raw)
    for name,original in (('request.json',request_raw),('handoff.json',handoff_raw),('outcome.json',outcome_raw)):
        reread,_=_file(phone,out,label+'-admitted-reread',attempt_id,name,api,False)
        need(reread==original, 'admitted original record changed during observation: '+name)
    after_ids,after_inventory=_inventory(phone,out,label+'-admitted-after',api)
    need(ids==after_ids, 'original admitted attempt inventory changed')
    _same_inventory(inventory,after_inventory,api)
    elapsed=_elapsed(phone,out,label+'-admitted-after',api)
    need(locator['admitted_elapsed_ms']<elapsed['upper_ms']
         and elapsed['lower_ms']-locator['admitted_elapsed_ms']<=MAX_AGE_MS,
         'admitted read is outside original live observation interval')
    value={'schema':PROTOCOL+'.admitted-observation','locator':locator,
        'request':request_ref,'outcome':outcome_ref,'handoff':handoff_ref,
        'inventory_before':inventory,'inventory_after':after_inventory,'phone_elapsed':elapsed,
        'business_result_claimed':False,'cleanup_authorized':False,'input_authorized':False,
        'observed_host_monotonic':api.monotonic()}
    api.put(out/(label+'-ADMITTED-LOCATOR.json'),api.encoded(value))
    return value

# A returned Run is not a pre-Run rejection.
PRE_ADMISSION_FAILURE_PROTOCOL = PROTOCOL + '.handoff-before-admission.v1'
PRE_ADMISSION_FAILURE_FIELDS = set('schema attempt_id request_sha256 request stage outcome publication_semantics decided_elapsed_ms decided_wall_ms admitted_task_id business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry reason error_class allocated_task_id run_construction this_attempt_created_run this_attempt_published_admission this_attempt_requested_foreground_service this_attempt_dispatched_worker this_attempt_launched_target_app this_attempt_requested_model pre_run_rejection cleanup_established'.split())
PRE_ADMISSION_FAILURE_FALSE = tuple('business_completion_claimed model_inference_claimed input_authority cleanup_authority automatic_retry this_attempt_published_admission this_attempt_requested_foreground_service this_attempt_dispatched_worker this_attempt_launched_target_app this_attempt_requested_model pre_run_rejection cleanup_established'.split())


def validate_pre_admission_failure(request_raw, handoff_raw, outcome_raw, expected, state, current, attempt_id):
    """Pure validation; current must come from the driver's read-only adapter."""
    _binding(expected, state, negative=True)
    identifier(attempt_id, ATTEMPT, 'new attempt')
    need(attempt_id not in expected['preexisting_attempts'], 'historical attempt cannot close a new Start')
    request, outcome = decode(request_raw,32768), decode(outcome_raw,MAX_RECORD)
    need(set(request) == REQUEST_FIELDS and set(outcome) == PRE_ADMISSION_FAILURE_FIELDS, 'exact producer fields required')
    need(request['schema'] == PRODUCER_SCHEMA and outcome['schema'] == PRODUCER_SCHEMA + '.decision'
         and request['attempt_id'] == outcome['attempt_id'] == attempt_id
         and outcome['request_sha256'] == digest(request_raw) and outcome['request'] == request,
         'original request/decision binding differs')
    need(request['instruction_present'] is True and request['instruction_sha256'] == state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created','input_authority','cleanup_authority')),
         'request instruction or no-authority assertions differ')
    need(outcome['outcome'] == 'FAILED_AFTER_HANDOFF_BEFORE_ADMISSION'
         and outcome['stage'] in ('RUN_BINDING','SESSION_ADMISSION')
         and outcome['publication_semantics'] == 'immutable_terminal_after_original_pre_admission_exception'
         and outcome['admitted_task_id'] is None
         and outcome['run_construction'] == 'RETURNED' and outcome['this_attempt_created_run'] is True
         and all(outcome[k] is False for k in PRE_ADMISSION_FAILURE_FALSE),
         'exact returned Run failure before published admission required')
    identifier(outcome['allocated_task_id'],ATTEMPT,'original allocated Run task')
    need(outcome['allocated_task_id'] not in state.get('general_pre_start_task_ids',[])
         and outcome['allocated_task_id'] != state.get('pre_start_task_id'),
         'historical task cannot stand for this newly allocated Run')
    need(type(outcome['error_class']) is str and 0 < len(outcome['error_class']) <= 512
         and '\x00' not in outcome['error_class'],'bounded original exception class required')
    # This unchanged helper checks only the immutable HANDOFF_STARTED/request join.
    validate_admitted_handoff(handoff_raw,request_raw,outcome_raw)
    need(type(outcome['reason']) is str and 0 < len(outcome['reason']) <= 2048
         and '\x00' not in outcome['reason'], 'bounded original refusal reason required')
    binding = request['binding']
    need(type(binding) is dict and set(binding) == BINDING_FIELDS, 'complete producer binding observations required')
    need(binding['source'] == 'user_button' and binding['package'] == PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == PRODUCT_VERSION
         and binding['version_name'] == PRODUCT_NAME,
         'producer App/install/source identity differs')
    integer(binding['last_update_time'],'installation update',1)
    integer(binding['boot_count'],'observed boot count')
    identifier(binding['process_instance'],UUID,'producer process instance')
    identifier(binding['runtime_generation_id'],ATTEMPT,'immutable runtime generation')
    selection=expected['selection']
    need(type(selection['automatic']) is bool and binding['selection_mode'] == ('automatic' if selection['automatic'] else 'selected')
         and (selection['automatic'] or binding['selected_target_sha256'] == selection['target_sha256'])
         and binding['budget_saved'] is True and binding['budget_id'] == selection['budget']['budget_id'],
         'producer target mode, installation or task budget differs')
    if selection['automatic']:
        need(binding['selected_target_sha256'] is None,
             'future automatic producer must record canonical null selection')
    else:
        identifier(binding['selected_target_sha256'],'[0-9a-f]{64}','exact manual selection')
    require_controller_observation(binding, expected, state)


    need(binding['configuration_source_known'] is True and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes']
         and binding['configuration_sha256'] == expected['runtime_source_sha256']
         and current.get('runtime_source_sha256') == expected['runtime_source_sha256']
         and current.get('runtime') == expected['runtime'], 'runtime source/configuration changed')
    config=binding['runtime_configuration'];runtime=expected['runtime']
    require_hcsn_configuration(config,runtime)
    started=integer(request['started_elapsed_ms'],'Start elapsed')
    decided=integer(outcome['decided_elapsed_ms'],'decision elapsed')
    integer(request['started_wall_ms'],'Start wall',1)
    integer(outcome['decided_wall_ms'],'decision wall',1)
    before,now=expected['phone_elapsed'],current['phone_elapsed']
    for value in (before,now):
        need(type(value) is dict and type(value.get('lower_ms')) is int and type(value.get('upper_ms')) is int
             and 0 <= value['lower_ms'] < value['upper_ms'] and value['upper_ms']-value['lower_ms'] <= 1000,
             'bounded phone elapsed observation required')
    need(before['lower_ms'] <= started <= decided < now['upper_ms']
         and decided-started <= 15000 and now['lower_ms']-decided <= MAX_AGE_MS
         and now['lower_ms'] >= before['lower_ms'], 'decision predates Start, is stale, or clock regressed')
    process=current.get('app_process')
    need(process == expected['app_process'] and process.get('uid') == UID
         and process.get('pid') == binding['app_pid'] and process.get('cmdline') == PKG
         and type(process.get('start_ticks')) is int and process['start_ticks'] > 0,
         'actual App PID/UID/start identity changed')
    frozen={'schema':PRE_ADMISSION_FAILURE_PROTOCOL+'.bound-record','attempt_id':attempt_id,
        'request_sha256':digest(request_raw),'handoff_sha256':digest(handoff_raw),'outcome_sha256':digest(outcome_raw),
        'runtime_generation':binding['runtime_generation_id'],'process_instance':binding['process_instance'],
        'app_process':process,'instruction_sha256':state['instruction_sha256'],
        'session_id':state['session_id'],'generation':state['generation'],'display_id':state['display_id']}
    frozen.update(producer_version_code=PRODUCT_VERSION,producer_version_name=PRODUCT_NAME,
        apk_sha256=state['apk_sha256'],refusal_domain='FAILED_AFTER_HANDOFF_BEFORE_ADMISSION',
        allocated_task_id=outcome['allocated_task_id'],terminal_stage=outcome['stage'],
        created_run=True,business_admitted=False,app_cleanup_established=False)
    previous=state.get('start_refusal_binding')
    need(previous is None or previous == frozen, 'accepted original attempt was replaced')
    return outcome,frozen

def release_pre_admission_failure(observation,state,now):
    value=observation.get('start_refusal')
    need(type(value) is dict and value.get('schema') == PRE_ADMISSION_FAILURE_PROTOCOL+'.observation'
         and value.get('validated') is True and value.get('current_fixed_markers_absent') is True
         and value.get('current_app_process_rechecked') is True and value.get('current_owned_workers_absent') is True
         and value.get('original_handoff_present_and_joined') is True
         and value.get('original_three_record_metadata_unchanged') is True and type(value.get('binding')) is dict
         and value['binding'].get('schema') == PRE_ADMISSION_FAILURE_PROTOCOL+'.bound-record'
         and value['binding'] == state.get('start_refusal_binding')
         and value.get('created_run') is True and value.get('business_admitted') is False
         and value.get('business_task_id') is None and value.get('app_cleanup_established') is False
         and value.get('cleanup_authorized') is False and value.get('input_authorized') is False,
         'fresh exact returned Run pre-admission failure observation required')
    bound=value['binding']
    need(type(PRODUCT_VERSION) is int
         and type(state.get('version_code')) is int and state['version_code'] == PRODUCT_VERSION
         and state.get('version_name') == PRODUCT_NAME
         and bound.get('producer_version_code') == PRODUCT_VERSION
         and bound.get('producer_version_name') == PRODUCT_NAME
         and bound.get('apk_sha256') == state.get('apk_sha256')
         and bound.get('refusal_domain') == 'FAILED_AFTER_HANDOFF_BEFORE_ADMISSION'
         and bound.get('created_run') is True and bound.get('business_admitted') is False
         and bound.get('app_cleanup_established') is False
         and value.get('observed_phase') == 'FAILED_AFTER_HANDOFF_BEFORE_ADMISSION'
         and value.get('run_construction') == 'RETURNED'
         and value.get('refusal_stage') == bound.get('terminal_stage')
         and value.get('refusal_stage') in ('RUN_BINDING','SESSION_ADMISSION')
         and value.get('allocated_task_id') == bound.get('allocated_task_id')
         and value.get('publication_semantics') == 'immutable_terminal_after_original_pre_admission_exception'
         and value.get('outer_ui_release_only') is True and value.get('pre_run_rejection') is False
         and value.get('start_permission_restored') is False
         and value.get('automatic_retry_authorized') is False
         and value.get('business_success_claimed') is False,
         'exact future failure identity; no Start, business or App cleanup authority')
    identifier(bound.get('allocated_task_id'),ATTEMPT,'original allocated Run task')
    for name in ('request','handoff','outcome'):
        ref=value.get(name)
        need(type(ref) is dict and ref.get('sha256') == bound.get(name+'_sha256'),
             'original three-record reference tuple changed')
    at=value.get('observed_host_monotonic')
    need(type(at) in (int,float) and math.isfinite(at) and type(now) in (int,float)
         and math.isfinite(now) and 0 <= at <= now < at+15, 'failure release observation is stale')
    need(state.get('start_refusal_protocol') == PROTOCOL and state.get('selection_mode') == 'general'
         and state.get('start_attempted') is True and state.get('general_start_dispatch_attempted') is True
         and state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('general_start_observed') in (None,False) and state.get('business_start_observed') is False,
         'business task evidence conflicts with pre-admission failure')
    return value


def _observe_pre_admission_failure(phone,state,out,label,observation,api,expected,ids,inventory,
                                  attempt_id,request_raw,request_ref,outcome_raw,outcome_ref):
    handoff_raw,handoff_ref=_file(phone,out,label+'-original',attempt_id,'handoff.json',api)
    need(handoff_raw is not None,'original immutable handoff is missing; no release qualification')
    api.require_idle(observation)
    general=observation.get('general')
    need(type(general) is dict and general.get('task_id') is None and general.get('active_present') is False
         and general.get('files')=={} and general.get('recovery_ids')==[],
         'current General task/resource history conflicts with pre-admission failure')
    before_process=_process(phone,state,out,label+'-handoff-failure-before',api,True)
    runtime_raw=phone.private('files/model/runtime-config.json')
    need(runtime_raw==api.read_reference(state['start_settings']['files']['runtime'])
         and digest(runtime_raw)==observation['files']['runtime']['sha256'],
         'runtime source changed after the current App observation')
    runtime=api.runtime_configuration(decode(runtime_raw,65536))
    absent=[]
    for relative in ('files/general-app.active.v1.json','files/background-session.active.json',
                     'files/web-helper.active.json','files/control-session.interrupted.json',
                     'files/background-permission-interrupted.json','files/qualification-scope.json',
                     'files/local-tool-benchmark-pending.json'):
        need(phone.private(relative,True) is None,'current active/interruption/qualification marker exists')
        absent.append(relative)
    control_raw=phone.private('files/control-session.json')
    need(control_raw==api.read_reference(observation['files']['control'])
         and observation['control'].get('task_id')==state.get('pre_start_task_id'),
         'idle control changed or adopted another task after Start')


    rerequest,rerequest_ref=_file(phone,out,label+'-reread',attempt_id,'request.json',api,False)
    rehandoff,rehandoff_ref=_file(phone,out,label+'-reread',attempt_id,'handoff.json',api,False)
    reoutcome,reoutcome_ref=_file(phone,out,label+'-reread',attempt_id,'outcome.json',api,False)
    need(rerequest==request_raw and rehandoff==handoff_raw and reoutcome==outcome_raw,
         'original request/handoff/terminal changed during current checks')
    for original,repeated in ((request_ref,rerequest_ref),(handoff_ref,rehandoff_ref),(outcome_ref,reoutcome_ref)):
        need(type(repeated) is dict and original['stat']==repeated['stat'],
             'original request/handoff/terminal metadata changed during verification')
    after_ids,after_inventory=_inventory(phone,out,label+'-handoff-failure-after',api)
    need(after_ids==ids,'Start attempt inventory changed during verification')
    _same_inventory(inventory,after_inventory,api)
    after_process=_process(phone,state,out,label+'-handoff-failure-after',api,True)
    need(after_process==before_process,'main process identity changed during current checks')
    elapsed=_elapsed(phone,out,label+'-handoff-failure-after',api)
    current={'app_process':after_process,'runtime':runtime,'runtime_source_sha256':digest(runtime_raw),
             'phone_elapsed':elapsed}
    outcome,bound=validate_pre_admission_failure(request_raw,handoff_raw,outcome_raw,expected,state,current,attempt_id)
    state['start_refusal_binding']=bound
    value={'schema':PRE_ADMISSION_FAILURE_PROTOCOL+'.observation','validated':True,'binding':bound,
        'request':request_ref,'handoff':handoff_ref,'outcome':outcome_ref,
        'observed_phase':'FAILED_AFTER_HANDOFF_BEFORE_ADMISSION',
        'reason':outcome['reason'],'error_class':outcome['error_class'],'refusal_stage':outcome['stage'],
        'run_construction':'RETURNED','allocated_task_id':outcome['allocated_task_id'],
        'created_run':True,'business_admitted':False,'business_task_id':None,
        'pre_run_rejection':False,'app_cleanup_established':False,
        'business_success_claimed':False,'cleanup_authorized':False,'input_authorized':False,
        'current_fixed_markers_absent':True,'current_app_process_rechecked':True,
        'current_owned_workers_absent':True,'original_handoff_present_and_joined':True,
        'original_three_record_metadata_unchanged':True,
        'fixed_markers_reread':absent,'inventory_before':inventory,'inventory_after':after_inventory,
        'runtime_generation_source':'first exact new producer request, pinned on later reads',
        'publication_semantics':outcome['publication_semantics'],
        'outer_ui_release_only':True,'start_permission_restored':False,'automatic_retry_authorized':False,
        'observed_host_monotonic':api.monotonic(),'phone_elapsed':elapsed}
    api.put(out/(label+'-START-ATTEMPT-OBSERVATION.json'),api.encoded(value))
    return value

