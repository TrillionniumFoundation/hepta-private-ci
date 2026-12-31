"""Read-only original NPU business receipts and recurrent-state joins.

No phone, configuration write, model execution, input, or cleanup authority.
CPU replay is a separate explicit caller using the pinned authored reference.
"""
import hashlib
import json
import math
import re
import struct

PROFILE = 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
GPU_PROFILE = 'hepta-hcsn-razr-edit1-gles'
CHECKPOINT = 'cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
FEATURE_ABI = 'hepta.razr.hcsn.features32.v1'
ARCHITECTURE = 'hepta.razr.hcsn-renewal.v1'
BACKEND = 'Qualcomm-HTP-QNN237-FP16-retire-drain'
PROVIDER = 'qnn-htp-private-2.37-retire-drain'
NATIVE_SCHEMA = 'hepta.hcsn-qnn-native-retire-drain.v1'
NATIVE_SHA = '05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922'
ARTIFACT_SHA = '48a9ca6df5969225ec6ca889d9f3a8b6ff031c292b10345aa2617b93e1c1f653'
GPU_RUNTIME = dict(schema='hepta.local-runtime.hcsn.v1', model_profile=GPU_PROFILE,
    compute='gpu', checkpoint_sha256=CHECKPOINT, edit_epoch=1, feature_abi=FEATURE_ABI,
    input_features=32, state_values=64, output_heads=28, worker_threads=1)
NPU_RUNTIME = dict(GPU_RUNTIME, schema='hepta.local-runtime.hcsn-npu-business.v1',
    model_profile=PROFILE, compute='npu', provider=PROVIDER, native_schema=NATIVE_SCHEMA,
    native_library_sha256=NATIVE_SHA, artifact_manifest_sha256=ARTIFACT_SHA,
    cancellation_mode='retire-and-drain')
HIA = dict(schema='hepta.native-hia-npu-business-provider.v1',
    core_sha256='c70f2f382bfb773e1e20966c85cfda3415303a6f57f4bf0be1959957f022b9ad',
    library_sha256='5b49f47f64354641ab18527358d4c5f82b3f69a345a6253bf8c25b4cc4ad415a',
    loaded_code_sha256='a7577f606a6b2dff04a95147f583586dbbf1f9002c3ae997c9def92114cd0adc',
    guard_present=True, model_rewritten_in_hia=False, numeric_state_committed=False,
    grants_action_authority=False)


def need(ok, why):
    if not ok:
        raise ValueError('HCSN_NPU_BUSINESS_' + why)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def exact(value, expected, why):
    need(type(value) is dict and all(k in value and same(value[k], v)
         for k, v in expected.items()), why)


def integer(value, why, minimum=0):
    need(type(value) is int and value >= minimum, why)
    return value


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def sha(raw):
    need(type(raw) is bytes, 'ORIGINAL_BYTES_REQUIRED')
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 1048576, 'BOUNDED_ORIGINAL_JSON')
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'DUPLICATE_JSON_KEY')
            out[key] = value
        return out
    out = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=pairs,
        parse_constant=lambda _: need(False, 'NONFINITE_JSON'))
    need(type(out) is dict, 'ORIGINAL_OBJECT')
    return out


def runtime_configuration(value):
    expected = NPU_RUNTIME if type(value) is dict and value.get('model_profile') == PROFILE else GPU_RUNTIME
    need(type(value) is dict and set(value) == set(expected) and same(value, expected),
         'EXACT_CLOSED_RUNTIME_SCHEMA')
    return value


def admitted(profile, compute, target, user, mode):
    return (type(profile) is str and type(compute) is str and type(user) is int
        and user == 10 and mode == 'general' and ((profile == GPU_PROFILE and compute == 'gpu')
        or (profile == PROFILE and compute == 'npu' and target == 'com.philkes.notallyx')))


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def vector(value, size, bounded=False):
    need(type(value) is list and len(value) == size, 'TENSOR_EXTENT')
    for item in value:
        need(type(item) in (int, float) and math.isfinite(item) and f32(item) == item
             and (not bounded or 0 <= item <= 1), 'FINITE_EXACT_F32_TENSOR')
    return value


def packed(value):
    return struct.pack('<' + 'f' * len(value), *value)


def float_sha(value):
    return sha(packed(value))


def numeric(value, session=False):
    keys = ('features', 'parent_state', 'next_state', 'heads') if session else ('features', 'state_before', 'state_after', 'heads')
    hashes = ('features_sha256', 'parent_state_sha256', 'next_state_sha256', 'heads_sha256') if session else ('input_sha256', 'state_before_sha256', 'state_after_sha256', 'heads_sha256')
    need(type(value) is dict, 'NUMERIC_RECORD')
    values = [vector(value.get(k), n, bounded) for k, n, bounded in zip(keys, (32, 64, 64, 28), (True, True, True, False))]
    for key, valueset in zip(hashes, values):
        need(value.get(key) == float_sha(valueset), 'TENSOR_HASH_' + key)
    need(values[0][31] == 1, 'BIAS_ONE')
    return values


