"""Bind completed prior evidence; no numerical parameter evaluation."""
import json
import durable
import target_rows
from pathlib import Path


def need(ok, message):
    if not ok:
        raise ValueError(message)


def basic_parent(parent, protocol_raw, key):
    need(parent['key'] == key and parent['protocol_sha256'] == durable.pin(protocol_raw)['sha256'],
         'parent key and exact protocol')
    need(type(parent['exit_code']) is int and parent['exit_code'] == 0
         and parent['child_reaped'] is True and parent['child_state'] == 'exited_and_reaped'
         and parent['timed_out'] is False and parent['failure'] is None and parent['cleanup_errors'] == []
         and parent['result_claims_complete_success'] is True and parent['result_parse_error'] is None
         and parent['unmatched_started_completed'] == []
         and parent['work_accounting'] == 'complete_result_and_durable_intents', 'complete original parent')
    items = {x['name']: {k: x[k] for k in ('bytes', 'sha256')} for x in parent['artifacts']}
    need(len(items) == len(parent['artifacts']), 'unique original artifacts')
    return items


def n1(data, protocol, count, event):
    p, r, parent, claim, review = [json.loads(data[n]) for n in
        ('N1_PROTOCOL', 'N1_RESULT', 'N1_PARENT', 'N1_CLAIM', 'N1_REVIEW')]
    key = 'wsp4f65-singleton126-outer-feasibility-20261221-v1'
    pins = basic_parent(parent, data['N1_PROTOCOL'], key)
    need(p['scientific_key'] == r['scientific_key'] == claim['key'] == key,
         'one N1 key without replacement')
    need(p['review_complete'] is True and p['maximum_solver_calls'] == 1
         and p['maximum_candidates'] == 0 and p['automatic_retry'] is False, 'original real-only protocol')
    need(claim['protocol_sha256'] == durable.pin(data['N1_PROTOCOL'])['sha256']
         and claim['source_pins'] == p['source_pins'] and claim['max_candidates'] == 0, 'original N1 claim')
    for role, name in [('N1_RESULT', 'RESULT_PUBLIC.json'), ('N1_CLAIM', 'CLAIM.json'),
                       ('N1_X', 'SOLVER_TERMINAL_x.f64le')]:
        need(durable.pin(data[role]) == pins[name], 'unique original saved artifact '+role)
    need(r['scientific_completed'] is True and type(r['exit_code']) is int and r['exit_code'] == 0
         and r['status'] == 'EXACT_REAL_NECESSARY_SUBSYSTEM_FEASIBLE'
         and r['real_terminal_point']['weak_pass'] is True
         and r['real_terminal_point']['strict_pass'] is True, 'exact necessary real point passed')
    need(r['counts']['solver_calls_started'] == r['counts']['solver_calls_completed'] == 1
         and r['counts']['terminal_finite_point_checks_completed'] == 1
         and r['new_weight_candidates'] == r['new_F32_conversions'] == 0, 'one completed real point only')
    need(review['review_status'] == 'PASS_EXISTING_REAL_POINT_AND_COMPLETE_TERMINAL'
         and review['original_key'] == key
         and review['original_x_sha256'] == durable.pin(data['N1_X'])['sha256']
         and review['original_result_sha256'] == durable.pin(data['N1_RESULT'])['sha256']
         and review['original_parent_sha256'] == durable.pin(data['N1_PARENT'])['sha256'],
         'independent saved-point posterior')
    need(len(data['N1_X']) == 1176, 'unique147 F64 query words')
    need(p['original_outer_box_halfside_exact'] == protocol['original_outer_box_halfside_exact']
         and p['original_full196_radius_squared_exact'] == '16'
         and {k: p['upstream_protocol'][k] for k in ('bytes', 'sha256')}
         == durable.pin(data['UPSTREAM_PROTOCOL']), 'same original eta, R4 and exact compilation')
    for name in protocol['common_input_names']:
        need({k: p['shared_inputs'][name][k] for k in ('bytes', 'sha256')} == durable.pin(data[name]),
             'same N1 original numerical contract '+name)
    count['original_N1_metadata_bindings'] = 1
    event('N1_SAVED_REAL_POINT_BOUND', old_point_arithmetic_repeated=False)


