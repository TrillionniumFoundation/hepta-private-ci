#!/usr/bin/env python3
"""Read-only, fixed-row provenance audit. No tokenizer, tensor or model execution.

The only compiled historical code is an explicit whitelist of the original
stdlib JSON span parser. Model/capture functions and module imports are omitted.
Output is written once to a new private audit directory; all input paths are
read-only and pinned. This is metadata verification, not a new quality trial.
"""
from pathlib import Path
from decimal import Decimal
from bisect import bisect_right
import argparse
import ast
import hashlib
import json
import math
import os
import resource
import stat
import sys
import time

STATE = Path('/home/alex/.local/state/heptatrader/neuron-learning')
RELEASE = Path('/home/alex/.local/share/heptatrader/laya-resident/releases/08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223')
INPUTS = {
    'dataset': (STATE/'laya-resident-reset-1791349390533/control/datasets/9ae0f8597c56dff220d8f4e8fdfc36222a8eaa02a9e4dfcbfc979eb213d9581d.json', '3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9', 6280109),
    'candidate': (STATE/'laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact/candidate.json', '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9', 219353),
    'original_job': (STATE/'wsp-feature-capture-20261205-30796-v1/capture-v1/ORIGINAL_JOB.json', '22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7', 33744),
    'selector_source': (STATE/'wsp-feature-capture-20261205-30796-v1/program-v1/feature_instrumentation.py', '21035237e1f065af7b58a15f0b6a0efd4daa2b03fc22331fb4236fdd84991ce7', 21059),
    'dataset_source': (RELEASE/'learn/laya_cell/dataset.py', 'bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b', 8109),
    'accounting_source': (RELEASE/'learn/laya_cell/resident_row_accounting.py', '4cc0bd78fcc8990e1ba61be7eb1b206fe0e7dcc2283ffa84a444c3199005cea5', 3389),
}
PARSER_FUNCTIONS = ('require', 'unique', 'decoded', 'skip_space', 'string_end',
                    'value_end', 'members', 'elements', 'select_training_samples')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def stable_pinned_read(path, expected, size):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == size <= 8*1024**2, 'INPUT_SIZE_OR_TYPE')
        chunks = []
        remaining = size
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            need(bool(chunk), 'EARLY_EOF')
            chunks.append(chunk)
            remaining -= len(chunk)
        need(not os.read(fd, 1), 'TRAILING_BYTES')
        after = os.fstat(fd)
        names = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(before, k) == getattr(after, k) for k in names), 'INPUT_CHANGED')
        raw = b''.join(chunks)
        need(hashlib.sha256(raw).hexdigest() == expected, 'INPUT_SHA_CHANGED')
        return raw
    finally:
        os.close(fd)


def literal_constants(source):
    wanted = {'HORIZONS', 'BIN_EDGES_BPS', 'BIN_TEXT'}
    values = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in wanted:
                values[target.id] = ast.literal_eval(node.value)
    need(set(values) == wanted and values['HORIZONS'] == (300, 900), 'SOURCE_CONSTANTS')
    need(values['BIN_EDGES_BPS'] == (-10., -3., -1., 1., 3., 10.) and len(values['BIN_TEXT']) == 7, 'SOURCE_BINS')
    return values


def original_parser(source):
    tree = ast.parse(source)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in PARSER_FUNCTIONS]
    need(tuple(n.name for n in nodes) == PARSER_FUNCTIONS, 'PARSER_WHITELIST_CHANGED')
    need(not any(isinstance(n, (ast.Import, ast.ImportFrom)) for t in nodes for n in ast.walk(t)), 'PARSER_IMPORT')
    env = {'hashlib': hashlib, 'json': json}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<pinned-stdlib-json-span-parser>', 'exec'), env)
    return env['select_training_samples']