def native_common(value, kind, identity, deadline, task_deadline, last_call):
    exact(value, dict(schema=NATIVE_SCHEMA, kind=kind, cancellation_mode='retire-and-drain',
        signal_abort_enabled=False, deadline_guarantees_call_return=False, passed=True, error=None,
        uid=identity['uid'], euid=identity['uid'], pid=identity['pid'], owner_tid=identity['tid'],
        caller_tid=identity['tid'], handle_id=identity['handle'], task_deadline_ms=task_deadline,
        active_call=False, compute='npu', provider=PROVIDER, clock='CLOCK_BOOTTIME-ms',
        model_state_committed=False, action_dispatched=False, cpu_fallback=False,
        production_provider_qualified=False, weights_sha256=CHECKPOINT, edit_epoch=1,
        parameter_count=4092, quantization='fp32-weights-to-fp16-rne-stable-sigmoid-v1'), 'NATIVE_IDENTITY_' + kind)
    call = integer(value.get('call_id'), 'CALL_ID')
    need(call > last_call if kind != 'close' else call >= last_call, 'NATIVE_CALL_ORDER')
    start = integer(value.get('started_ms'), 'NATIVE_START')
    end = integer(value.get('finished_ms'), 'NATIVE_FINISH')
    op = integer(value.get('operation_deadline_ms'), 'NATIVE_OPERATION_DEADLINE')
    need(start <= end and op <= task_deadline, 'NATIVE_INTERVAL')
    if kind != 'close':
        need(op == deadline and 0 < op <= task_deadline and end < op, 'ORIGINAL_OPERATION_DEADLINE')
        exact(value, dict(phase='ready', deadline_expired=False, cancel_requested=False), 'NATIVE_LIVE_RETURN')
    else:
        need(value.get('phase') == 'closed', 'NATIVE_CLOSED')
    return call, start, end


def native_step(value, tensors):
    x, parent, state, heads = tensors
    exact(value, dict(features_f32_le_hex=packed(x).hex(), parent_f32_le_hex=packed(parent).hex(),
        values_f32_le_hex=packed(state + heads).hex(), deadline_satisfied=True,
        cancelled_result=False, npu_graph_executed=True, graph_execute_rc=0), 'SAME_NATIVE_CALL_TENSORS')
    ms = value.get('host_execute_ms')
    need(type(ms) in (int, float) and math.isfinite(ms) and ms >= 0, 'ACTUAL_EXECUTE_INTERVAL')
    profile = value.get('execute_profile')
    exact(profile, dict(complete=True, nested_times_summed=False), 'COMPLETE_EXECUTION_PROFILE')
    events = profile.get('events')
    need(type(events) is list and 0 < len(events) <= 2048 and type(profile.get('event_count')) is int
         and profile['event_count'] == len(events), 'PROFILE_EVENT_INVENTORY')
    ids, times = set(), []
    for event in events:
        need(type(event) is dict, 'PROFILE_EVENT')
        ident = integer(event.get('id'), 'PROFILE_ID')
        depth = integer(event.get('depth'), 'PROFILE_DEPTH')
        typ = integer(event.get('type'), 'PROFILE_TYPE')
        unit = integer(event.get('unit'), 'PROFILE_UNIT')
        val = integer(event.get('value'), 'PROFILE_VALUE')
        need(ident not in ids and depth <= 8 and 'identifier' in event and
             (event['identifier'] is None or type(event['identifier']) is str), 'PROFILE_EVENT_IDENTITY')
        ids.add(ident)
        if typ == 3004 and unit == 1 and val > 0:
            times.append(val)
    need(times and same(profile.get('accelerator_us'), times) and
         type(profile.get('positive_3004_count')) is int and profile['positive_3004_count'] == len(times),
         'ACTUAL_POSITIVE_HTP_3004')


def hia(value, steps):
    exact(value, dict(HIA, attempted_npu_forwards=steps, input_guard_calls=2 * steps,
         output_guard_calls=2 * steps), 'ACTUAL_HIA_INPUT_OUTPUT_COUNTS')