def native_qualifications(data, protocol, count):
    for role, size in [('BOX', 44), ('R4', 76)]:
        result = json.loads(data[role+'_QUAL_RESULT'])
        review = json.loads(data[role+'_QUAL_REVIEW'])
        kernel = protocol['kernels'][role.lower()]['file']
        need(result['passed'] is True and result['failure'] is None
             and result['kernel_sha256'] == kernel['sha256'] and result['kernel_bytes'] == kernel['bytes']
             and result['native_cases_passed'] == result['target_call_intents']
             == result['target_calls_returned'] == size, 'actual existing '+role+' kernel qualification')
        need(review['worker_result_sha256'] == durable.pin(data[role+'_QUAL_RESULT'])['sha256']
             and review['protocol_sha256'] == durable.pin(data[role+'_QUAL_PROTOCOL'])['sha256'],
             'independent native result/protocol bytes '+role)
        expected = 'PASS' if role == 'BOX' else 'PASS_SAVED_EXECUTION_WITH_STATED_OBSERVATION_SCOPE'
        need(review['review_status'] == expected, 'native observation scope '+role)
    count['saved_native_qualification_bindings'] = 2


def full_safe(data, protocol, count, event, budget):
    p, r, parent, review = [json.loads(data[n]) for n in
        ('SAFE_PROTOCOL', 'SAFE_RESULT', 'SAFE_PARENT', 'SAFE_REVIEW')]
    key = 'wsp4f65-e6-full-six-safe-advantages-20261221-v1'
    parent_items = basic_parent(parent, data['SAFE_PROTOCOL'], key)
    need(durable.pin(data['SAFE_RESULT']) == parent_items['RESULT_PUBLIC.json'], 'saved safe RESULT')
    need(p['scientific_key'] == r['scientific_key'] == key and p['review_complete'] is True
         and r['scientific_completed'] is True and type(r['exit_code']) is int and r['exit_code'] == 0
         and r['status'] == 'COMPLETE_FULL_SIX_ACTION_SAFE_SET_EXTENSION'
         and r['original_required_allowed_retained'] is True, 'completed full six action evidence')
    need(review['status'] == 'PASS' and review['scientific_key'] == key
         and review['scientific_protocol_sha256'] == durable.pin(data['SAFE_PROTOCOL'])['sha256']
         and review['complete_group_masks_checked'] == 48139 and review['unknown_work'] is False,
         'independent complete saved mask review')
    artifacts = {x['name']: {k: x[k] for k in ('bytes', 'sha256')} for x in r['artifacts']}
    for role, name in [('SAFE_GROUPS', 'FULL_GROUP_ALLOWED_MASK.u8'),
                       ('SAFE_ROWS', 'FULL_ROW_ALLOWED_MASK_AFTER_OLD.u8')]:
        need(durable.pin(data[role]) == artifacts[name] == parent_items[name], 'original complete '+role)
    need({k: p['shared_inputs']['groups'][k] for k in ('bytes', 'sha256')}
         == durable.pin(data['GROUP_RECORDS']), 'same original complete group archive')
    count['full_group_binding_started'] = 1
    event('FULL_GROUP_BINDING_INTENT', groups=48139, rows=76984)
    records = target_rows.load_group_records(Path(protocol['shared_inputs']['GROUP_RECORDS']['path']),
                                            protocol['shared_inputs']['GROUP_RECORDS'])
    candidate = json.loads(records['data']['ORIGINAL_E6_RESULT.json'])['candidate']
    need({k: candidate[k] for k in ('bytes', 'sha256')} == durable.pin(data['E6_MODEL']),
         'same-call H48 belongs to fixed original e6')
    group_masks, row_masks = data['SAFE_GROUPS'], data['SAFE_ROWS']
    need(len(group_masks) == 48139 and len(row_masks) == 76984, 'complete masks')
    combined = bytearray([63])*48139
    for row, (item, gid) in enumerate(zip(records['rows'], records['ids'])):
        if row % 256 == 0:
            budget('safe_mask_binding', row)
        mask = row_masks[row]
        legal = sum((1 << a) for a, flag in enumerate(item['legal_mask']) if flag)
        required = sum((1 << a) for a in item['required_allowed'])
        need(0 < mask < 64 and mask & legal == mask and mask & required == mask,
             'original allowed/legal row intersection')
        combined[gid] &= mask
        count['full_safe_row_mask_binding_checks'] = row + 1
    need(bytes(combined) == group_masks and all(group_masks), 'all complete group intersections')
    count['full_group_binding_completed'] = 1
    count['full_group_mask_binding_checks'] = 48139
    event('FULL_GROUP_BINDING_COMPLETED', groups=48139, rows=76984, new_advantages=0)
    return records, group_masks, row_masks
