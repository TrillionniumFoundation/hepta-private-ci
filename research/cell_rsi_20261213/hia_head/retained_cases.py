#!/usr/bin/env python3
"""Map three byte-pinned historical TRAIN inputs to the new numeric ABI.

No model outputs are computed here. This is neither a replacement for the
original canonical Rust codec nor a new scientific sample construction.
"""
import argparse
import base64
import json
from pathlib import Path

from corpus import make_frame, sha

PINS = {
    'parent.artifact.json': '0f818635e2ecdc63f7cdd180564eed7f0d929335a9cba3480d889d031d7ff500',
    'child.artifact.json': 'b2a34d0f0230c94601a9755a5979e59c11f9d078be176102f917232b453dd3c2',
    'TRAINING_PREFIX.json': 'f62bde7a2de9b629754f0db573953baec6195c3228ee0200bb07b2d182f50335',
}


def write_cases(inputs: Path, output: Path) -> dict:
    data = {}
    for name, digest in PINS.items():
        raw = (inputs/name).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Historical byte identity mismatch: ' + name)
        data[name] = json.loads(raw)
    prefix = data['TRAINING_PREFIX.json']
    assert len(prefix['rows']) == 64
    features = []
    for row in prefix['rows']:
        assert set(row) == {'index', 'pixels'} and len(row['pixels']) == 64
        assert all(type(v) is int and 0 <= v <= 16 for v in row['pixels'])
        features.append((row['index'], [v * (1 << 20) for v in row['pixels']]))
    count = 0
    with output.open('x') as stream:
        for head_name in ('parent', 'child'):
            head = data[head_name+'.artifact.json']
            assert head['profile'] == 'cell-head-affine-q24-v1'
            assert head['input_width'] == 64 and head['action_width'] == 10
            weights, biases = head['weights_q24'], head['bias_q24']
            assert len(weights) == 768 and len(biases) == 12
            assert all(type(v) is int for v in weights+biases)
            rows = [weights[i*64:(i+1)*64] for i in range(12)]
            for ordinal, (source_index, vector) in enumerate(features):
                frame = make_frame(vector, rows, biases, head['abstain_threshold_q24'])
                record = {'name': f'retained-{head_name}-train-prefix-{ordinal}',
                          'family': 'historical_trained_64d_head',
                          'source_row_index': source_index,
                          'head_source_sha256': PINS[head_name+'.artifact.json'],
                          'feature_source_sha256': PINS['TRAINING_PREFIX.json'],
                          'frame_base64': base64.b64encode(frame).decode()}
                stream.write(json.dumps(record, sort_keys=True, separators=(',', ':'))+'\n')
                count += 1
    return {'case_count': count, 'head_count': 2, 'shared_input_rows': 64,
            'new_scientific_samples': 0, 'outputs_computed': False,
            'jsonl_sha256': sha(output.read_bytes()), 'source_pins': PINS}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(write_cases(args.inputs, args.output), indent=2, sort_keys=True))