def validate_records(records, context, policy, macro):
    """Verify fixed Notes numeric originals; caller must retain original business gates.

    records maps explicit roles to unmodified UTF-8 bytes. Context is supplied by
    the independently verified task/owner/runtime and installed-APK binding.
    """
    need(type(records) is dict and type(context) is dict, 'ORIGINAL_RECORD_SET')
    count = policy.get('actual_npu_forward_calls') if type(policy) is dict else None
    need(type(count) is int and count == 12, 'TWELVE_CURRENT_NOTES_FORWARDS')
    roles = {'ready', 'open', 'open_native', 'probe', 'probe_native', 'cleanup', 'session_cleanup', 'native_cleanup'}
    roles |= {kind + '_%06d' % i for i in range(1, count + 1) for kind in ('forward', 'session', 'native')}
    need(set(records) == roles, 'COMPLETE_EXACT_NPU_ORIGINALS_NO_GPU_SUBSTITUTE')
    values = {k: decode(v) for k, v in records.items()}
    b, generation = context['binding'], context['worker_generation']
    need(re.fullmatch('[0-9a-f]{32}', generation or '') is not None and
         re.fullmatch('[0-9a-f]{32}', b.get('task_id', '')) is not None and
         digest(context.get('apk_sha256')) and digest(b.get('runtime_config_sha256')),
         'BOUND_TASK_WORKER_APK')
    task_deadline = integer(b.get('original_work_deadline'), 'TASK_DEADLINE', 1)
    model = dict(task_id=b['task_id'], worker_generation=generation,
        runtime_generation=b['runtime_generation'], runtime_config_sha256=b['runtime_config_sha256'],
        model_profile=PROFILE, model_sha256=CHECKPOINT, edit_epoch=1, architecture=ARCHITECTURE,
        feature_abi=FEATURE_ABI, input_features=32, state_values=64, output_heads=28,
        compute='npu', backend=BACKEND, cpu_fallback=False, gpu_used=False,
        cancellation_mode='retire-and-drain', host_selector_required=False,
        deadline_guarantees_call_return=False, process_started=False, created_android_window=False,
        grants_action_authority=False, owner_sha256=b['owner_sha256'], display_id=b['display_id'],
        display_lease_sha256=context['display_lease_sha256'], background_generation=b['generation'],
        package_name='com.philkes.notallyx', original_task_deadline_elapsed_ms=task_deadline)
    need(type(b['display_id']) is int and b['display_id'] > 1 and b.get('owner_uid') == 10481,
         'ORDINARY_APP_OWNED_VIRTUAL_DISPLAY')
    thread = integer(values['ready'].get('owner_thread_id'), 'JAVA_OWNER_THREAD', 1)
    model['owner_thread_id'] = thread
    for role in ['ready', 'cleanup'] + ['forward_%06d' % i for i in range(1, count + 1)]:
        exact(values[role], dict(model, schema='hepta.hcsn-npu-business-model-evidence.v1',
             npu_execution_observed=True), 'BUSINESS_MODEL_IDENTITY_' + role)
    session = dict(model, schema='hepta.hcsn-npu-business-session.v1', provider=PROVIDER,
        selected_numeric_backend_for_business=True, numeric_state_committed_by_provider=False,
        gpu_forward_calls=0, app_uid=b['owner_uid'], native_library_sha256=NATIVE_SHA,
        artifact_manifest_sha256=ARTIFACT_SHA, native_component_schema=NATIVE_SCHEMA,
        native_component_does_not_qualify_application=True, installed_apk_sha256=context['apk_sha256'],
        app_process_name='org.trillionnium.hepta.local')
    pid = integer(values['open'].get('app_pid'), 'APP_PID', 1)
    session['app_pid'] = pid
    for role in ['open', 'probe', 'session_cleanup'] + ['session_%06d' % i for i in range(1, count + 1)]:
        exact(values[role], session, 'ORDINARY_APP_SESSION_IDENTITY_' + role)
    nopen = values['open_native']
    identity = dict(uid=b['owner_uid'], pid=pid,
        tid=integer(nopen.get('owner_tid'), 'NATIVE_OWNER_TID', 1),
        handle=integer(nopen.get('handle_id'), 'OPAQUE_HANDLE', 1))
    ready, opened, probe = values['ready'], values['open'], values['probe']
    private_prefix = None

    def link(ref, role, name):
        nonlocal private_prefix
        need(type(ref) is dict and type(ref.get('path')) is str and
             type(ref.get('bytes')) is int and ref['bytes'] == len(records[role]) and
             ref.get('sha256') == sha(records[role]), 'SAME_ORIGINAL_REFERENCE_' + role)
        relative = 'files/hcsn-model-runs-v1/' + generation + '/npu-business/' + name
        accepted = ['/data/user/0/org.trillionnium.hepta.local/', '/data/data/org.trillionnium.hepta.local/']
        found = [root for root in accepted if ref['path'] == root + relative]
        need(len(found) == 1 and (private_prefix is None or private_prefix == found[0]),
             'SAME_PRIVATE_WORKER_PATH_' + role)
        private_prefix = found[0]

    exact(ready, dict(stage='ready_after_actual_npu_probe', probe_state_committed=False), 'READY_STAGE')
    exact(opened, dict(stage='ready_after_actual_npu_probe', passed=True, probe_state_committed=False), 'SESSION_OPEN_STAGE')
    exact(probe, dict(stage='readiness_probe_completed', probe=True, state_committed=False), 'SEPARATE_PROBE')
    nested = ready.get('npu_business')
    exact(nested, session, 'READY_ORIGINAL_SESSION')
    link(nested.get('native_open'), 'open_native', 'OPEN.native.json')
    link(opened.get('native_open'), 'open_native', 'OPEN.native.json')
    link(nested.get('readiness_probe'), 'probe', 'PROBE.json')
    link(opened.get('readiness_probe'), 'probe', 'PROBE.json')
    link(probe.get('native'), 'probe_native', 'PROBE.native.json')
    deadline = integer(ready.get('request_deadline_elapsed_ms'), 'OPEN_OPERATION_DEADLINE', 1)
    need(deadline <= task_deadline and opened.get('operation_deadline_elapsed_ms') == deadline
         and probe.get('operation_deadline_elapsed_ms') == deadline, 'OPEN_SAME_DEADLINE')
    call, start, end = native_common(nopen, 'open', identity, deadline, task_deadline, -1)
    exact(nopen, dict(core_api=[2, 27, 0], backend_api=[5, 37, 0], system_api=[1, 4, 0],
         backend_id=6, build_id='v2.37.0.250724175447_124859', graph_nodes=174,
         graph_tensors=212), 'EXACT_FULL_HTP_GRAPH')
    capabilities = nopen.get('signal_capabilities')
    need(type(capabilities) is dict and capabilities.get('checked') is True and
         type(capabilities.get('raw_rc')) is list and len(capabilities['raw_rc']) == 3,
         'ORIGINAL_SIGNAL_CAPABILITIES')
    for name, rc in zip(('abort', 'finalize', 'execute'), capabilities['raw_rc']):
        need(type(rc) is int and rc in (0, 1000) and type(capabilities.get(name)) is bool
             and capabilities[name] == (rc == 0), 'SIGNAL_CAPABILITY_RC_' + name)
    libraries = nopen.get('loaded_paths')
    names = {'libQnnHtp.so', 'libQnnSystem.so', 'libQnnHtpPrepare.so', 'libQnnHtpV79Stub.so'}
    need(type(libraries) is list and len(libraries) == 4 and len(set(libraries)) == 4 and
         all(type(p) is str and re.fullmatch(r'/data/app/(?:[A-Za-z0-9_~=+.-]+/)?org\.trillionnium\.hepta\.local-[A-Za-z0-9_~=+.-]+/lib/arm64/[A-Za-z0-9.]+', p)
             for p in libraries) and {p.rsplit('/', 1)[1] for p in libraries} == names and
         len({p.rsplit('/', 1)[0] for p in libraries}) == 1, 'EXACT_INSTALLED_QNN_LIBRARY_INVENTORY')
    exact(nopen.get('finalize_profile'), dict(complete=True), 'FINALIZE_PROFILE_COMPLETE')
    tensors = numeric(probe.get('numeric'), True)
    need(tensors[0] == [0] * 31 + [1] and tensors[1] == [.5] * 64, 'PROBE_HAS_SEPARATE_INITIAL_STATE')
    pc, ps, pe = native_common(values['probe_native'], 'step', identity, deadline, task_deadline, call)
    need(pc == call + 1 and end <= ps, 'OPEN_PROBE_NATIVE_ORDER')
    native_step(values['probe_native'], tensors)
    previous = integer(ready.get('ready_elapsed_ms'), 'READY_TIME')
    rb = integer(ready.get('began_elapsed_ms'), 'READY_BEGIN')
    ob = integer(opened.get('began_elapsed_ms'), 'SESSION_BEGIN')
    oe = integer(opened.get('ready_elapsed_ms'), 'SESSION_READY')
    need(rb <= ob <= start <= end <= ps <= pe <= oe <= previous < deadline, 'SAME_CALL_READINESS_TIMES')
    hia(ready.get('native_hia_tensor_guard'), 1)
    hia(opened.get('native_hia_tensor_guard'), 1)
    call = pc
    outputs, native_durations = [], []
    for sequence in range(1, count + 1):
        suffix = '%06d' % sequence
        outer, inner, native = (values[k + '_' + suffix] for k in ('forward', 'session', 'native'))
        exact(outer, dict(stage='npu_business_forward_completed', sequence=sequence,
             state_committed_by_this_provider=False), 'BUSINESS_FORWARD_SEQUENCE')
        exact(inner, dict(stage='business_forward_completed', sequence=sequence, probe=False), 'NON_PROBE_BUSINESS_FORWARD')
        link(outer.get('npu_business_forward'), 'session_' + suffix, 'FORWARD-' + suffix + '.json')
        link(inner.get('native'), 'native_' + suffix, 'FORWARD-' + suffix + '.native.json')
        a, z = numeric(outer.get('numeric')), numeric(inner.get('numeric'), True)
        need(same(a, z), 'OUTER_SESSION_EXACT_TENSORS')
        op = integer(outer.get('request_deadline_elapsed_ms'), 'FORWARD_OPERATION_DEADLINE', 1)
        need(op == inner.get('operation_deadline_elapsed_ms') <= task_deadline, 'SAME_FORWARD_DEADLINE')
        nc, ns, ne = native_common(native, 'step', identity, op, task_deadline, call)
        need(nc == call + 1, 'NO_UNRECORDED_NATIVE_FORWARD')
        native_step(native, a)
        os, oe = integer(outer.get('began_elapsed_ms'), 'FORWARD_BEGIN'), integer(outer.get('completed_elapsed_ms'), 'FORWARD_END')
        ins, ine = integer(inner.get('began_elapsed_ms'), 'SESSION_FORWARD_BEGIN'), integer(inner.get('completed_elapsed_ms'), 'SESSION_FORWARD_END')
        need(previous <= os <= ins <= ns <= ne <= ine <= oe < op, 'ACTUAL_FORWARD_NATIVE_BRACKET')
        hia(outer.get('native_hia_tensor_guard'), sequence + 1)
        hia(inner.get('native_hia_tensor_guard'), sequence + 1)
        ref = outer['npu_business_forward']
        exact(ref, dict(compute='npu', sequence=sequence, operation_deadline_elapsed_ms=op,
             features_sha256=float_sha(a[0]), parent_state_sha256=float_sha(a[1]),
             next_state_sha256=float_sha(a[2]), heads_sha256=float_sha(a[3])), 'FORWARD_LEDGER_REFERENCE')
        rf = integer(ref.get('completed_elapsed_ms'), 'FORWARD_REFERENCE_FINISH')
        need(ine <= rf <= oe and rf < op, 'FORWARD_REFERENCE_COMPLETED_BEFORE_RETURN')
        outputs.append(dict(sequence=sequence, tensors=a, reference=ref, deadline=op,
            began=os, completed=oe, native=native, outer=outer, session=inner))
        native_durations.append(ne - ns)
        previous, call = oe, nc
    ledger_result = validate_ledger(policy, macro, b, outputs)
    validate_effect_links(policy, context['workflow_raw'], context['action_raws'])
    clean, sclean, nclean = (values[k] for k in ('cleanup', 'session_cleanup', 'native_cleanup'))
    exact(clean, dict(stage='npu_business_cleanup_completed', initialization_attempted=True,
        npu_ready_observed=True, native_cleanup_known=True, forward_count=count, gpu_forward_count=0,
        process_exit_observed=False, model_slot_release_permitted_by_cleanup=True), 'OUTER_CLEANUP')
    exact(sclean, dict(stage='business_cleanup_completed', cleanup_known=True,
        native_allocation_attempted=True, forward_count=count, native_cancel=None), 'SESSION_CLEANUP')
    link(clean.get('npu_business_cleanup'), 'session_cleanup', 'CLEANUP.json')
    link(sclean.get('native_cleanup'), 'native_cleanup', 'CLEANUP.native.json')
    _, cs, ce = native_common(nclean, 'close', identity, 0, task_deadline, call)
    exact(nclean.get('cleanup'), dict(all_released=True, active_call_returned=True, cancel_drained=True), 'REAL_DRAIN_AND_CLOSE')
    resources = nclean['cleanup'].get('resources')
    need(type(resources) is dict and set(resources) == {'signal', 'profile', 'context', 'device', 'backend', 'log', 'libraries', 'environment'}
         and resources['signal'] is None, 'NULL_SIGNAL_RESOURCE_SET')
    for name, result in resources.items():
        if name == 'libraries':
            need(type(result) is list and len(result) == 4 and all(x is None or type(x) is int and x == 0 for x in result), 'LIBRARIES_RELEASED')
        else:
            need(result is None or type(result) is int and result == 0, 'RELEASED_RESOURCE_' + name)
    se, outer_end = integer(sclean.get('ended_elapsed_ms'), 'SESSION_CLEANUP_END'), integer(clean.get('ended_elapsed_ms'), 'OUTER_CLEANUP_END')
    need(previous <= cs <= ce <= se <= outer_end, 'REAL_CLOSE_AFTER_FINAL_NATIVE_RESULT')
    hia(sclean.get('native_hia_tensor_guard'), count + 1)
    hia(clean.get('native_hia_tensor_guard'), count + 1)
    need(context.get('cleanup_sha256') == sha(records['cleanup']), 'TASK_TO_NPU_CLEANUP_RAW_SHA')
    return dict(schema='hepta.npu-business-numeric-chain-verification.v1', verified=True,
        model_profile=PROFILE, model_sha256=CHECKPOINT, worker_generation=generation,
        task_id=b['task_id'], app_uid=identity['uid'], app_pid=pid, native_owner_tid=identity['tid'],
        original_handle=identity['handle'], business_npu_forwards=count, readiness_probe_forwards=1,
        non_bias_business_forwards=sum(any(x != 0 for x in row['tensors'][0][:31]) for row in outputs),
        state_ledger=ledger_result, native_duration_ms=native_durations, cleanup_sha256=context['cleanup_sha256'],
        native_cleanup_sha256=sha(records['native_cleanup']), cpu_reference_replay_performed=False,
        gpu_backend_used=False, host_selector_used=False, hard_cancellation_qualified=False,
        evidence_grants_action_or_cleanup_authority=False)


