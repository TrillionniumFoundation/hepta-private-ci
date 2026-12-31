"""Release-only consumer for one original C25 leased316 pre-handoff refusal.

This is a distinct consumer, not a change to the frozen C25 files.  It never
authorizes input or App cleanup.  It joins immutable historical input evidence
to a new bounded read-only resource observation.  The original C25 helper
terminal and two-absence release implementation remains the final authority.
"""
from pathlib import Path
import hashlib
import math
import re

DOMAIN = 'hepta.c25.leased316-requirelegacy.release-only.v1'
REASON = 'leased-stem requires distinct 316-F64 task consumer'
WINDOW_SECONDS = 15.0
ABSENT_MARKERS = (
    'files/general-app.active.v1.json', 'files/background-session.active.json',
    'files/web-helper.active.json', 'files/control-session.interrupted.json',
    'files/background-permission-interrupted.json', 'files/qualification-scope.json',
    'files/local-tool-benchmark-pending.json',
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def pin(raw, reference, name):
    need(type(raw) is bytes and len(raw) == reference['bytes']
         and digest(raw) == reference['sha256'], name + ' original bytes differ')


def historical_times(state, expected, inspection, start_after, start_result):
    """Validate the old input at its original admission time, never at now."""
    outer = state.get('host_started_monotonic')
    captured = expected.get('captured_host_monotonic')
    dispatched = state.get('start_attempted_at_host_monotonic')
    reviewed = inspection.get('observed_host_monotonic')
    need(all(finite(t) for t in (outer, captured, dispatched, reviewed))
         and 0 <= outer <= reviewed <= captured <= dispatched < outer + 900.0
         and dispatched < captured + 900.0 and dispatched < reviewed + 120.0,
         'original Start did not satisfy original input time limits')
    need(start_after.get('start_attempted_at_host_monotonic') == dispatched
         and start_after.get('start_refusal_expectation') == state.get('start_refusal_expectation')
         and start_after.get('last_input') == state.get('last_input')
         and start_after.get('general_start_host_quiet') == state.get('general_start_host_quiet')
         and start_after.get('used_inspections') == state.get('used_inspections'),
         'original Start timing or consumed input evidence changed')
    for name in ('session_id', 'generation', 'display_id', 'task', 'host_boot',
                 'phone_boot', 'apk_sha256'):
        need(inspection.get(name) == state.get(name), 'original inspection identity differs: ' + name)
    last = state.get('last_input', {})
    ref = last.get('inspection', {})
    need(last.get('dispatch_outcome') == 'INPUT_COMMAND_RETURNED_ZERO'
         and state.get('used_inspections') == [ref.get('sha256')]
         and last.get('target', {}).get('text') == '开始任务'
         and last.get('target', {}).get('package') == 'org.trillionnium.hepta.local',
         'exact consumed original Start input required')
    quiet = state.get('general_start_host_quiet', {})
    began, ended, deadline = (quiet.get(k) for k in
        ('started_host_monotonic', 'finished_host_monotonic', 'deadline_host_monotonic'))
    need(all(finite(t) for t in (began, ended, deadline))
         and dispatched <= began < deadline <= ended and deadline == began + 30.0
         and quiet.get('completed') is True and quiet.get('duration_seconds') == 30.0
         and quiet.get('reason') == 'INPUT_COMMAND_RETURNED_ZERO'
         and quiet.get('automatic_retry') is False
         and quiet.get('input_authority_extended') is False,
         'original single dispatch quiet record differs')
    need(start_result.get('command') == 'tap' and start_result.get('passed') is True
         and start_result.get('tap_dispatched') is True
         and start_result.get('operation_lock_acquired') is True
         and start_result.get('business', {}).get('task_id') is None
         and start_result.get('business', {}).get('start_observed') is False,
         'actual original Start result required')
    old = start_result.get('app_observation', {}).get('start_refusal', {})
    need(old.get('validated') is False
         and old.get('observed_phase') == 'PRE_HANDOFF_REJECTION_OUTSIDE_THIS_MEMORY_CONSUMER'
         and old.get('input_authorized') is False and old.get('cleanup_authorized') is False,
         'original unsupported refusal must remain recorded as unsupported')


def validate_structure(original, request_raw, outcome_raw, expected, state, current, attempt_id):
    """Pure semantic validator; exact original-byte pins are also enforced by observe."""
    original._binding(expected, state, negative=True)
    original.identifier(attempt_id, original.ATTEMPT, 'new original attempt')
    need(attempt_id not in expected['preexisting_attempts'], 'historical unrelated attempt')
    request = original.decode(request_raw, 32768)
    outcome = original.decode(outcome_raw, original.MAX_RECORD)
    need(set(request) == original.REQUEST_FIELDS
         and set(outcome) == original.HCSN_UI_MODEL_DECISION_FIELDS,
         'exact non-memory producer fields required')
    need(request['schema'] == original.PRODUCER_SCHEMA
         and outcome['schema'] == original.PRODUCER_SCHEMA + '.decision'
         and request['attempt_id'] == outcome['attempt_id'] == attempt_id
         and outcome['request_sha256'] == digest(request_raw) and outcome['request'] == request,
         'original request/outcome identity differs')
    need(request['instruction_present'] is True
         and request['instruction_sha256'] == state['instruction_sha256']
         and all(request[k] is False for k in ('business_task_created', 'input_authority', 'cleanup_authority')),
         'original request instruction or authority differs')
    need(outcome['stage'] == 'UI_PREPARATION'
         and outcome['outcome'] == 'REJECTED_BEFORE_HANDOFF'
         and outcome['reason'] == REASON
         and outcome['error_class'] == 'java.lang.IllegalStateException'
         and outcome['publication_semantics'] == 'write_ahead_decision_not_caller_acknowledgement'
         and outcome['admitted_task_id'] is None
         and all(outcome[k] is False for k in original.FALSE_DECISION_FIELDS),
         'exact leased316 requireLegacy refusal with no effects required')
    binding = request['binding']
    need(type(binding) is dict and set(binding) == original.BINDING_FIELDS,
         'complete original producer binding required')
    need(binding['source'] == 'user_button' and binding['package'] == original.PKG
         and type(binding['app_uid']) is int and binding['app_uid'] == original.UID
         and type(binding['app_pid']) is int and binding['app_pid'] == expected['app_process']['pid']
         and type(binding['version_code']) is int and binding['version_code'] == 568766025
         and binding['version_name'] == '0.568766025.0-hcsn-local-bg',
         'original producer install/process/source differs')
    original.integer(binding['last_update_time'], 'installation update', 1)
    original.integer(binding['boot_count'], 'boot count')
    original.identifier(binding['process_instance'], original.UUID, 'process instance')
    original.identifier(binding['runtime_generation_id'], original.ATTEMPT, 'runtime generation')
    selection = expected['selection']
    need(selection['automatic'] is True and binding['selection_mode'] == 'automatic'
         and binding['selected_target_sha256'] is None and binding['budget_saved'] is True
         and binding['budget_id'] == selection['budget']['budget_id'] == 'extended_10m_40r',
         'exact original automatic selection/budget differs')
    original.require_controller_observation(binding, expected, state)
    runtime = expected['runtime']
    config = binding['runtime_configuration']
    normalized = {
        'model_profile': 'hepta-leased-stem-gles31-f64-state316-notally',
        'model_sha256': '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6',
        'compute': 'gpu', 'context_tokens': 0, 'threads': 1,
        'visual_observation_only': False, 'minimum_available_bytes': 134217728,
    }
    need(type(config) is dict and set(config) == original.CONFIG_FIELDS
         and config == normalized
         and type(config['context_tokens']) is int and type(config['threads']) is int
         and type(config['minimum_available_bytes']) is int
         and config['visual_observation_only'] is False,
         'exact producer-normalized 316 configuration required')
    need(runtime.get('schema') == 'hepta.local-runtime.leased-stem-phone.v1'
         and runtime.get('model_profile') == normalized['model_profile']
         and runtime.get('stem_payload_sha256') == normalized['model_sha256']
         and runtime.get('state_values') == 316 and runtime.get('state_scalar') == 'f64'
         and runtime.get('compute') == 'gpu' and runtime.get('worker_threads') == 1
         and binding['configuration_source_known'] is True
         and binding['configuration_file_present'] is True
         and type(binding['configuration_bytes']) is int
         and binding['configuration_bytes'] == expected['runtime_source_bytes'] == 738
         and binding['configuration_sha256'] == expected['runtime_source_sha256']
         == '245ecf3417354c9897823be950272e60e4b2129146a7c900d9116c2e1e9893d7'
         and current['runtime_source_sha256'] == expected['runtime_source_sha256']
         and current['runtime'] == runtime, 'original 738-byte source or current runtime changed')
    started = original.integer(request['started_elapsed_ms'], 'Start elapsed')
    decided = original.integer(outcome['decided_elapsed_ms'], 'decision elapsed')
    wall = original.integer(request['started_wall_ms'], 'Start wall', 1)
    decision_wall = original.integer(outcome['decided_wall_ms'], 'decision wall', 1)
    before, now = expected['phone_elapsed'], current['phone_elapsed']
    for value in (before, now):
        need(type(value) is dict and type(value.get('lower_ms')) is int
             and type(value.get('upper_ms')) is int
             and 0 <= value['lower_ms'] < value['upper_ms']
             and value['upper_ms'] - value['lower_ms'] <= 1000,
             'bounded original/current phone elapsed observation required')
    need(before['lower_ms'] <= started <= decided < now['upper_ms']
         and started - before['lower_ms'] <= 15000 and decided - started <= 15000
         and 0 <= decision_wall - wall <= 15000 and now['lower_ms'] >= decided,
         'original decision timing or current phone clock differs')
    process = current['app_process']
    need(process == expected['app_process'] and process.get('uid') == original.UID
         and process.get('pid') == binding['app_pid'] and process.get('cmdline') == original.PKG
         and type(process.get('start_ticks')) is int and process['start_ticks'] > 0,
         'current original App PID/UID/birth identity changed')
    bound = {
        'schema': DOMAIN + '.bound-record', 'attempt_id': attempt_id,
        'request_sha256': digest(request_raw), 'outcome_sha256': digest(outcome_raw),
        'runtime_generation': binding['runtime_generation_id'],
        'process_instance': binding['process_instance'], 'app_process': process,
        'instruction_sha256': state['instruction_sha256'], 'session_id': state['session_id'],
        'generation': state['generation'], 'display_id': state['display_id'],
        'producer_version_code': 568766025, 'producer_version_name': binding['version_name'],
        'apk_sha256': state['apk_sha256'],
        'refusal_domain': 'LEASED316_REQUIRELEGACY_BEFORE_HANDOFF',
        'input_authorized': False, 'cleanup_authorized': False,
        'historical_input_authority_extended': False,
    }
    need(state.get('start_refusal_binding') in (None, bound), 'bound refusal was replaced')
    return outcome, bound


class ReleaseOnlyConsumer:
    def __init__(self, original, manifest):
        self.original, self.manifest = original, manifest
        self.PROTOCOL = original.PROTOCOL
        self.PRE_ADMISSION_FAILURE_PROTOCOL = original.PRE_ADMISSION_FAILURE_PROTOCOL

    def historical(self, state, out, api):
        o, m = self.original, self.manifest
        ref = state.get('start_refusal_expectation')
        need(ref == m['baseline'], 'exact historical baseline reference required')
        path = Path(ref['path'])
        need(path.name == 'START-ATTEMPT-BASELINE.json' and path.parent.parent == out.parent
             and str(out.parent) == m['session'], 'historical baseline belongs to another session')
        raw = api.read_reference(ref); pin(raw, ref, 'baseline')
        expected = o.decode(raw, o.MAX_START_BASELINE_BYTES, allow_float=True)
        need(expected.get('session_path') == m['session'], 'baseline original session path differs')
        o._binding(expected, state, negative=True)
        for key, value in m['subject'].items():
            need(state.get(key) == value, 'release-only subject differs: ' + key)
        # This original verifier checks the historical two-scan proof against
        # its original 900s bounds.  Neither timestamps nor old bytes change.
        o._inventory_reference(expected['inventory'], api, expected['preexisting_attempts'],
                               path.parent, state['host_started_monotonic'])
        def read_json(name):
            item = m[name]; raw = api.read_reference(item); pin(raw, item, name)
            return o.decode(raw, max(item['bytes'], 1), allow_float=True)
        original_after, result, inspection = (read_json(k) for k in
                                              ('start_after', 'start_result', 'inspection'))
        historical_times(state, expected, inspection, original_after, result)
        need(result['state'] == m['start_after']
             and result['evidence_dir'] == str(path.parent), 'original Start result/state link differs')
        original_runtime = api.read_reference(m['runtime'])
        pin(original_runtime, m['runtime'], 'historical runtime')
        need(o.decode(original_runtime, 65536) == expected['runtime'], 'historical raw runtime differs')
        # These are immutable actual producer records, not synthesized fixtures.
        for key in ('request', 'outcome'):
            pin(api.read_reference(m[key]), m[key], key)
        return expected

    def inventory(self, phone, out, label, api, started, deadline):
        o = self.original
        need(re.fullmatch(r'[a-zA-Z0-9-]{1,120}', label), 'canonical history label required')
        script = o._inventory_script(); phone.scripts.add(script)
        reads, raws, parsed = [], [], []
        for index in (1, 2):
            before = api.monotonic()
            need(started <= before < deadline, 'release-only observation deadline expired')
            _, raw = phone.command(['run-as', o.PKG, 'sh', '-c', script],
                                   label + '-inventory-pass-' + str(index),
                                   timeout=deadline-before, allowed=(0,))
            need(before <= api.monotonic() < deadline, 'complete release history exceeded deadline')
            parsed.append(o._parse_inventory(raw)); raws.append(raw)
            path = out / (label + '-inventory-pass-' + str(index) + '.txt')
            api.put(path, raw); reads.append(api.reference(path))
        need(parsed[0] == parsed[1], 'release history changed between complete reads')
        status, ids, _, _ = parsed[0]
        proof = {
            'schema': DOMAIN + '.complete-history', 'reads': reads, 'status': status,
            'entry_count': len(ids), 'packet_bytes_total': sum(map(len, raws)),
            'observation_started_host_monotonic': started,
            'deadline_host_monotonic': deadline, 'finished_host_monotonic': api.monotonic(),
            'complete': True, 'same_complete_history_identity': True,
            'atomic_snapshot_claimed': False, 'input_authorized': False,
            'cleanup_authorized': False, 'automatic_retry': False,
        }
        need(started <= proof['finished_host_monotonic'] < deadline == started + WINDOW_SECONDS,
             'release history window changed')
        path = out / (label + '-release-history-proof.json'); api.put(path, api.encoded(proof))
        return ids, api.reference(path), parsed[0]

    def observe(self, phone, state, out, label, observation, api):
        need(label in ('release-admission', 'owned-release-guard'), 'release-only observation label required')
        started, deadline = getattr(phone, '_release_read_window', (None, None))
        need(finite(started) and finite(deadline) and deadline == started + WINDOW_SECONDS
             and started <= api.monotonic() < deadline, 'fresh read-only release window required')
        o, m = self.original, self.manifest
        expected = self.historical(state, out, api)
        ids, before_inventory, before_identity = self.inventory(phone, out, label+'-before', api, started, deadline)
        old = set(expected['preexisting_attempts'])
        need(old.issubset(ids) and [x for x in ids if x not in old] == [m['attempt_id']],
             'complete history must contain exactly the original single new attempt')
        attempt = m['attempt_id']
        request, request_ref = o._file(phone, out, label+'-original', attempt, 'request.json', api)
        outcome, outcome_ref = o._file(phone, out, label+'-original', attempt, 'outcome.json', api)
        pin(request, m['request'], 'current request'); pin(outcome, m['outcome'], 'current outcome')
        need(o._metadata(phone, attempt, 'handoff.json', label+'-handoff-before') is None,
             'original handoff must be absent')
        api.require_idle(observation)
        general = observation.get('general')
        need(type(general) is dict and general.get('task_id') is None
             and general.get('active_present') is False and general.get('active_absence_bracketed') is True
             and general.get('files') == {} and general.get('recovery_ids') == [],
             'current complete General history/resources must be absent')
        before_process = o._process(phone, state, out, label+'-before', api, True)
        runtime_raw = phone.private('files/model/runtime-config.json')
        pin(runtime_raw, m['runtime'], 'current runtime')
        need(runtime_raw == api.read_reference(state['start_settings']['files']['runtime'])
             and digest(runtime_raw) == observation['files']['runtime']['sha256'],
             'current runtime changed during observation')
        runtime = api.runtime_configuration(o.decode(runtime_raw, 65536))
        for relative in ABSENT_MARKERS:
            need(phone.private(relative, True) is None, 'current marker exists: ' + relative)
        control_raw = phone.private('files/control-session.json')
        need(control_raw == api.read_reference(observation['files']['control'])
             and observation['control'].get('task_id') == state.get('pre_start_task_id'),
             'idle control was replaced or adopted another task')
        again_request, _ = o._file(phone, out, label+'-reread', attempt, 'request.json', api, False)
        again_outcome, _ = o._file(phone, out, label+'-reread', attempt, 'outcome.json', api, False)
        need(again_request == request and again_outcome == outcome, 'original producer bytes changed')
        need(o._metadata(phone, attempt, 'handoff.json', label+'-handoff-after') is None,
             'handoff appeared during release observation')
        after_ids, after_inventory, after_identity = self.inventory(phone, out, label+'-after', api, started, deadline)
        need(after_ids == ids and after_identity == before_identity, 'complete history changed during observation')
        after_process = o._process(phone, state, out, label+'-after', api, True)
        need(after_process == before_process, 'original App process identity changed')
        elapsed = o._elapsed(phone, out, label+'-after', api)
        current = {'app_process': after_process, 'runtime': runtime,
                   'runtime_source_sha256': digest(runtime_raw), 'phone_elapsed': elapsed}
        decision, bound = validate_structure(o, request, outcome, expected, state, current, attempt)
        finished = api.monotonic()
        need(started <= finished < deadline, 'fresh release observation exceeded 15 seconds')
        value = {
            'schema': DOMAIN+'.observation', 'validated': True, 'binding': bound,
            'request': request_ref, 'outcome': outcome_ref, 'reason': decision['reason'],
            'refusal_stage': decision['stage'], 'error_class': decision['error_class'],
            'business_task_created': False, 'business_success_claimed': False,
            'cleanup_authorized': False, 'input_authorized': False,
            'outer_ui_release_only': True, 'start_permission_restored': False,
            'automatic_retry_authorized': False, 'historical_input_authority_extended': False,
            'current_fixed_markers_absent': True, 'current_app_process_rechecked': True,
            'current_owned_workers_absent': True, 'original_handoff_absent': True,
            'fixed_markers_reread': list(ABSENT_MARKERS),
            'inventory_before': before_inventory, 'inventory_after': after_inventory,
            'publication_semantics': decision['publication_semantics'],
            'observation_started_host_monotonic': started, 'observed_host_monotonic': finished,
            'deadline_host_monotonic': deadline, 'phone_elapsed': elapsed,
            'original_unsupported_observation_preserved': True,
        }
        state['start_refusal_binding'] = bound
        api.put(out/(label+'-START-ATTEMPT-OBSERVATION.json'), api.encoded(value))
        return value

    def admitted_task(self, observation, state):
        need(type(observation) is dict and observation.get('schema') == DOMAIN+'.observation'
             and observation.get('validated') is True, 'only exact release-only observation is admitted')
        return None

    def release_admission(self, observation, state, now):
        value = observation.get('start_refusal')
        need(type(value) is dict and value.get('schema') == DOMAIN+'.observation'
             and value.get('validated') is True
             and value.get('binding') == state.get('start_refusal_binding')
             and value.get('binding', {}).get('schema') == DOMAIN+'.bound-record'
             and value['binding'].get('attempt_id') == self.manifest['attempt_id']
             and all(value.get(k) is True for k in (
                 'current_fixed_markers_absent', 'current_app_process_rechecked',
                 'current_owned_workers_absent', 'original_handoff_absent', 'outer_ui_release_only'))
             and all(value.get(k) is False for k in (
                 'business_task_created', 'business_success_claimed', 'cleanup_authorized',
                 'input_authorized', 'start_permission_restored', 'automatic_retry_authorized',
                 'historical_input_authority_extended')),
             'complete no-authority release-only observation required')
        began, at, deadline = (value.get(k) for k in (
            'observation_started_host_monotonic', 'observed_host_monotonic', 'deadline_host_monotonic'))
        need(all(finite(t) for t in (began, at, deadline, now))
             and 0 <= began <= at <= now < deadline == began + WINDOW_SECONDS,
             'release-only current observation is stale')
        need(state.get('business_task_id') is None and state.get('general_task_id') is None
             and state.get('business_start_observed') is False
             and state.get('general_start_observed') in (None, False), 'business appeared after rejection')
        return value
