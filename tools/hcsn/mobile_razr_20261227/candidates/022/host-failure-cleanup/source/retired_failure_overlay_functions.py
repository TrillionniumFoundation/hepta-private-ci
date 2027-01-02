"""Exact changed function blocks; apply unified patch to pinned parent."""

def _general_retired_owner_origin(data, state, identity, origin, origin_ref, terminal, terminal_ref, resource, resource_ref):
    """Same original stopped owner; this record never proves resource absence."""
    task = identity['task_id']
    original = identity['raw_journal']
    true_keys = ('owner_cleanup_requested', 'operation_retired', 'action_claim_drained',
        'cancellation_worker_drained', 'visual_capture_drained', 'permission_worker_drained',
        'model_task_cleanup_known', 'independent_current_absence_required')
    false_keys = ('broker_exit_claimed', 'provides_cleanup_proof', 'business_deadline_extended',
        'historical_cleanup_rewritten', 'grants_action_authority')
    fields = {'schema', 'task_id', 'generation', 'owner_uid', 'target_sha256', 'scope_sha256',
        'journal_sha256', 'runtime_generation', 'model_profile', 'boot_count', 'observed_elapsed_ms',
        'original_expires_elapsed_ms', 'permission_preparation_present', 'original_files'}
    need(type(origin) is dict and set(origin) == fields | set(true_keys) | set(false_keys)
         and all(origin.get(k) is True for k in true_keys)
         and all(origin.get(k) is False for k in false_keys)
         and type(origin['permission_preparation_present']) is bool,
         'GeneralApp retired-owner origin fields or authority differ')
    _general_post_task(origin, task, 'hepta.general-app-retired-owner-origin.v1')
    _general_post_same_identity(origin, identity, scope=True)
    need(origin['journal_sha256'] == identity['journal_sha256']
         and type(origin['owner_uid']) is int and origin['owner_uid'] == original['owner_uid']
         and type(origin['boot_count']) is int and origin['boot_count'] == original['boot_count']
         and type(origin['observed_elapsed_ms']) is int
         and origin['observed_elapsed_ms'] >= original['created_elapsed_ms']
         and type(origin['original_expires_elapsed_ms']) is int
         and origin['original_expires_elapsed_ms'] == original['expires_elapsed_ms']
         and original['state'] == 'CLEANUP_UNKNOWN' and original['spawn_attempted'] is True
         and original['launch_attempted'] is True and type(original['display_id']) is int
         and original['display_id'] > 1, 'GeneralApp retired-owner original lease differs')
    need(type(origin['runtime_generation']) is str and re.fullmatch('[0-9a-f]{32}', origin['runtime_generation'])
         and type(origin['model_profile']) is str and 0 < len(origin['model_profile']) <= 160,
         'GeneralApp retired-owner runtime missing')
    need(terminal is not None and resource is not None and terminal_ref is not None and resource_ref is not None,
         'GeneralApp retired-owner original terminal pair missing')
    _general_post_task(terminal, task, 'hepta.general-app-task-terminal.v1')
    _general_post_same_identity(terminal, identity, owner=True)
    _general_post_task(resource, task, 'hepta.general-app-resource-terminal.v1')
    _general_post_same_identity(resource, identity, scope=True)
    need(terminal.get('cleanup_known') is False and resource.get('cleanup_known') is False
         and terminal.get('cancellation_worker_drained') is True
         and terminal.get('cancellation_worker_failed') is False
         and terminal.get('visual_capture_drained') is True
         and terminal.get('external_model_used') is False
         and resource.get('cancellation_worker_drained') is True
         and terminal.get('runtime_generation') == origin['runtime_generation']
         and terminal.get('model_profile') == origin['model_profile']
         and type(terminal.get('goal_verified')) is bool
         and type(resource.get('business_goal_verified')) is bool
         and terminal['goal_verified'] == resource['business_goal_verified']
         and type(terminal.get('physical_input_count')) is int and terminal['physical_input_count'] == 0
         and type(resource.get('physical_input_count')) is int and resource['physical_input_count'] == 0,
         'GeneralApp retired-owner workers/original business result differ')
    model = terminal.get('model_cleanup')
    model_fields = {'cleanup_known', 'process_started', 'process_exit_observed', 'exit_code',
                    'generation', 'task_id', 'receipt_valid', 'receipt_sha256'}
    need(type(model) is dict and set(model) == model_fields
         and model == resource.get('model_cleanup') == original.get('model_cleanup')
         and (model['generation'] is None or type(model['generation']) is str)
         and (model['receipt_sha256'] is None or type(model['receipt_sha256']) is str
              and re.fullmatch('[0-9a-f]{64}', model['receipt_sha256'])),
         'GeneralApp retired-owner original model cleanup changed')
    _general_post_model(model, task, True, data=data, state=state)
    refs = origin['original_files']
    names = {'RESULT.json', 'RESOURCE-RESULT.json'}
    if origin['permission_preparation_present']:
        names |= {'GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'}
    need(type(refs) is dict and set(refs) == names, 'GeneralApp retired-owner fixed original file set differs')
    consumed = []
    for name, ref in (('RESULT.json', terminal_ref), ('RESOURCE-RESULT.json', resource_ref)):
        need(refs[name] == {'bytes': ref['bytes'], 'sha256': ref['sha256']}
             and type(refs[name].get('bytes')) is int,
             'GeneralApp retired-owner original terminal bytes changed')
    if origin['permission_preparation_present']:
        base = 'files/general-app-v1/' + task + '/'
        values = []
        for name in ('GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'):
            value, ref = _general_post_file(data, base + name, True, 262144)
            need(refs[name] == {'bytes': ref['bytes'], 'sha256': ref['sha256']}
                 and type(refs[name].get('bytes')) is int,
                 'GeneralApp retired-owner permission original bytes changed')
            values.append(value)
            consumed.append(ref)
        start, end = values
        pair = (start.get('schema'), end.get('schema'))
        ordinary = pair == ('hepta.general-app-permission-start.v1', 'hepta.general-app-permission-terminal.v1')
        handoff = pair == ('hepta.general-app-permission-start.runtime-handoff.v1',
                           'hepta.general-app-permission-terminal.runtime-handoff.v1')
        need(ordinary or handoff, 'GeneralApp retired-owner permission schema pair differs')
        if ordinary:
            fields = {'controller_runtime_handoff', 'start_attempt_id', 'start_attempt_request_sha256',
                'runtime_handoff_observed', 'root_handoff_is_pending', 'serialized_evidence_is_authority',
                'runtime_handoff_initial', 'runtime_handoff_latest'}
            need(not (fields & set(start) or fields & set(end)),
                 'GeneralApp retired-owner legacy permission contains a handoff')
        _general_post_task(start, task, pair[0])
        _general_post_task(end, task, pair[1])
        _general_post_same_identity(start, identity, scope=True)
        _general_post_same_identity(end, identity, scope=True)
        need(all(type(start.get(k)) is str and start[k] == end.get(k) for k in
                 ('owner_sha256', 'authorization_sha256', 'owner_goal_sha256', 'preparation_id'))
             and start['owner_sha256'] == identity['owner_sha256']
             and start['authorization_sha256'] == original['authorization_sha256']
             and re.fullmatch('[0-9a-f]{64}', start['owner_goal_sha256'])
             and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', start['preparation_id']),
             'GeneralApp retired-owner permission owner differs')
        began, deadline, finished = start.get('started_elapsed_ms'), start.get('deadline_elapsed_ms'), end.get('finished_elapsed_ms')
        need(all(type(v) is int for v in (began, deadline, finished))
             and original['created_elapsed_ms'] <= began < deadline <= original['expires_elapsed_ms']
             and deadline - began <= 21500
             and type(end.get('started_elapsed_ms')) is int and end['started_elapsed_ms'] == began
             and type(end.get('deadline_elapsed_ms')) is int and end['deadline_elapsed_ms'] == deadline
             and began <= finished <= origin['observed_elapsed_ms'],
             'GeneralApp retired-owner permission original interval differs')
        need(end.get('worker_drained') is True and end.get('retired') is True
             and all(end.get(k) is False for k in ('permission_grant_supported', 'business_model_used',
                 'business_success_claimed', 'grants_action_authority'))
             and all(start.get(k) is False for k in ('permission_grant_supported', 'business_model_used',
                 'automatic_retry', 'controller_locator_is_authority')),
             'GeneralApp retired-owner permission worker not retired')
        if handoff:
            _general_retired_runtime_handoff(start, end, identity, origin, terminal, resource)
    return consumed