def validate_ledger(policy, macro, binding, outputs):
    exact(policy, dict(schema='hepta.hcsn-npu-note-workflow-policy.v1', checkpoint_sha256=CHECKPOINT,
        edit_epoch=1, model_run_id=binding['parent_model_run_id'], phase_decisions=6,
        actual_gpu_forward_calls=0, actual_npu_forward_calls=12, independently_verified_inputs=5,
        terminal_goal_verified=True, old_llm_used=False, external_model_used=False,
        general_language_model_claimed=False), 'NPU_POLICY_DOMAIN')
    ledger = policy.get('npu_state_ledger')
    exact(ledger, dict(schema='hepta.hcsn-npu-business-state-ledger.v1', task_id=binding['task_id'],
        model_run_id=binding['parent_model_run_id'], checkpoint_sha256=CHECKPOINT,
        initial_state=[.5] * 64, initial_state_sha256=float_sha([.5] * 64), forward_count=12,
        decision_count=6, state_commit_count=5, terminal_goal_committed=True, retired=False,
        original_task_deadline_elapsed_ms=binding['original_work_deadline'], probe_state_committed=False,
        gpu_state_used=False, grants_action_authority=False), 'INDEPENDENT_NPU_STATE_LEDGER')
    events = ledger.get('events')
    need(type(events) is list and len(events) == 29, 'LEDGER_EVENT_EXTENT')
    numeric_events = [e for e in policy.get('events', []) if type(e) is dict and e.get('kind') == 'actual_hcsn_numeric_candidate']
    need(len(numeric_events) == 12, 'POLICY_LEDGER_FORWARD_EXTENT')
    state, cursor, commit_count = [.5] * 64, 0, 0
    roles = ['CREATE', 'CREATE', 'TITLE', 'BODY', 'REOPEN', 'FINISH']
    head_by_role = dict(CREATE=21, TITLE=22, BODY=22, REOPEN=21, FINISH=23, OBSERVE=20)
    choices, decisions = [], []
    for decision, role in enumerate(roles, 1):
        begin, first, second, selected = events[cursor:cursor + 4]
        purpose = 'macro' if decision == 1 else 'terminal_goal' if decision == 6 else 'typed_effect'
        a, z = outputs[2 * decision - 2:2 * decision]
        p, q = numeric_events[2 * decision - 2:2 * decision]
        exact(begin, dict(kind='begin_decision', decision=decision, purpose=purpose,
            parent_state_sha256=float_sha(state), observation_id=p['observation_id'],
            graph_sha256=p['graph_sha256'], original_deadline_elapsed_ms=a['deadline']), 'ORIGINAL_DECISION_BEGIN')
        need(a['deadline'] == z['deadline'] and a['tensors'][1] == z['tensors'][1] == state,
             'RECURSION_USES_ONLY_LAST_COMMITTED_NPU_PARENT')
        candidates = []
        scores = []
        for row, event, le, candidate_role in ((a, p, first, role), (z, q, second, 'OBSERVE')):
            head = head_by_role[candidate_role]
            exact(event, dict(task_id=binding['task_id'], candidate_role=candidate_role,
                observation_id=begin['observation_id'], graph_sha256=begin['graph_sha256'],
                checkpoint_sha256=CHECKPOINT, edit_epoch=1, selected_head_index=head,
                abstain_head_index=27, original_deadline_elapsed_ms=row['deadline'],
                grants_input_authority=False, same_parent_state_for_all_candidates=True), 'POLICY_CURRENT_CANDIDATE')
            for key, valueset in zip(('features', 'parent_state', 'next_state', 'heads'), row['tensors']):
                need(event.get(key) == valueset, 'POLICY_EXACT_NATIVE_TENSOR_' + key)
            exact(le, dict(kind='npu_candidate', decision=decision, selected_head_index=head,
                abstain_head_index=27, state_committed=False), 'LEDGER_NATIVE_CANDIDATE')
            need(same(le.get('forward'), row['reference']) and same(event.get('npu_business_forward'), row['reference']),
                 'NATIVE_REFERENCE_TO_LEDGER_AND_POLICY')
            score = f32(row['tensors'][3][head] - row['tensors'][3][27])
            need(type(event.get('score')) in (float, int) and not isinstance(event['score'], bool)
                 and event['score'] == score, 'EXACT_F32_HEAD_SCORE')
            scores.append(score)
            candidates.append(le)
        score, other = scores
        margin = f32(score - other)
        need(p.get('selected') is True and 'selected' not in q and score > other and
             p.get('margin') == margin and p.get('minimum_score') == .5 and
             p.get('minimum_margin') == f32(.1), 'ORIGINAL_UNIQUE_WINNER')
        lower, lower_margin = score - .04, margin - .08
        need(lower >= .5 and lower_margin >= f32(.1), 'FP16_CONDITIONAL_ACTION_MARGIN')
        exact(selected, dict(kind='selected_npu_candidate', decision=decision, purpose=purpose,
            forward_sequence=a['sequence'], candidate=first, score=float(score), margin=float(margin),
            state_committed=False, grants_input_authority=False), 'SELECTED_EXACT_NPU_CANDIDATE')
        exact(selected.get('fp16_margin'), dict(head_absolute_comparison_budget=.02,
            score_lower_under_budget=lower, margin_lower_under_budget=lower_margin,
            minimum_score=.5, minimum_margin=float(f32(.1)), conditional_on_error_budget=True,
            universal_error_bound_claimed=False), 'FP16_MARGIN_DECLARATION')
        choices.append(selected)
        cursor += 4
        if decision != 1:
            commit = events[cursor]
            exact(commit, dict(kind='terminal_goal_committed' if decision == 6 else 'typed_effect_committed',
                decision=decision, forward_sequence=a['sequence'], parent_state_sha256=float_sha(state),
                committed_state_sha256=float_sha(a['tensors'][2]), candidate=selected,
                state_source='actual_npu_return', grants_action_authority=False,
                original_task_deadline_elapsed_ms=binding['original_work_deadline'],
                decision_deadline_elapsed_ms=a['deadline']), 'COMMIT_SAME_SELECTED_NATIVE_RETURN')
            when = integer(commit.get('commit_linearized_elapsed_ms'), 'COMMIT_LINEARIZATION_TIME')
            need(z['completed'] <= when < binding['original_work_deadline'], 'COMMIT_BEFORE_ORIGINAL_TASK_DEADLINE')
            if decision != 6:
                exact(commit, dict(original_effect_gate_precedes_ledger=True), 'ORIGINAL_TYPED_EFFECT_GATE')
                need(digest(commit.get('accepted_dispatch_sha256')) and digest(commit.get('effect_receipt_sha256'))
                     and digest(commit.get('effect_graph_sha256')) and
                     type(commit.get('effect_observation_id')) is str and
                     commit['effect_observation_id'] != begin['observation_id'], 'INDEPENDENT_EFFECT_IDENTITIES')
            else:
                exact(commit, dict(original_complete_workflow_gate_precedes_ledger=True), 'ORIGINAL_GOAL_GATE')
                need(digest(commit.get('original_terminal_sha256')), 'ORIGINAL_TERMINAL_HASH')
            state = a['tensors'][2]
            commit_count += 1
            cursor += 1
        decisions.append(dict(decision=decision, selected_forward=a['sequence'], purpose=purpose,
            state_committed=decision != 1, parent_sha256=float_sha(a['tensors'][1]),
            score=score, margin=margin, conditional_score_lower=lower, conditional_margin_lower=lower_margin))
    need(cursor == len(events) and ledger.get('committed_state') == state and
         ledger.get('committed_state_sha256') == policy.get('state_sha256') == float_sha(state), 'FINAL_NPU_COMMITTED_STATE')
    early = macro.get('npu_state_ledger')
    need(type(early) is dict, 'ORIGINAL_MACRO_NONCOMMIT_LEDGER')
    expected_early = dict(ledger, committed_state=[.5] * 64,
        committed_state_sha256=float_sha([.5] * 64), forward_count=2, decision_count=1,
        state_commit_count=0, terminal_goal_committed=False, events=events[:4])
    need(same(early, expected_early), 'MACRO_IS_EXACT_NONCOMMIT_PREFIX')
    need(same(macro.get('actual_numeric_selection'), numeric_events[0]), 'MACRO_ORIGINAL_SELECTION')
    return dict(decisions=decisions, forward_count=12, typed_effect_commits=4,
        terminal_goal_commits=1, probe_committed=False, macro_committed=False,
        final_state_sha256=float_sha(state), commit_after_decision_deadline_allowed_only_with_live_task=True)