def causal_state_independent(sample, instrument):
    inp = sample['input_snapshot']
    need(digest(inp) == sample['sample_id'], 'SAMPLE_INPUT_IDENTITY')
    history = inp['quotes']
    need(isinstance(history, list) and 6 <= len(history) <= 24, 'QUOTE_HISTORY_BOUND')
    anchor = sample['anchor_ms']
    previous = -1
    rows = []
    for quote in history:
        t = quote['t']
        need(type(t) is int and previous < t <= anchor, 'QUOTE_CAUSALITY')
        previous = t
        bid, ask = float(quote['bid']), float(quote['ask'])
        need(math.isfinite(bid) and math.isfinite(ask) and 0 < bid <= ask, 'QUOTE_PRICES')
        rows.append([t-anchor, str(quote['bid']), str(quote['ask'])])
    need(history[-1]['t'] == anchor, 'ANCHOR_NOT_FINAL_INPUT')
    midpoint = (Decimal(str(history[-1]['bid'])) + Decimal(str(history[-1]['ask'])))/2
    need(abs(float(midpoint)-float(sample['reference_mid'])) <= 1e-12, 'REFERENCE_MID')
    return {'instrument': instrument, 'anchor_ms': anchor, 'reference_mid': str(midpoint),
            'horizon_sec': 300, 'columns': ['offset_ms', 'bid', 'ask'], 'quotes': rows,
            'quantity': 'underlying MID return; not execution profit'}


def prediction_from_saved_probabilities(values):
    need(isinstance(values, list) and len(values) == 7 and
         all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in values)
         and abs(sum(values)-1) < 1e-5, 'SAVED_PROBABILITIES')
    return max(range(7), key=lambda i: values[i])