def _general_retired_runtime_handoff(start, end, identity, origin, terminal=None, resource=None):
    """Original stopped-owner records only; never a live permission or absence proof."""
    journal = identity['raw_journal']
    def keys(value, names):
        need(type(value) is dict and set(value) == set(names.split()),
             'GeneralApp retired handoff closed fields differ')
    def integer(value, name):
        v = value.get(name)
        need(type(v) is int and -9223372036854775808 <= v <= 9223372036854775807,
             'GeneralApp retired handoff integer differs: ' + name)
        return v
    def flag(value, name, expected):
        need(value.get(name) is expected, 'GeneralApp retired handoff flag differs: ' + name)
    def text(value, name):
        v = value.get(name)
        need(type(v) is str, 'GeneralApp retired handoff text differs: ' + name)
        return v
    keys(start, 'schema task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 target_sha256 scope_sha256 preparation_id started_elapsed_ms deadline_elapsed_ms owner_goal controller_ui_locator controller_locator_is_authority business_model_used permission_grant_supported automatic_retry controller_runtime_handoff start_attempt_id start_attempt_request_sha256 runtime_handoff_observed root_handoff_is_pending serialized_evidence_is_authority')
    keys(end, 'schema task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 target_sha256 scope_sha256 preparation_id started_elapsed_ms deadline_elapsed_ms preparation_completed worker_admitted worker_drained retired worker permission_grant_supported business_model_used business_success_claimed grants_action_authority error finished_elapsed_ms controller_runtime_handoff start_attempt_id start_attempt_request_sha256 runtime_handoff_observed runtime_handoff_initial runtime_handoff_latest serialized_evidence_is_authority')
    handoff_domain = 'same-owner-after-visible-bind.v1'
    need(text(start, 'controller_runtime_handoff') == text(end, 'controller_runtime_handoff') == handoff_domain
         and re.fullmatch('[0-9a-f]{32}', text(start, 'start_attempt_id'))
         and re.fullmatch('[0-9a-f]{64}', text(start, 'start_attempt_request_sha256'))
         and start['start_attempt_id'] == text(end, 'start_attempt_id')
         and start['start_attempt_request_sha256'] == text(end, 'start_attempt_request_sha256'),
         'GeneralApp retired handoff Start identity differs')
    for value, name, wanted in ((start, 'runtime_handoff_observed', False),
            (start, 'root_handoff_is_pending', True), (start, 'serialized_evidence_is_authority', False),
            (end, 'serialized_evidence_is_authority', False)):
        flag(value, name, wanted)
    need(type(end['runtime_handoff_observed']) is bool, 'GeneralApp retired handoff observed flag malformed')
    need(type(end.get('preparation_completed')) is bool and type(end.get('worker_admitted')) is bool
         and (end.get('error') is None or type(end.get('error')) is str),
         'GeneralApp retired handoff terminal types differ')

    wire = text(start, 'controller_ui_locator')
    need(len(wire.encode('utf-16-be')) // 2 <= 1700, 'GeneralApp retired handoff locator bound differs')
    parts = wire.split('|')
    domains = {
        'hepta.main-activity-start-locator.v1': ('main_activity_user_button', 8, False),
        'hepta.background-control-start-locator.v1': ('background_control_user_button', 11, True),
        'hepta.ordinary-main-vd-start-locator.v1': ('ordinary_main_vd_user_button', 11, True)}
    domain = domains.get(parts[0])
    need(domain is not None and len(parts) == domain[1] and parts[1] == domain[0],
         'GeneralApp retired handoff locator domain differs')
    need(all(re.fullmatch('0|[1-9][0-9]*', x) for x in parts[2:7]),
         'GeneralApp retired handoff locator integer form differs')
    uid, pid, task_id, display_id, captured = map(int, parts[2:7])
    need(10000 <= uid < 90000 and 0 < pid <= 2147483647 and 0 < task_id <= 2147483647
         and 0 <= display_id <= 2147483647 and 0 <= captured <= 9223372036854775807
         and (display_id > 1 if domain[2] else display_id in (0, 1))
         and re.fullmatch('[0-9a-f]{64}', parts[7]),
         'GeneralApp retired handoff locator values differ')
    if domain[2]:
        need(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', parts[8]),
             'GeneralApp retired handoff control generation differs')
        labels = []
        for encoded in parts[9:11]:
            need(re.fullmatch('[A-Za-z0-9_-]+', encoded), 'GeneralApp retired handoff label encoding differs')
            raw = base64.b64decode(encoded + '=' * ((-len(encoded)) % 4), altchars=b'-_', validate=True)
            value = raw.decode('utf-8', 'strict')
            need(base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii') == encoded
                 and 0 < len(value.encode('utf-16-be')) // 2 <= 256 and len(raw) <= 512
                 and all(ord(c) >= 32 and ord(c) != 127 for c in value),
                 'GeneralApp retired handoff label is not canonical')
            labels.append(value)
        need(labels[0].startswith('virtual:'), 'GeneralApp retired handoff virtual identity missing')
    component = 'org.trillionnium.hepta.local/org.trillionnium.hepta.local.' + (
        'BackgroundControlActivity' if parts[0] == 'hepta.background-control-start-locator.v1' else 'MainActivity')
    locator_sha = sha(wire.encode('utf-8'))
    need(uid == journal['owner_uid'] and parts[7] == identity['owner_sha256']
         and display_id != journal['display_id'] and captured <= journal['created_elapsed_ms']
         and identity['target']['package'] == 'ctrip.android.view'
         and integer(start, 'deadline_elapsed_ms') <= journal['expires_elapsed_ms'] - 30000,
         'GeneralApp retired handoff controller differs')
    goal = start.get('owner_goal')
    need(type(goal) is dict and goal.get('schema') == 'hepta.native-app-owner.v1'
         and goal.get('kind') == 'native_flight_results'
         and goal.get('package_name') == identity['target']['package']
         and goal.get('owner_sha256') == identity['owner_sha256']
         and goal.get('contract_sha256') == start['owner_goal_sha256'],
         'GeneralApp retired handoff owner goal differs')
    for key in ('owner_rewritten', 'grants_tool_authority', 'query_executed', 'business_verified'):
        flag(goal, key, False)
    if end['worker_admitted']:
        worker = end.get('worker')
        keys(worker, 'schema task_id worker_pending worker_drained retired owner_deny_button_requested attempt_reserved attempt_result_written publication_sha256 publication_elapsed_ms owner_visible_choice_registered deadline_elapsed_ms business_model_used permission_grant_supported automatic_retry visible_pixels_verified ordinary_ui_state_published initial_window_coordination')
        need(all(type(worker[k]) is bool for k in ('retired', 'visible_pixels_verified', 'ordinary_ui_state_published'))
             and (worker['initial_window_coordination'] is None or type(worker['initial_window_coordination']) is dict)
             and worker['schema'] == 'hepta.permission-preparation-worker.v1'
             and worker['task_id'] == identity['task_id']
             and integer(start, 'started_elapsed_ms') < integer(worker, 'deadline_elapsed_ms') <= integer(start, 'deadline_elapsed_ms'),
             'GeneralApp retired handoff worker identity differs')
        flag(worker, 'worker_pending', False); flag(worker, 'worker_drained', True)
        for key in ('business_model_used', 'permission_grant_supported', 'automatic_retry',
                    'owner_deny_button_requested', 'attempt_reserved', 'attempt_result_written', 'owner_visible_choice_registered'):
            flag(worker, key, False)
    else:
        need(end.get('worker') is None, 'GeneralApp retired handoff unadmitted worker differs')

    if end['runtime_handoff_observed'] is False:
        # Failed before runtime handoff: recognize only the original failed
        # terminal pair. This is not an absence proof or runtime admission.
        # The caller still validates the exact original bytes and independently
        # validates the two current-absence samples before accepting cleanup.
        need(end['preparation_completed'] is False and end['worker_admitted'] is False
             and end['worker'] is None and end['worker_drained'] is True and end['retired'] is True
             and end['runtime_handoff_initial'] is None and end['runtime_handoff_latest'] is None
             and type(end['error']) is str and bool(end['error'].strip())
             and end['started_elapsed_ms'] <= end['finished_elapsed_ms'] <= end['deadline_elapsed_ms'],
             'GeneralApp retired pre-handoff failure is incomplete')
        need(type(terminal) is dict and type(resource) is dict
             and terminal.get('error') == end['error'] == resource.get('original_task_error')
             and resource.get('error') == end['error']
             and terminal.get('goal_verified') is False
             and terminal.get('model_reported_complete') is False
             and terminal.get('tool_workflow_complete') is False
             and resource.get('business_goal_verified') is False
             and terminal.get('cleanup_known') is False and resource.get('cleanup_known') is False
             and terminal.get('steps') == [] and terminal.get('grounding_rejections') == []
             and terminal.get('result_proof') is None
             and all(type(terminal.get(k)) is int and terminal[k] == 0 for k in
                     ('model_rounds', 'routing_model_requests', 'action_attempts', 'physical_input_count'))
             and type(resource.get('action_attempts')) is int and resource['action_attempts'] == 0
             and type(resource.get('physical_input_count')) is int and resource['physical_input_count'] == 0,
             'GeneralApp retired pre-handoff original failure differs')
        need(all(terminal.get(k) is None for k in
                 ('calculator_tool_workflow', 'moto_notes_tool_workflow', 'notally_tool_workflow',
                  'product_search_tool_workflow', 'hcsn_jd_query_workflow', 'hcsn_flight_preparation',
                  'product_detail_tool_workflow', 'flight_city_tool_workflow', 'calendar_date_tool',
                  'flight_query_tool_workflow', 'calendar_read_grant')),
             'GeneralApp retired pre-handoff failure contains a business proof')
        return

    def validate_controller(proof):
        need(type(proof) is dict, 'GeneralApp retired handoff observation absent')
        preselected = proof.get('schema') == 'hepta.permission-controller-runtime-preselection-observation.v1'
        need(preselected or proof.get('schema') == 'hepta.permission-controller-runtime-observation.v1',
             'GeneralApp retired handoff observation domain differs')
        fields = 'schema generation scope_sha256 locator_sha256 owner_uid owner_pid task_id display_id owned_display_id component actual_task_token_retained observed_elapsed_ms serialized_locator_grants_authority physical_input_authorized observation_valid start_visible_observed_elapsed_ms handoff_elapsed_ms preparation_id preparation_deadline_elapsed_ms controller_runtime_handoff start_visibility_required runtime_visibility_required controller_currently_visible handoff_one_use user_permission_choice_authorized serialized_evidence_is_authority'
        keys(proof, fields + (' owner_preselection' if preselected else ''))
        need(text(proof, 'generation') == identity['generation']
             and text(proof, 'scope_sha256') == identity['scope_sha256']
             and text(proof, 'locator_sha256') == locator_sha
             and integer(proof, 'owner_uid') == uid and integer(proof, 'owner_pid') == pid
             and integer(proof, 'task_id') == task_id and integer(proof, 'display_id') == display_id
             and integer(proof, 'owned_display_id') == journal['display_id']
             and text(proof, 'component') == component
             and text(proof, 'preparation_id') == start['preparation_id']
             and integer(proof, 'preparation_deadline_elapsed_ms') == start['deadline_elapsed_ms']
             and text(proof, 'controller_runtime_handoff') == handoff_domain,
             'GeneralApp retired handoff observation identity differs')
        for key in ('actual_task_token_retained', 'observation_valid', 'start_visibility_required', 'handoff_one_use'):
            flag(proof, key, True)
        for key in ('runtime_visibility_required', 'user_permission_choice_authorized', 'serialized_locator_grants_authority',
                    'serialized_evidence_is_authority', 'physical_input_authorized'):
            flag(proof, key, False)
        need(type(proof['controller_currently_visible']) is bool, 'GeneralApp retired handoff visibility type differs')
        visible = integer(proof, 'start_visible_observed_elapsed_ms')
        handoff = integer(proof, 'handoff_elapsed_ms')
        observed = integer(proof, 'observed_elapsed_ms')
        need(captured <= visible <= captured + 15000 and handoff >= visible
             and handoff >= start['started_elapsed_ms'] and handoff <= observed < start['deadline_elapsed_ms']
             and observed <= end['finished_elapsed_ms'], 'GeneralApp retired handoff observation clock differs')
        if not preselected:
            need(visible >= journal['created_elapsed_ms'] and handoff - captured <= 15000,
                 'GeneralApp retired handoff visible bind clock differs')
            return
        owner = proof['owner_preselection']
        keys(owner, 'schema phase task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 start_attempt_id start_attempt_request_sha256 owner_uid owner_pid boot_count locator_sha256 locator_captured_elapsed_ms preparation_created_elapsed_ms preparation_deadline_elapsed_ms budget_id budget_sha256 initial_lease_ttl_ms start_visible_observed_elapsed_ms observed_elapsed_ms target_bound target_commit_attempted target_committed_elapsed_ms target_sha256 display_scope_sha256 owned_display_id runtime_handoff_attempted retired refused terminal_reason actual_task_token_retained preselection_created_display preselection_launched_app permission_input_authorized physical_input_authorized cleanup_authorized serialized_evidence_is_authority target_commit_one_use runtime_handoff_one_use')
        budget = general_task_budget(journal.get('budget_id', 'standard_5m_20r'))
        need(text(owner, 'schema') == 'hepta.general-owner-preselection.v1'
             and text(owner, 'phase') == 'RUNTIME_HANDOFF_CONSUMED'
             and text(owner, 'task_id') == identity['task_id'] and text(owner, 'generation') == identity['generation']
             and text(owner, 'owner_sha256') == identity['owner_sha256']
             and text(owner, 'authorization_sha256') == journal['authorization_sha256']
             and text(owner, 'owner_goal_sha256') == start['owner_goal_sha256']
             and text(owner, 'start_attempt_id') == start['start_attempt_id']
             and text(owner, 'start_attempt_request_sha256') == start['start_attempt_request_sha256']
             and integer(owner, 'owner_uid') == uid and integer(owner, 'owner_pid') == pid
             and integer(owner, 'boot_count') == journal['boot_count']
             and text(owner, 'locator_sha256') == locator_sha
             and integer(owner, 'locator_captured_elapsed_ms') == captured
             and text(owner, 'budget_id') == budget['budget_id'] and text(owner, 'budget_sha256') == budget['budget_sha256']
             and integer(owner, 'initial_lease_ttl_ms') == budget['lease_ttl_ms']
             and text(owner, 'target_sha256') == identity['target']['wire_bytes_sha256']
             and text(owner, 'display_scope_sha256') == identity['scope_sha256']
             and integer(owner, 'owned_display_id') == journal['display_id'],
             'GeneralApp retired handoff preselection identity differs')
        for key in ('target_bound', 'target_commit_attempted', 'runtime_handoff_attempted', 'actual_task_token_retained',
                    'target_commit_one_use', 'runtime_handoff_one_use'):
            flag(owner, key, True)
        for key in ('retired', 'refused', 'preselection_created_display', 'preselection_launched_app',
                    'permission_input_authorized', 'physical_input_authorized', 'cleanup_authorized', 'serialized_evidence_is_authority'):
            flag(owner, key, False)
        need(owner['terminal_reason'] is None, 'GeneralApp retired handoff preselection terminal differs')
        created = integer(owner, 'preparation_created_elapsed_ms')
        deadline = integer(owner, 'preparation_deadline_elapsed_ms')
        committed = integer(owner, 'target_committed_elapsed_ms')
        need(captured <= created <= 9223372036854775807 - 90000 and deadline == created + 90000
             and created <= integer(owner, 'start_visible_observed_elapsed_ms') == visible <= journal['created_elapsed_ms']
             and journal['created_elapsed_ms'] <= committed <= handoff < deadline
             and integer(owner, 'observed_elapsed_ms') == handoff,
             'GeneralApp retired handoff preselection clock differs')
    first, last = end['runtime_handoff_initial'], end['runtime_handoff_latest']
    validate_controller(first); validate_controller(last)
    stable = ('schema', 'generation', 'scope_sha256', 'locator_sha256', 'owner_uid', 'owner_pid', 'task_id',
              'display_id', 'owned_display_id', 'component', 'start_visible_observed_elapsed_ms', 'handoff_elapsed_ms',
              'preparation_id', 'preparation_deadline_elapsed_ms', 'controller_runtime_handoff')
    need(all(first[k] == last[k] for k in stable), 'GeneralApp retired handoff pair changed')
    need(first['observed_elapsed_ms'] <= last['observed_elapsed_ms'] <= origin['observed_elapsed_ms'],
         'GeneralApp retired handoff pair clock differs')
    if 'owner_preselection' in first:
        need(first['owner_preselection'] == last['owner_preselection'], 'GeneralApp retired handoff preselection changed')