def object_slice(raw, keys):
    """Extract JSON object bytes including their original number formatting/order."""
    decode(raw)
    text = raw.decode('utf-8')
    decoder = json.JSONDecoder()
    pos = len(text) - len(text.lstrip())
    def ws(at):
        while at < len(text) and text[at] in ' \t\r\n':
            at += 1
        return at
    for wanted in keys:
        pos = ws(pos)
        if type(wanted) is int:
            need(text[pos] == '[' and wanted >= 0, 'RAW_ARRAY_PATH')
            pos = ws(pos + 1)
            for _ in range(wanted):
                _, end = decoder.raw_decode(text, pos)
                end = ws(end)
                need(text[end] == ',', 'RAW_ARRAY_INDEX')
                pos = ws(end + 1)
        else:
            need(type(wanted) is str and text[pos] == '{', 'RAW_OBJECT_PATH')
            pos = ws(pos + 1)
            found = False
            while text[pos] != '}':
                name, end = decoder.raw_decode(text, pos)
                colon = ws(end)
                need(type(name) is str and text[colon] == ':', 'RAW_MEMBER')
                begin = ws(colon + 1)
                _, end = decoder.raw_decode(text, begin)
                if name == wanted:
                    pos, found = begin, True
                    break
                pos = ws(end)
                need(text[pos] in ',}', 'RAW_MEMBER_END')
                if text[pos] == ',':
                    pos = ws(pos + 1)
            need(found, 'RAW_MEMBER_MISSING')
    obj, end = decoder.raw_decode(text, pos)
    need(type(obj) is dict, 'RAW_OBJECT_REQUIRED')
    return text[pos:end].encode('utf-8')


