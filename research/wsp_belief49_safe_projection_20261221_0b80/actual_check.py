"""Replay the exact original F64 cached head and retain every produced word."""
import gzip
import struct
import time
import numpy as np
from cached_program import first_legal
from export_inputs import canonical, need


def differing_words(left, right):
    need(len(left) == len(right) and len(left) % 8 == 0, 'paired whole F64 word arrays')
    return [i//8 for i in range(0, len(left), 8) if left[i:i+8] != right[i:i+8]]


def forward_all(inputs, program, body, name, writer, baseline=False, budget=lambda: None):
    network = program.network(body)
    counts = dict(states=0, head_calls_started=0, head_calls_completed=0,
                  changed_actions=0, negative_advantage_actions=0, positive_advantage_actions=0,
                  parent_Q_word_mismatches=0, protected_Q_word_mismatches=0,
                  parent_action_mismatches=0)
    cases, first_failures, actions_by_case = [], [], []
    start_cpu, start_wall = time.process_time(), time.monotonic()
    for ordinal in range(177):
        case, hidden, old_q, old_actions = inputs.case(ordinal)
        program.current_stage = name
        program.current_case = case['case_id']
        h = np.frombuffer(hidden, dtype='<f8').reshape(case['states'], 48)
        qbytes, outbytes, actions = bytearray(), bytearray(), bytearray()
        detail = dict(ordinal=ordinal, case_id=case['case_id'], states=case['states'],
                      negative_advantage_actions=0, changed_actions=0,
                      parent_Q_word_mismatches=0, protected_Q_word_mismatches=0,
                      parent_action_mismatches=0)
        for state in range(case['states']):
            program.current_state = state
            if state % 128 == 0:
                budget()
            counts['head_calls_started'] += 1
            q, out = program.call(network, h[state])
            counts['head_calls_completed'] += 1
            actual = struct.pack('<6d', *q)
            action = first_legal(q, case['masks'][state])
            advantage = canonical(case['canonical_advantage'][state][action])
            qbytes.extend(actual); outbytes.extend(np.asarray(out, dtype='<f8').tobytes()); actions.append(action)
            changed = action != old_actions[state]
            negative, positive = advantage < 0, advantage > 0
            counts['states'] += 1
            counts['changed_actions'] += changed
            counts['negative_advantage_actions'] += negative
            counts['positive_advantage_actions'] += positive
            detail['changed_actions'] += changed
            detail['negative_advantage_actions'] += negative
            reference = old_q[48*state:48*(state+1)]
            fixed = sum(actual[8*a:8*a+8] != reference[8*a:8*a+8] for a in (0, 1, 2, 3))
            counts['protected_Q_word_mismatches'] += fixed
            detail['protected_Q_word_mismatches'] += fixed
            if baseline:
                differences = differing_words(actual, reference)
                counts['parent_Q_word_mismatches'] += len(differences)
                counts['parent_action_mismatches'] += changed
                detail['parent_Q_word_mismatches'] += len(differences)
                detail['parent_action_mismatches'] += changed
            else:
                differences = []
            if (negative or fixed or differences or (baseline and changed)) and len(first_failures) < 32:
                first_failures.append(dict(case_id=case['case_id'], state=state,
                    parent_action=old_actions[state], actual_action=action, canonical_advantage=str(advantage),
                    protected_word_mismatches=fixed, baseline_Q_word_indices=differences))
        prefix = name+f'/development_{ordinal:03d}/'
        writer.save(prefix+'Q6.f64le.gz', gzip.compress(bytes(qbytes), mtime=0))
        writer.save(prefix+'OUT4.f64le.gz', gzip.compress(bytes(outbytes), mtime=0))
        writer.save(prefix+'ACTIONS.u8', bytes(actions))
        actions_by_case.append(bytes(actions)); cases.append(detail)
    need(counts['states'] == counts['head_calls_started'] == counts['head_calls_completed'] == 76984,
         'complete actual head axis')
    passed = counts['negative_advantage_actions'] == counts['protected_Q_word_mismatches'] == 0
    if baseline:
        passed = passed and counts['parent_Q_word_mismatches'] == counts['parent_action_mismatches'] == 0
    return dict(complete=True, baseline=baseline, passed=passed, counts=counts, cases=cases,
                first_failures=first_failures, CPU_seconds=time.process_time()-start_cpu,
                wall_seconds=time.monotonic()-start_wall,
                own_all_state_action_advantages_checked=True,
                new_hidden_or_Actor_calls=0, model_quality_gain_claimed=False), actions_by_case
