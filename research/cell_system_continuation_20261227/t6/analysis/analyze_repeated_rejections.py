"""Post-hoc accounting of identical refusals in the frozen T6 record."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path


def analyze(path):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    by_budget = defaultdict(list)
    for offset in range(0, len(rows), 2):
        intent, completed = rows[offset:offset + 2]
        assert intent['phase'] == 'intent' and completed['phase'] == 'completed'
        assert all(intent[k] == completed[k] for k in ['seed', 'budget', 'arm', 'iteration'])
        if completed['arm'] != 'observed_guarded' or completed['accepted']:
            continue
        key = {k: completed[k] for k in ['seed', 'budget', 'before_q32', 'candidate_q32', 'model_sha256', 'confidence_box_sha256', 'guard']}
        key['native_arguments'] = intent['native_arguments']
        key['controlled_gradient'] = intent['controlled_gradient']
        by_budget[completed['budget']].append(json.dumps(key, sort_keys=True, separators=(',', ':')))
    groups = {str(b): {'refused_proposals': len(values), 'distinct_complete_numerical_inputs': len(set(values)), 'repetitions_after_first': len(values) - len(set(values))} for b, values in sorted(by_budget.items())}
    assert groups == {'256': {'refused_proposals': 384, 'distinct_complete_numerical_inputs': 24, 'repetitions_after_first': 360}, '2048': {'refused_proposals': 128, 'distinct_complete_numerical_inputs': 8, 'repetitions_after_first': 120}}
    return {'schema': 'hepta.cell.T6.repeated-rejection-analysis.v1', 'scope': 'Post-hoc deterministic record analysis; no scientific resampling, new fits, native calls, deployed cache or measured saving.', 'input_sha256': hashlib.sha256(raw).hexdigest(), 'groups': groups, 'total_refused_proposals': 512, 'distinct_complete_numerical_inputs': 32, 'repetitions_after_first': 480, 'native_calls_in_repetitions': 960, 'actual_calls_deleted_from_history': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('proposals', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = analyze(args.proposals)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result, sort_keys=True))