def original_terminal_bytes(raw):
    """onTerminal appends hcsn_policy only after hashing the original workflow."""
    obj = decode(raw)
    need(list(obj)[-1] == 'hcsn_policy', 'ORIGINAL_LAST_APPENDED_POLICY')
    text = raw.decode('utf-8')
    need(text == text.strip(), 'ORIGINAL_COMPACT_WORKFLOW_BYTES')
    decoder, pos, previous_end = json.JSONDecoder(), 1, None
    while True:
        while text[pos].isspace():
            pos += 1
        key, end = decoder.raw_decode(text, pos)
        colon = end
        while text[colon].isspace():
            colon += 1
        need(text[colon] == ':', 'WORKFLOW_MEMBER_COLON')
        begin = colon + 1
        while text[begin].isspace():
            begin += 1
        _, end = decoder.raw_decode(text, begin)
        if key == 'hcsn_policy':
            need(previous_end is not None and text[end:].strip() == '}', 'ONLY_LAST_POLICY_REMOVED')
            original = (text[:previous_end] + '}').encode('utf-8')
            expected = dict(obj)
            del expected['hcsn_policy']
            need(same(decode(original), expected), 'ORIGINAL_TERMINAL_RECONSTRUCTION')
            return original
        previous_end = end
        pos = end
        while text[pos].isspace():
            pos += 1
        need(text[pos] == ',', 'WORKFLOW_CONTINUATION')
        pos += 1


