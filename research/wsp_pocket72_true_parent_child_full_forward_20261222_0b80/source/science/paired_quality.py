"""Saved-word sealing and fixed-label summaries; no model, NumPy, fit or oracle."""
import hashlib
import math
import struct
from pathlib import Path
import cloud_support as cs
from capture_saved_inputs import NAMES, SHAPES

UPSTREAM = ('encoder_cls_and_markers', 'pre_layernorm_markers', 'scorer1_input')

def raw_read(writer, pin, counts):
    cs.need(Path(pin['name']).name == pin['name'], 'SAVED_OUTPUT_BASENAME')
    raw = cs.read_bound(writer.root / pin['name'], pin, 65536)
    counts['read_calls'] += 1; counts['read_bytes'] += len(raw)
    return raw

def seal_raw_outputs(writer, arms, event):
    cs.need(set(arms) == {'parent', 'child'}, 'TWO_COMPLETE_ARMS')
    entries = []; counts = {'read_calls': 0, 'read_bytes': 0}; all_finite = True
    for arm in ('parent', 'child'):
        records = arms[arm]['capture']['records']
        ledger = arms[arm]['ledger']
        cs.need(all(ledger[k] == 72 for k in ('full_model_started', 'full_model_returned',
                    'observers_completed', 'derived_raw_softmax_started', 'derived_raw_softmax_returned'))
                and ledger['final_frozen_base_check_started'] == ledger['final_frozen_base_check_returned'] == 1,
                'RAW_SEAL_COMPLETED_ARM_COUNTERS')
        cs.need([r['index'] for r in records] == list(range(72)), 'RAW_SEAL_72_AXIS')
        for record in records:
            cs.need(record['arm'] == arm and set(record['artifacts']) == set(NAMES), 'RAW_SEAL_NINE_CHANNELS')
            for channel in NAMES:
                pin = record['artifacts'][channel]
                cs.need(pin['name'] == f'{arm}_{record["index"]:03d}_{channel}.f32le.bin'
                        and pin['bytes'] == math.prod(SHAPES[channel]) * 4, 'RAW_SEAL_EXTENT')
                raw = raw_read(writer, pin, counts)
                all_finite &= all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', raw))
                entries.append({'arm': arm, 'index': record['index'], 'channel': channel, **pin})
    cs.need(len(entries) == 1296 and sum(x['bytes'] for x in entries) == 13430016,
            'RAW_SEAL_COMPLETE_144_WORDS')
    manifest = writer.json('RAW_OUTPUT_MANIFEST.json', {'schema': 'paired72-raw-manifest-v1',
        'event': event, 'arms': ['parent', 'child'], 'files': entries})
    seal = {'schema': 'paired72-raw-seal-v1', 'event': event, 'manifest': manifest,
            'raw_files': 1296, 'raw_bytes': 13430016, 'full_model_returns': 144,
            'observers_completed': 144, 'all_finite': all_finite,
            'saved_word_reads': counts, 'labels_opened_by_science': False}
    pin = writer.json('RAW_OUTPUT_SEAL.json', seal)
    cs.fsync_dir(writer.root); cs.fsync_dir(writer.root.parent)
    return seal, pin

def words(raw, width):
    cs.need(len(raw) == 4 * width, 'LOGIT_WORD_COUNT')
    value = struct.unpack('<' + 'f' * width, raw)
    cs.need(all(math.isfinite(x) for x in value), 'FINITE_SAVED_LOGITS')
    return value

def first_argmax(values):
    return max(range(len(values)), key=values.__getitem__)

def evaluate(writer, arms, label_raw, expected):
    labels = cs.unique_json(label_raw)
    cs.need(labels['schema'] == 'original72-frozen-labels-v1'
            and labels['original_index_sha256'] == expected['original_index_sha256']
            and labels['capture_manifest_sha256'] == expected['capture_manifest_sha256']
            and labels['mapping'] == 'ACT=0 when original parent_correct is true; ESCALATE=1 otherwise',
            'ORIGINAL_LABEL_BINDING')
    rows = labels['rows']; cs.need([r['index'] for r in rows] == list(range(72)), 'LABEL_72_AXIS')
    cs.need(sum(r['parent_correct'] is True for r in rows[32:]) == 20
            and sum(r['parent_correct'] is False for r in rows[32:]) == 20, 'ORIGINAL_20_20_GUARD')
    summary = {a: {'PRICE_train32_correct': 0, 'PRICE_train32_total': 32,
                   'ACT_guard40_correct': 0, 'ACT_guard40_total': 40} for a in ('parent', 'child')}
    paired = []; counts = {'read_calls': 0, 'read_bytes': 0}; upstream_checks = []
    for i, label in enumerate(rows):
        cs.need(label['role'] == ('PRICE' if i < 32 else 'ACT')
                and type(label['target_class']) is int and 0 <= label['target_class'] < 7
                and type(label['parent_correct']) is bool, 'FIXED_ORIGINAL_LABEL_TYPES')
        row = {'index': i, 'role': label['role'], 'arms': {}}
        for arm in ('parent', 'child'):
            record = arms[arm]['capture']['records'][i]
            price = first_argmax(words(raw_read(writer, record['artifacts']['price_logits'], counts), 7))
            act = first_argmax(words(raw_read(writer, record['artifacts']['action_logits'], counts), 2))
            row['arms'][arm] = {'raw_PRICE_top1': price, 'raw_ACT_top1': act}
            if i < 32:
                summary[arm]['PRICE_train32_correct'] += int(price == label['target_class'])
            else:
                summary[arm]['ACT_guard40_correct'] += int(act == int(not label['parent_correct']))
        row['PRICE_top1_changed'] = row['arms']['parent']['raw_PRICE_top1'] != row['arms']['child']['raw_PRICE_top1']
        row['ACT_top1_changed'] = row['arms']['parent']['raw_ACT_top1'] != row['arms']['child']['raw_ACT_top1']
        for channel in UPSTREAM:
            p = raw_read(writer, arms['parent']['capture']['records'][i]['artifacts'][channel], counts)
            c = raw_read(writer, arms['child']['capture']['records'][i]['artifacts'][channel], counts)
            upstream_checks.append({'index': i, 'channel': channel, 'byte_identical': p == c,
                'f32_word_mismatches': sum(p[j:j+4] != c[j:j+4] for j in range(0, len(p), 4))})
        paired.append(row)
    cs.need(counts == {'read_calls': 720, 'read_bytes': 9737280} and len(upstream_checks) == 216,
            'SAVED_ONLY_EVALUATION_AXIS')
    result = {'schema': 'paired72-saved-word-quality-v1', 'summary': summary, 'rows': paired,
              'PRICE_top1_changes_all72': sum(r['PRICE_top1_changed'] for r in paired),
              'ACT_top1_changes_all72': sum(r['ACT_top1_changed'] for r in paired),
              'upstream_checks': upstream_checks,
              'common_upstream_all_byte_identical': all(v['byte_identical'] for v in upstream_checks),
              'saved_output_reads': counts, 'original_guard_labels_redefined': False,
              'calibrated_stack_or_trading_utility_claimed': False, 'heldout_generalization_claimed': False,
              'all_metrics_on_exposed_selected_development_only': True,
              'joint_scorer_and_ACT_parent_child_change_not_ACT_causal_attribution': True}
    writer.json('PAIRED_SAVED_QUALITY.json', result)
    return result
