"""Saved-byte comparison of one WSP candidate and the fixed Adam32 endpoint.

No model import, forwards, optimizer, candidate generation, or threshold search.
The adjacent scorer is copied byte-for-byte from the pre-existing B protocol.
"""
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import os
import time
from scoring import is_correct, normalize, full_normalize

TEMPLATES = ('train', 'qa', 'arrow', 'word_answer')
METRICS = ('correct', 'strict_firstline_exact', 'strict_fullgeneration_exact')
ORIGINAL = '28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28'
FULL = '391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1'

def need(value, message):
    if not value:
        raise ValueError(message)

def rational(obj):
    return Fraction(int(obj['numerator']), int(obj['denominator']))

def load_arm(root):
    pins = []
    def read(name, lines=False):
        raw = (root / name).read_bytes()
        pins.append({'file': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return [json.loads(x) for x in raw.splitlines()] if lines else json.loads(raw)
    result, costs, protocol = [read(x) for x in ('RESULT.json', 'COSTS.json', 'PROTOCOL.json')]
    need(result['completed'] is True and result['failure'] is None, 'completed experiment required')
    need(result['candidate_applied_to_live_service'] is False and result['production_model_published'] is False,
         'isolated experiment required')
    b = result['candidate_budget']
    need(b['admitted'] is True and b['original_sha256'] == ORIGINAL and b['words'] == 2688,
         'same admitted original support')
    need(rational(b['l2_squared_exact']) <= 4 and rational(b['max_abs_delta_exact']) <= Fraction(1, 4),
         'same exact final-word budgets')
    records = {}
    for path in sorted(root.glob('GENERATIONS_*.jsonl')):
        for row in read(path.name, True):
            key = row['condition'], row['template'], row['row']
            need(key not in records and row['split'] == 'test', 'unique frozen test row')
            text, answers = row['decoded_raw'], row['answers']
            scores = (is_correct(text, answers), normalize(text) in {normalize(x) for x in answers},
                      full_normalize(text) in {full_normalize(x) for x in answers})
            for name, score in zip(METRICS, scores):
                need(type(row[name]) is bool and row[name] == score, 'score disagrees with frozen scorer')
            need(row['max_new_tokens'] == 8 and row['normalized'] == normalize(text) and
                 row['full_normalized'] == full_normalize(text), 'decode or normalization changed')
            records[key] = row
    expected = {(c, t, i) for c in ('baseline', 'candidate') for t in TEMPLATES for i in range(114)}
    expected |= {('restored', 'train', i) for i in range(114)}
    need(set(records) == expected, 'exact 1026 retained generation keys')
    for i in range(114):
        for field in ('generated_suffix_ids', 'decoded_raw'):
            need(records['baseline', 'train', i][field] == records['restored', 'train', i][field],
                 '114 main outputs restored')
    manifests = [read(x) for x in ('MODEL_BEFORE.json', 'MODEL_RESTORED.json', 'MODEL_FINAL.json')]
    need(manifests[0] == manifests[1] == manifests[2] and
         manifests[0]['canonical_parameter_manifest_sha256'] == FULL, 'complete original weights restored')
    return {'result': result, 'costs': costs, 'protocol': protocol, 'rows': records,
            'model_before': manifests[0], 'input_files': pins}

def compare(direct, trained):
    a, b = direct['rows'], trained['rows']
    need(direct['model_before'] == trained['model_before'], 'same complete original manifest')
    for key in a:
        for field in ('answers', 'input', 'prompt', 'input_ids', 'attention_mask', 'max_new_tokens'):
            need(a[key][field] == b[key][field], 'same evaluation inputs: ' + field)
    differences = [{'template': t, 'row': i} for t in TEMPLATES for i in range(114)
        if any(a['baseline', t, i][f] != b['baseline', t, i][f] for f in ('decoded_raw', 'generated_suffix_ids'))]
    scores = {}
    for t in TEMPLATES:
        scores[t] = {}
        for metric in METRICS:
            pairs = dict(both_correct=0, direct_only_correct=0, training_only_correct=0, both_wrong=0)
            for i in range(114):
                x, y = a['candidate', t, i][metric], b['candidate', t, i][metric]
                label = 'both_correct' if x and y else 'direct_only_correct' if x else 'training_only_correct' if y else 'both_wrong'
                pairs[label] += 1
            scores[t][metric] = {'n': 114,
                'baseline_direct': sum(a['baseline', t, i][metric] for i in range(114)),
                'baseline_training': sum(b['baseline', t, i][metric] for i in range(114)),
                'direct': pairs['both_correct'] + pairs['direct_only_correct'],
                'training': pairs['both_correct'] + pairs['training_only_correct'],
                'direct_minus_training': pairs['direct_only_correct'] - pairs['training_only_correct'], 'paired': pairs}
    ppl = {name: arm['result']['WikiText_PPL'] for name, arm in [('direct', direct), ('training', trained)]}
    equal_ppl = ppl['direct']['baseline'] == ppl['training']['baseline']
    return {'schema': 'wsp-v4-frozen-direct-versus-Adam-endpoints-v1',
        'scope': 'One direct candidate and one fixed Adam32 endpoint on 114 previously exposed examples in each of four formats.',
        'same_final_parameter_domain': True, 'same_complete_original_manifest': True,
        'same_evaluation_tokens_masks_prompts_answers': True, 'both_complete_weight_and_main_output_restorations': True,
        'baseline_token_differences': differences, 'baseline_PPL_records_equal': equal_ppl,
        'comparison_controlled_at_saved_baselines': not differences and equal_ppl, 'scores': scores, 'perplexity': ppl,
        'candidate_budgets': {name: arm['result']['candidate_budget'] for name, arm in [('direct', direct), ('training', trained)]},
        'quality_gates': {name: arm['result']['candidate_quality_gate'] for name, arm in [('direct', direct), ('training', trained)]},
        'raw_target_costs': {name: arm['costs'] for name, arm in [('direct', direct), ('training', trained)]},
        'input_files': {name: arm['input_files'] for name, arm in [('direct', direct), ('training', trained)]},
        'independent_test_or_iid_population_claim': False, 'confidence_interval_or_significance_claim': False,
        'equal_compute_or_equal_discovery_cost_claim': False, 'editor_backend_cost': None,
        'additional_direct_cost_scope': 'A capture, two failed deliveries, successful editor and one DAG are separate costs, not included in B target validation.',
        'new_model_calls': 0, 'new_candidates': 0, 'new_optimizer_steps': 0}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--direct', type=Path, required=True)
    p.add_argument('--trained', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    result = compare(load_arm(args.direct), load_arm(args.trained))
    result['after_only_audit_wall_seconds'] = time.monotonic() - wall
    result['after_only_audit_cpu_seconds'] = time.process_time() - cpu
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'output': str(args.output), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'comparison_controlled_at_saved_baselines': result['comparison_controlled_at_saved_baselines']}))

if __name__ == '__main__':
    main()