def validate_effect_links(policy, workflow_raw, action_raws):
    work = decode(workflow_raw)
    need(same(work.get('hcsn_policy'), policy) and type(action_raws) is list and len(action_raws) == 5,
         'ORIGINAL_WORKFLOW_POLICY_AND_FIVE_ACTIONS')
    all_events = policy['events']
    effects = [(i, v) for i, v in enumerate(all_events) if v.get('kind') == 'independent_effect_readback']
    need(len(effects) == 5 and all(v.get('child_index') == i for i, (_, v) in enumerate(effects, 1)), 'ORIGINAL_EFFECT_ORDER')
    ledger = policy['npu_state_ledger']['events']
    commits = [v for v in ledger if v.get('kind') == 'typed_effect_committed']
    need(len(commits) == 4, 'TYPED_EFFECT_COMMIT_COUNT')
    for commit, child_index in zip(commits, (1, 2, 3, 5)):
        event_index, effect = effects[child_index - 1]
        action = decode(action_raws[child_index - 1])
        expected_hash = sha(action_raws[child_index - 1])
        exact(action, dict(schema='hepta.general-app-action-attempt.v1', accepted=True,
            dispatch_attempted=True, physical_input=False, model_issued=False,
            actor_kind='tool_workflow', task_id=policy['npu_state_ledger']['task_id'],
            model_run_id=policy['model_run_id']), 'ORIGINAL_TYPED_ACTION')
        need('error' not in action and commit['accepted_dispatch_sha256'] == effect.get('accepted_dispatch_sha256')
             == expected_hash and effect.get('verified') is True and effect.get('numeric_state_committed') is True,
             'EFFECT_COMMITS_ORIGINAL_ACTION_RAW_SHA')
        raw_effect = object_slice(workflow_raw, ['hcsn_policy', 'events', event_index, 'actual_observation'])
        actual = decode(raw_effect)
        need(commit['effect_receipt_sha256'] == sha(raw_effect) and
             commit['effect_observation_id'] == actual.get('observation_id') and
             commit['effect_graph_sha256'] == actual.get('graph_sha256'), 'EXACT_INDEPENDENT_EFFECT_RAW')
        when = integer(commit.get('commit_linearized_elapsed_ms'), 'EFFECT_COMMIT_TIME')
        need(integer(action.get('finished_elapsed_ms'), 'ACTION_FINISH') <=
             integer(actual.get('started_elapsed_ms'), 'EFFECT_START') <=
             integer(actual.get('completed_elapsed_ms'), 'EFFECT_END') <= when, 'STATE_COMMITTED_ONLY_AFTER_EFFECT')
    need(effects[3][1].get('numeric_state_committed') is False, 'ORIGINAL_INTERNAL_BACK_NO_STATE_COMMIT')
    final = ledger[-1]
    need(final.get('kind') == 'terminal_goal_committed' and
         final.get('original_terminal_sha256') == sha(original_terminal_bytes(workflow_raw)),
         'ORIGINAL_TERMINAL_BEFORE_POLICY_APPENDED')