def write_once(path, value):
    raw = canonical(value)+b'\n'
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': path.name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2*1024**2, 2*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    started_wall, started_cpu = time.monotonic(), time.process_time()
    out = Path(args.output)
    out.mkdir(parents=False, exist_ok=False)
    raw = {k: stable_pinned_read(*v) for k, v in INPUTS.items()}
    job, child = json.loads(raw['original_job']), json.loads(raw['candidate'])
    need(job['dataset_sha256'] == INPUTS['dataset'][1] == child['dataset_file_sha256'], 'DATASET_BINDING')
    need(child['candidate_id'] == '8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a' and
         child['adapter_sha256'] == '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0', 'CHILD_BINDING')
    need(child['parent_id'] == job['parent_id'] and
         child['training_episode']['parent_manifest_sha256'] == job['parent_manifest_sha256'], 'PARENT_BINDING')
    for name, key in [('dataset_source', 'learn/laya_cell/dataset.py'),
                      ('accounting_source', 'learn/laya_cell/resident_row_accounting.py')]:
        need(job['runtime_sha256'][key] == INPUTS[name][1], 'ORIGINAL_RUNTIME_SOURCE_BINDING')
    raw_profile = 'LEGACY_RAW_CAUSAL_QUOTES_V1'
    need(child['price_input_profile'] == child['parent_price_input_profile'] == raw_profile, 'RAW_PROFILE')
    receipts = child['final_price_raw_forward_receipts']
    parent_receipts = child['parent_price_forward_receipts']
    need(len(receipts) == len(parent_receipts) == 32, 'FIXED_ROW_COUNT')
    ids = [r['training_row_id'] for r in receipts]
    need(ids == child['row_accounting']['measurement_row_ids'] == job['training_row_ids'] ==
         [r['training_row_id'] for r in parent_receipts], 'FIXED_ROW_ORDER')
    constants = literal_constants(raw['dataset_source'])
    select = original_parser(raw['selector_source'])
    meta, samples, selection = select(raw['dataset'], INPUTS['dataset'][1], [r['anchor_ms'] for r in receipts])
    need(meta['schema'] == 'heptatrader.neuron-dataset.v1' and meta['source_kind'] == 'REAL_PAPER_RUNTIME', 'DATASET_SCOPE')
    cutoff = job['window']['training_end_ms']
    need(cutoff == child['training_episode']['training_cutoff_ms'], 'CUTOFF_BINDING')
    audit = []
    for index, (sample, current, parent) in enumerate(zip(samples, receipts, parent_receipts, strict=True)):
        anchor, outcome = sample['anchor_ms'], sample['outcome_receipts'][0]
        value = float(sample['targets'][0])
        need(sample['scope'] == meta['scope'] and not sample['input_gap'] and sample['label_reasons'][0] == 'OBSERVED', 'ROW_SCOPE')
        need(anchor <= sample['known_at_ms'] <= cutoff and anchor+300000 <= outcome['observed_at_ms'] <= anchor+305000 and
             outcome['observed_at_ms'] <= outcome['available_at_ms'] <= cutoff, 'ROW_TIMING')
        need(math.isfinite(value) and abs(value) <= 8 and abs(value-float(outcome['target_scaled'])) <= 1e-12, 'TARGET_UNITS_RECEIPT')
        label = bisect_right(constants['BIN_EDGES_BPS'], value*100)
        row_id = digest([sample['sample_id'], 300, digest(outcome)])
        state = causal_state_independent(sample, meta['instrument'])
        input_id = digest(state)
        need(label == current['target_class'] and row_id == current['training_row_id'] == parent['training_row_id'], 'LABEL_OR_ROW_ID_MISMATCH')
        need(input_id == current['price_input_id'] == parent['price_input_id'] and
             anchor == current['anchor_ms'] and outcome['available_at_ms'] == current['outcome_available_at_ms'], 'INPUT_OR_TIMING_MISMATCH')
        audit.append({'index': index, 'row_id': row_id, 'input_id': input_id, 'sample_id': sample['sample_id'],
                      'target_scaled': value, 'move_bps': value*100, 'target_class': label,
                      'source_outcome_receipt_digest': digest(outcome), 'reference_mid': sample['reference_mid'],
                      'parent_saved_raw_prediction': prediction_from_saved_probabilities(parent['raw_probs']),
                      'current_saved_raw_prediction': prediction_from_saved_probabilities(current['raw_probs']),
                      'label_match': True, 'input_match': True})
    need(not ({'torch', 'numpy', 'transformers', 'tokenizers', 'safetensors'} & set(sys.modules)), 'FORBIDDEN_MODEL_MODULE')
    counts = lambda key: [sum(r[key] == i for r in audit) for i in range(7)]
    result = {'schema': 'hepta.wsp.fixed32.price-semantics-metadata.v1', 'status': 'PASSED_METADATA_IDENTITIES',
              'scope': 'EXPOSED_ORIGINAL_TRAIN32_ONLY_NO_NEW_INFERENCE_NO_LABEL_SEARCH',
              'input_manifest': {k: {'path': str(v[0]), 'sha256': v[1], 'bytes': v[2]} for k, v in INPUTS.items()},
              'selection': selection, 'original_parser_functions': list(PARSER_FUNCTIONS),
              'candidate_id': child['candidate_id'], 'adapter_sha256': child['adapter_sha256'],
              'bin_edges_bps': constants['BIN_EDGES_BPS'], 'bin_text': constants['BIN_TEXT'],
              'target_class_counts': counts('target_class'),
              'parent_saved_prediction_counts': counts('parent_saved_raw_prediction'),
              'current_saved_prediction_counts': counts('current_saved_raw_prediction'),
              'parent_saved_correct': sum(r['parent_saved_raw_prediction'] == r['target_class'] for r in audit),
              'current_saved_correct': sum(r['current_saved_raw_prediction'] == r['target_class'] for r in audit),
              'minimum_observed_move_bps': min(r['move_bps'] for r in audit),
              'maximum_observed_move_bps': max(r['move_bps'] for r in audit),
              'rows_at_an_exact_class_boundary': sum(r['move_bps'] in constants['BIN_EDGES_BPS'] for r in audit),
              'rows_label_match': len(audit), 'rows_input_match': len(audit),
              'new_model_forwards': 0, 'new_tokenizer_calls': 0, 'new_weight_edits': 0,
              'label_permutations_tried': 0, 'optimizer_steps': 0, 'unselected_outcomes_decoded': 0,
              'future_quote_receipt_source_replayed': False,
              'cpu_seconds_before_output': time.process_time()-started_cpu,
              'wall_seconds_before_output': time.monotonic()-started_wall,
              'rss_max_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'original_calibration_training_measurement': child['price_calibration_training_measurement']}
    manifest = [write_once(out/'RESULT.json', result), write_once(out/'ROW_AUDIT.private.json', audit),
                write_once(out/'SELECTED32_SOURCE_ROWS.private.json', {'dataset_sha256': INPUTS['dataset'][1],
                           'meta': meta, 'samples': samples, 'current_receipts': receipts, 'parent_receipts': parent_receipts})]
    write_once(out/'OUTPUT_MANIFEST.json', manifest)
    print(json.dumps({'status': result['status'], 'rows': 32, 'output': str(out),
                      'target_counts': result['target_class_counts'], 'parent_predictions': result['parent_saved_prediction_counts'],
                      'cpu_seconds': result['cpu_seconds_before_output'], 'wall_seconds': result['wall_seconds_before_output']}, sort_keys=True))


if __name__ == '__main__':
    main()
