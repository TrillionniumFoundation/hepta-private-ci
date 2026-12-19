#!/usr/bin/env python3
"""Recompute refiner diagnostic summaries; no PyTorch, model loading, or tuning."""
import argparse
import hashlib
import json
import random
import statistics
from pathlib import Path


def analyze(raw):
    r = json.loads(raw)
    source_sha = '9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804'
    result_sha = '4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138'
    assert hashlib.sha256(raw).hexdigest() == result_sha
    assert r['complete'] and r['source_sha256'] == source_sha
    out = dict(source_sha256=source_sha, result_sha256=result_sha,
               summary=[], training_action_counts=[], cost_thresholds={})
    for mode in ('hepta', 'ordinary'):
        for split in ('test', 'ood'):
            rr = [x for x in r['runs'] if x['mode'] == mode]
            assert [x['seed'] for x in rr] == [11, 23, 37]
            row = dict(mode=mode, split=split, seeds=[x['seed'] for x in rr])
            for k in ('utility', 'net'):
                vals = [x['evaluation'][split]['equal'][k] -
                        x['evaluation'][split]['none'][k] for x in rr]
                row['equal_minus_none_' + k] = dict(per_seed=vals, mean=statistics.mean(vals))
            row['equal_minus_none_losses'] = {
                k: statistics.mean(x['evaluation'][split]['equal']['losses'][k] -
                   x['evaluation'][split]['none']['losses'][k] for x in rr)
                for k in ('text', 'audio', 'image', 'video')}
            vals = [x['evaluation'][split]['offline_oracle']['net'] -
                    x['evaluation'][split]['none']['net'] for x in rr]
            row['offline_oracle_minus_none_net'] = dict(per_seed=vals, mean=statistics.mean(vals))
            out['summary'].append(row)
    for seed in (11, 23, 37):
        rng = random.Random(seed)
        pairs = [(rng.randrange(4), rng.randrange(4)) for _ in range(80)]
        out['training_action_counts'].append(dict(seed=seed,
            modality_actions={name: sum(a == i for pair in pairs for a in pair)
                for i, name in enumerate(('text', 'audio', 'image', 'video'))},
            same_modality_twice={name: sum(pair == (i, i) for pair in pairs)
                for i, name in enumerate(('text', 'audio', 'image', 'video'))}))
    for name, a in zip(('text', 'audio', 'image', 'video'), (2352, 2352, 2448, 4176)):
        out['cost_thresholds'][name] = dict(static_one_refine_vs_none=.01 * a / 18336,
            feedback_refine_stop_vs_none=.01 * (a + 3264) / 18336,
            feedback_refine_stop_vs_feedback_stop=.01 * (a + 1632) / 18336)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('result', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(analyze(args.result.read_bytes()), indent=2) + '\n')
