"""Fixed source identities, reused complete primary closure, saved dual proposal."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import input_contract
from evidence_io import old_pmf, parse_rational, pin
from graph_core import checked, need
from risk_core import histogram, statistics, threshold


def read_all(folder, pins):
    out = {}
    for name, expected in pins['files'].items():
        path = Path(folder)/name
        need(not path.is_symlink(), 'INPUT_SYMLINK')
        before = path.stat()
        need(before.st_size <= 4*1024**2, 'INPUT_FILE_BYTES')
        raw = path.read_bytes()
        after = path.stat()
        need((before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_ino, after.st_size, after.st_mtime_ns), 'INPUT_CHANGED_DURING_READ')
        need(pin(raw) == expected, 'INPUT_PIN')
        out[name] = raw
    return out


def load_primary(folder, pins, raw, counts):
    bindings = {key: pins['files'][name] for key, name in
        (('closure_layout', 'CLOSURE_LAYOUT.private.json'), ('key_list', 'AUGMENTED_KEYS.private.json'),
         ('original_program', 'PROGRAM.private.json'), ('world', 'world.json.gz'))}
    nodes = input_contract.primary(Path(folder), bindings, counts)
    parent_joint = old_pmf(raw['learned_exact_e6.pmf.bin'])
    safe_joint = old_pmf(raw['learned_exact_safe.pmf.bin'])
    counts['old_primary_PMF_decodes'] += 2
    parent, safe = statistics(*histogram(parent_joint)), statistics(*histogram(safe_joint))
    need(safe['hinge'] == 0 and safe['calls'] == 1 and threshold(histogram(safe_joint)[0], F(1))['valid'],
         'SAFE_REFERENCE_DOMAIN')
    need(parent['calls'] == 7 and 1 <= parent['risk'] <= 2, 'PARENT_REFERENCE_DOMAIN')
    safe_actions = raw['safe.policy']
    need(len(safe_actions) == len(nodes) and safe_actions[0] in (4, 5), 'SAFE_POLICY_IDENTITY')
    for label in ('safe', 'global', 'e6'):
        policy = raw[label+'.policy']
        need(len(policy) == len(nodes) and all(a in n['legal'] for a, n in zip(policy, nodes)),
             'OLD_COMPLETE_POLICY_DOMAIN')
    manifest = json.loads(raw['BUNDLE_MANIFEST.json'])['files']
    for label in ('safe', 'global', 'e6'):
        for name in (label+'.policy', 'learned_exact_'+label+'.pmf.bin',
                     'archived_independent_'+label+'.pmf.bin'):
            need(pin(raw[name]) == manifest[name], 'OLD_POLICY_PMF_CUSTODY')
    result = json.loads(raw['LP_RESULT.json'])
    audit = json.loads(raw['LP_SAVED_AUDIT.json'])
    need(result['completed'] is True and audit['completed'] is True
         and audit['original_result'] == pin(raw['LP_RESULT.json'])
         and audit['eta_rows'] == 276 and len(audit['certificates']) == 8,
         'OLD_LP_AUDIT_IDENTITY')
    for name, expected in result['artifacts'].items():
        need(pin(raw['LP_'+name]) == expected, 'OLD_LP_ARTIFACT_PIN')
    rows = []
    for part in range(16):
        document = json.loads(raw['LP_ETA_PART%02d.json' % part])
        need(document['first_ordinal'] == len(rows), 'OLD_ETA_PART_ORDER')
        rows.extend(document['rows'])
    need(len(rows) == 276 and [r['ordinal'] for r in rows] == list(range(276)), 'OLD_ETA_MENU')
    losses = sorted({n['fee']+k for n in nodes for k in (-1, 0, 1)})
    need([parse_rational(r['eta']) for r in rows] == losses, 'SAME_ALL_LOSS_KNOTS')
    outside_count = 0
    for row in rows:
        eta = parse_rational(row['eta'])
        if row['ordinal'] == 184:
            need(eta == 1 and row['status'] == 'CERTIFIED_RESIDUAL_CORRECTED_UPPER', 'ETA1_ROW')
            continue
        if row['status'] == 'ETA_ABOVE_RISK_CAP':
            need(eta > parent['risk'] and row['chosen_valid_upper'] is None, 'EXCLUDED_ETA_REASON')
        else:
            need(row['status'] in ('PRUNED_BY_FIXED_SAFE_LOWER', 'CERTIFIED_RESIDUAL_CORRECTED_UPPER')
                 and parse_rational(row['chosen_valid_upper']) <= safe['J'], 'OTHER_ETA_UPPER')
        outside_count += 1
    need(outside_count == 275, 'OTHER_ETA_COVERAGE')
    for cert in audit['certificates']:
        row = rows[cert['ordinal']]
        need(parse_rational(cert['chosen_upper']) == parse_rational(row['chosen_valid_upper'])
             and F(cert['eta']) == parse_rational(row['eta']), 'INDEPENDENT_CERTIFICATE_PIN')
    dual_raw = raw['LP_DUALS.private.bin']
    need(dual_raw[:8] == b'HPTKDU1\0' and len(dual_raw) == 8+8*3200, 'DUAL_LAYOUT')
    record = rows[184]['saved_raw_dual']
    body = dual_raw[record['offset']:record['offset']+record['bytes']]
    need(pin(body) == {k: record[k] for k in ('bytes', 'sha256')}, 'SELECTED_DUAL_RECORD')
    ordinal, number, *words = struct.unpack('<II399d', body)
    need(ordinal == 184 and number == 399 and all(math.isfinite(v) for v in words), 'DUAL_WORDS')
    y = tuple(checked(-F(v)) for v in words[:396])
    u = tuple(max(checked(-F(v)), F()) for v in words[396:])
    need(u[0] == u[1] == 0 and u[2] >= 0, 'FIXED_MEAN_CALL_MULTIPLIERS')
    counts['saved_dual_words_decoded'] += 399
    counts['old_eta_rows_reused'] += 276
    return {'nodes': nodes, 'bindings': bindings, 'parent': parent, 'safe': safe,
            'parent_joint': parent_joint, 'safe_joint': safe_joint, 'y': y,
            'penalty0': checked(5+u[2]), 'u': u, 'selected_dual_record': record,
            'old_upper': parse_rational(rows[184]['chosen_valid_upper']),
            'other_275_upper_at_most_safe': True,
            'upper_authority': 'Reused original execution-backed all-eta bounds and saved independently checked LP certificates; not a new LP proof.'}


def old_law_pmfs(raw, data, counts):
    out = {(0, 'safe'): data['safe_joint'], (0, 'e6'): data['parent_joint']}
    for law, prefix in ((0, 'learned_exact'), (1, 'archived_independent')):
        for label in ('safe', 'e6', 'global'):
            if (law, label) not in out:
                out[law, label] = old_pmf(raw[prefix+'_'+label+'.pmf.bin'])
                counts['old_other_PMF_decodes'] += 1
    return out


def secondary(folder, data, counts):
    return input_contract.archived_secondary(Path(folder), data['bindings'], data['nodes'], counts)
