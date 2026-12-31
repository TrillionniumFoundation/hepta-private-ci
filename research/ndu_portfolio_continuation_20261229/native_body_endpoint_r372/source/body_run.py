"""Fixed experiment body. Called only after complete source/data admission."""
from pathlib import Path
import os

from body_menu import INPUT_PINS, FILE_LIMIT
from body_io import read_regular, capture_native
from body_proposals import unpack_inputs, propose, parse_capture
from body_endpoints import evaluate_case, aggregate, compare


def state():
    return {'counts': {'capture_spawn_attempts': 0, 'capture_handles_returned': 0,
            'capture_waits_returned': 0, 'complete_native_forward_calls': 0,
            'complete_native_ticks': 0, 'failed_partial_native_work_unknown': False,
            'proposal_rounding_operations': 0, 'body_backward_calls': 0,
            'body_steps_adopted': 0}, 'work': {}, 'input_before': {}, 'rows': [],
            'progress': {'stage': 'input-admission', 'case_files': []}}


def run(disk, inputs, s):
    inputs = Path(inputs)
    counts, work, rows = s['counts'], s['work'], s['rows']
    data, models, summaries = {}, [], []
    for name, (size, sha) in INPUT_PINS.items():
        raw, ident = read_regular(inputs / name, FILE_LIMIT, disk.errors)
        s['input_before'][name] = ident
        if ident['bytes'] != size or ident['sha256'] != sha:
            raise ValueError('frozen input pin: ' + name)
        data[name] = raw
    cases = unpack_inputs(data['FIXED_INPUTS.bin'])
    parse_capture(data['BASE_CAPTURE.original.json'], data['BASE_AFTER.hcsnq'], cases)
    disk.write('FIXED_INPUTS.bin', data['FIXED_INPUTS.bin'])
    disk.write('BASE.hcsnq', data['BASE_AFTER.hcsnq'])
    disk.write('native_capture', data['native_capture'])
    binary = disk.path('native_capture')
    os.chmod(binary, 0o500, follow_symlinks=False)
    raw, ident = read_regular(binary, FILE_LIMIT, disk.errors)
    if raw != data['native_capture']:
        raise ValueError('executable copied-byte identity')
    disk.seals['native_capture'] = ident
    s['progress']['stage'] = 'proposals'
    # All eight models come from the same base, before any new forward or score.
    for index in range(8):
        disk.check_time()
        raw, details = propose(data['BASE_AFTER.hcsnq'], index)
        disk.write('C' + str(index) + '.hcsnq', raw)
        disk.json('C' + str(index) + '.proposal.json', details)
        models.append(raw)
        summaries.append({k: v for k, v in details.items() if k != 'operations'})
        counts['proposal_rounding_operations'] += len(details['operations'])
    base_laws = None
    for index in range(-1, 8):
        label = 'BASE' if index == -1 else 'C' + str(index)
        model = data['BASE_AFTER.hcsnq'] if index == -1 else models[index]
        s['progress'] = {'stage': 'native', 'candidate': index, 'case_files': []}
        attempts_before = counts['capture_spawn_attempts']
        try:
            rc, capture_raw, receipt = capture_native(disk, binary, disk.path(label + '.hcsnq'),
                                                      disk.path('FIXED_INPUTS.bin'), label, counts)
        except BaseException:
            # A constructor attempt or returned child may have performed partial work.
            # Preserve the original exception; no missing capture means zero work.
            if counts['capture_spawn_attempts'] > attempts_before:
                counts['failed_partial_native_work_unknown'] = True
            raise
        if rc != 0 or capture_raw is None:
            counts['failed_partial_native_work_unknown'] = True
            if index == -1:
                raise RuntimeError('same-run baseline native rejection; no endpoint fallback')
            rows.append({'index': index, 'status': 'NATIVE_REJECTED', 'process': receipt,
                         'proposal': summaries[index], 'analytic_score_evaluated': False})
            disk.json(label + '.summary.json', rows[-1])
            continue
        try:
            capture, records = parse_capture(capture_raw, model, cases)
        except BaseException:
            counts['failed_partial_native_work_unknown'] = True
            raise
        counts['complete_native_forward_calls'] += capture['native_forward_calls']
        counts['complete_native_ticks'] += capture['native_ticks']
        if index == -1 and capture_raw != data['BASE_CAPTURE.original.json']:
            raise ValueError('fresh baseline differs from accepted native endpoint; preserve both')
        s['progress']['stage'] = 'exact-endpoints'
        laws = []
        for j, record in enumerate(records):
            disk.check_time()
            law = evaluate_case(record, work)
            name = label + '.case' + str(j) + '.json'
            disk.json(name, law)
            laws.append(law)
            s['progress']['case_files'].append(name)
        if index == -1:
            base_laws = laws
            disk.json('BASE.summary.json', {'value_interval': aggregate(laws),
                                           'same_run_control': True, 'historical_capture_equal': True})
        else:
            row = {'index': index, 'status': 'EVALUATED', 'proposal': summaries[index],
                   'comparison': compare(base_laws, laws), 'process': receipt,
                   'case_files': list(s['progress']['case_files'])}
            rows.append(row)
            disk.json(label + '.summary.json', row)
    s['progress']['stage'] = 'completed-fixed-menu'
    if all(row['status'] == 'EVALUATED' for row in rows):
        if counts['complete_native_forward_calls'] != 54 or counts['complete_native_ticks'] != 3168:
            raise ArithmeticError('full native finite menu counts')
        if work != {'endpoint_case_attempts': 54, 'joint_law_evaluations': 54,
                    'integer_root_brackets': 54}:
            raise ArithmeticError('full exact-law finite menu counts')
    if counts['proposal_rounding_operations'] != 608 or len(rows) != 8:
        raise ArithmeticError('fixed body proposal count')
