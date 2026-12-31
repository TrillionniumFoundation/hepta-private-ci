"""Evaluate the real-suffix budget theorem on verified frozen construction data."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

from joint_port_envelope import pair_envelope


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extraction', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    source, output = Path(args.extraction), Path(args.output)
    output.mkdir(mode=0o700, exist_ok=False)
    terminal_raw = (source/'terminal.private.json').read_bytes()
    terminal = json.loads(terminal_raw)
    if terminal['status'] != 'COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION':
        raise ValueError('Completed actual extraction required')
    records = {item['name']: item for item in terminal['artifacts']}
    for name, item in records.items():
        raw = (source/name).read_bytes()
        if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
            raise ValueError('Frozen artifact identity changed')
    heads = np.load(source/'head_weights.private.npz', allow_pickle=False)
    results, summaries = {}, {}
    for parent in ('configured_parent', 'latest_retained'):
        prefix = parent+'__'
        data = np.load(source/(parent+'.features.private.npz'), allow_pickle=False)
        h, u, a, logits, labels = [data['training_'+key] for key in
            ('features', 'scorer1_input', 'scorer1_preactivation', 'logits', 'labels')]
        if h.shape != (32, 7, 768) or u.shape != h.shape or a.shape != (32, 7, 4):
            raise ValueError('Not the frozen construction geometry')
        norms = heads[prefix+'parent_layer_base_squared']
        r1, r3 = .005*math.sqrt(float(norms[0])), .005*math.sqrt(float(norms[1]))
        radius = .0025*math.sqrt(float(norms.sum()))
        w = (heads['base_scorer3_weight'].astype(float)+
             heads[prefix+'scorer3_B'].astype(float)@heads[prefix+'scorer3_A'].astype(float))[0]
        pairs = []
        for i, y in enumerate(labels.tolist()):
            for k in range(7):
                if k == y:
                    continue
                envelope = pair_envelope(u[i, y], u[i, k], a[i, y], a[i, k],
                    h[i, y], h[i, k], w, r1, r3, radius)
                margin = float(logits[i, y])-float(logits[i, k])
                required = .01-1e-5-margin
                pairs.append({'construction_index': i, 'correct_choice': y,
                    'rival_choice': k, 'actual_parent_margin': margin,
                    'required_increase': required,
                    'required_exceeds_numeric_envelope': required > envelope['upper'],
                    'budget_envelope': envelope})
        blocked = [x for x in pairs if x['required_exceeds_numeric_envelope']]
        worst = max(pairs, key=lambda x: x['required_increase']-x['budget_envelope']['upper'])
        summaries[parent] = {
            'construction_samples': 32, 'margin_pairs': len(pairs),
            'parent_correct_construction': int(np.sum(logits.argmax(1) == labels)),
            'converted_profile_radii_for_ideal_port_analysis': {
                'first_layer': r1, 'final_row': r3, 'joint': radius},
            'pairwise_numeric_envelope_exceedances': len(blocked),
            'construction_samples_with_exceedance': len(set(x['construction_index'] for x in blocked)),
            'largest_required_minus_numeric_envelope':
                worst['required_increase']-worst['budget_envelope']['upper'],
            'largest_gap_required_increase': worst['required_increase'],
            'largest_gap_envelope': worst['budget_envelope']['upper'],
            'maximum_numeric_envelope': max(x['budget_envelope']['upper'] for x in pairs),
            'local_taylor_tighter_pairs': sum(x['budget_envelope']['local_taylor_upper'] <
                x['budget_envelope']['lipschitz_upper'] for x in pairs),
            'numerical_diagnostics_only': True,
        }
        results[parent] = pairs
        data.close()
    heads.close()
    cost = {'evaluation_wall_seconds': time.perf_counter()-started_wall,
            'evaluation_cpu_seconds': time.process_time()-started_cpu,
            'scope': 'artifact verification and numeric envelope evaluation; excludes process start/imports',
            'model_loads': 0, 'model_forwards': 0, 'optimizer_updates': 0}
    public = {'schema': 'pft.actual-feature-joint-port-envelope.v1',
        'status': 'NUMERICAL_EVALUATION_OF_REAL_ARITHMETIC_THEOREM',
        'feature_extraction_identity': sha(terminal_raw),
        'frozen_input_sha256': {name: item['sha256'] for name, item in records.items()},
        'source_sha256': {name: sha((Path(__file__).parent/name).read_bytes()) for name in
            ('joint_port_envelope.py', 'evaluate_joint_port_envelope.py', 'JOINT_PORT_ENVELOPE_ZH.md')},
        'parents': summaries, 'cost': cost,
        'floating_evaluation_is_outward_rounded': False,
        'fp32_runtime_impossibility_proved': False,
        'production_adopted': False, 'independent_evaluation_qualified': False,
        'candidate_constructed': False,
        'scope': 'four first-layer rows plus final row; fixed prefix; anchored real GELU suffix',
        'next_required_check': 'independent theorem review; actual FP32 candidate replay when candidates exist'}
    (output/'PAIR_ENVELOPES.private.json').write_text(json.dumps(results, indent=2, allow_nan=False))
    (output/'JOINT_PORT_ENVELOPE_RESULTS.json').write_text(json.dumps(public, indent=2, allow_nan=False))
    print(json.dumps(public, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
