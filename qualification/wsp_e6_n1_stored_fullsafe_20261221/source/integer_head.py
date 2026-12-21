"""Exact stored-F32 Q readout on existing H48 words, never a floating head."""
import hashlib
import os
import struct
import durable

SCALE = 1223
SLOT = 176


def grid(word, fraction_bits, exponent_bits):
    """IEEE finite word as signed minimum-subnormal units."""
    if type(word) is not int or not 0 <= word < 1 << (fraction_bits + exponent_bits + 1):
        raise ValueError('unsigned raw IEEE word')
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    if exponent == (1 << exponent_bits) - 1:
        raise ValueError('finite IEEE word required')
    fraction = word & ((1 << fraction_bits) - 1)
    value = fraction if exponent == 0 else (fraction | (1 << fraction_bits)) << (exponent - 1)
    return -value if word >> (fraction_bits + exponent_bits) else value


def score3(hidden, q):
    if len(hidden) != 49 or len(q) != 147 or any(abs(v) > 1 << 1074 for v in hidden):
        raise ValueError('complete bounded H49 and Q147')
    return [sum(hidden[j] * q[49*b+j] for j in range(49)) for b in range(3)]


def first_argmax(scores, legal):
    if len(scores) != 6 or len(legal) != 6 or any(x not in (0, 1) for x in legal):
        raise ValueError('six scores and legal bits')
    best, comparisons = None, 0
    for action, allowed in enumerate(legal):
        if not allowed:
            continue
        if best is None:
            best = action
        else:
            comparisons += 1
            if scores[action] > scores[best]:
                best = action
    if best is None:
        raise ValueError('nonempty legal action set')
    return best, comparisons


def scan(records, group_masks, row_masks, stored, output, counts, event, budget, save):
    if len(stored) != 588 or len(group_masks) != 48139 or len(row_masks) != 76984:
        raise ValueError('complete stored Q and safety masks')
    q = [grid(w, 23, 8) for w in struct.unpack('<147I', stored)]
    counts['full_safe_F32_word_decodes'] = 147
    counts['full_safe_scan_started'] = 1
    event('FULL_SAFE_SCAN_INTENT', maximum_groups=48139, maximum_Q49_forms=144417,
          maximum_integer_products=7076433, no_floating_head=True)
    scores_path, actions_path = output/'GROUP_Q_SCORES.i1408le', output/'GROUP_ACTIONS.u8'
    actions, unsafe, changed, table_failed = bytearray(), [], [], []
    categories = {'original_bad_singleton': [0, 0], 'original_bad_multi': [0, 0], 'other': [0, 0]}
    complete = False
    with scores_path.open('xb') as score_file, actions_path.open('xb') as action_file:
        try:
            for gid, group in enumerate(records['groups']):
                if gid % 256 == 0:
                    budget('full_safe_exact_group', gid)
                    event('GROUP_BATCH_INTENT', first=gid, maximum_groups=min(256, 48139-gid))
                key = group['key']
                hidden = [grid(w, 52, 11) for w in struct.unpack('<48Q', key[:384])] + [1 << 1074]
                counts['full_safe_H48_word_decodes'] = counts.get('full_safe_H48_word_decodes', 0) + 48
                counts['full_safe_Q49_forms_started'] = counts.get('full_safe_Q49_forms_started', 0) + 3
                learned = score3(hidden, q)
                counts['full_safe_Q49_forms_completed'] = counts.get('full_safe_Q49_forms_completed', 0) + 3
                counts['full_safe_integer_products'] = counts.get('full_safe_integer_products', 0) + 147
                terminal = [grid(w, 52, 11) for w in struct.unpack('<2Q', key[390:])]
                if any(abs(v) > 1 << 1074 for v in terminal):
                    raise ValueError('saved terminal score outside original [-1,1]')
                counts['full_safe_terminal_word_decodes'] = counts.get('full_safe_terminal_word_decodes', 0) + 2
                scores = [0, *learned, *(v << 149 for v in terminal)]
                counts['full_safe_exact_argmax_started'] = gid + 1
                action, comparisons = first_argmax(scores, key[384:390])
                counts['full_safe_exact_argmax_completed'] = gid + 1
                counts['full_safe_legal_comparisons'] = counts.get('full_safe_legal_comparisons', 0) + comparisons
                allowed = bool(group_masks[gid] & (1 << action))
                counts['full_safe_group_membership_checks'] = gid + 1
                bad = group['target'] != group['e6']
                category = ('original_bad_singleton' if group_masks[gid].bit_count() == 1
                            else 'original_bad_multi') if bad else 'other'
                categories[category][0] += 1
                categories[category][1] += not allowed
                if not allowed:
                    unsafe.append(dict(group=gid, action=action, allowed_mask=group_masks[gid], category=category))
                if action != group['e6']:
                    changed.append(gid)
                if action != group['target']:
                    table_failed.append(gid)
                score_file.write(b''.join(x.to_bytes(SLOT, 'little', signed=True) for x in learned))
                action_file.write(bytes([action])); actions.append(action)
                if (gid+1) % 256 == 0 or gid == 48138:
                    score_file.flush(); os.fsync(score_file.fileno())
                    action_file.flush(); os.fsync(action_file.fileno())
                    event('GROUP_BATCH_COMPLETED', groups=gid+1, score_bytes=(gid+1)*3*SLOT)
            complete = True
        finally:
            score_file.flush(); os.fsync(score_file.fileno())
            action_file.flush(); os.fsync(action_file.fileno())
            save('GROUP_PROGRESS.json', dict(complete=complete, completed_groups=len(actions),
                 score_bytes=scores_path.stat().st_size, action_bytes=actions_path.stat().st_size,
                 kill_inside_batch_retains_unknown_work=True))
    return finish(records, group_masks, row_masks, actions, unsafe, changed, table_failed,
                  categories, scores_path, output, counts, event, budget, save)


def finish(records, group_masks, row_masks, actions, unsafe, changed, table_failed,
           categories, scores_path, output, counts, event, budget, save):
    if len(actions) != 48139 or categories['original_bad_singleton'][0] != 126 or categories['original_bad_multi'][0] != 38:
        raise ValueError('all fixed groups and original bad categories')
    failed_rows, row_actions = [], bytearray()
    counts['full_safe_state_mapping_started'] = 1
    for row, gid in enumerate(records['ids']):
        if row % 256 == 0:
            budget('full_safe_actual_state_mapping', row)
            event('STATE_MAPPING_BATCH_INTENT', first=row, maximum_rows=min(256, 76984-row))
        action = actions[gid]
        if not row_masks[row] & (1 << action):
            failed_rows.append(row)
        row_actions.append(action)
        counts['full_safe_actual_state_action_checks'] = row + 1
        if (row+1) % 256 == 0 or row == 76983:
            event('STATE_MAPPING_BATCH_COMPLETED', rows=row+1)
    durable.write_bytes(output/'STATE_ACTIONS.u8', bytes(row_actions))
    if bool(unsafe) != bool(failed_rows):
        raise ValueError('complete group intersection agrees with raw state safety')
    counts['full_safe_state_mapping_completed'] = 1
    save('FULL_SAFE_FAILURES.private.json.gz', dict(groups=unsafe, state_rows=failed_rows,
         changed_from_e6_groups=changed, old_fixed_table_failed_groups=table_failed))
    counts['full_safe_scan_completed'] = 1
    summary = dict(complete=True, all_groups_safe=not unsafe, all_rows_safe=not failed_rows,
                   groups=48139, actual_state_membership_checks=76984,
                   unsafe_groups=len(unsafe), unsafe_states=len(failed_rows),
                   changed_from_e6_groups=len(changed), old_fixed_table_failed_groups=len(table_failed),
                   categories={k: {'groups': v[0], 'unsafe_groups': v[1]} for k, v in categories.items()},
                   score_storage=dict(scale_power=-SCALE, signed_slot_bytes=SLOT, learned_actions=[1, 2, 3],
                       bytes=scores_path.stat().st_size, sha256=hashlib.sha256(scores_path.read_bytes()).hexdigest()),
                   actual_numpy_or_native_head_checked=False, actual_NDU_or_e6_improvement_claimed=False,
                   conditional_exact_policy_R3_nondecrease=not unsafe)
    event('FULL_SAFE_SCAN_COMPLETED', unsafe_groups=len(unsafe), unsafe_states=len(failed_rows))
    return summary
