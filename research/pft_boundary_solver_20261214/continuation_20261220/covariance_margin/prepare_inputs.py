"""Prepare reference and separate observation windows before covariance solves."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from tokenizers import Tokenizer


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(sys.argv[1]).resolve()
    source = Path(__file__).resolve().parent
    previous = source.parent / 'output_margin/INPUTS.npz'
    corpus = root / 'data/alice.txt'
    tokenizer = root / 'model_cache/pythia-14m/tokenizer.json'
    expected = {previous: '012631f1a37f171431ae43dfaab762442f7b61552b0e3a255baa19e063360ff6',
                corpus: 'a3a27f8edbf7fcd9b8ba8435494440e24952deaa3e2f2d65192d4cb7ca403754',
                tokenizer: '870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2'}
    for path, digest in expected.items():
        if sha(path) != digest:
            raise ValueError(f'input differs: {path.name}')
    tokens = np.asarray(Tokenizer.from_file(str(tokenizer)).encode(corpus.read_text()).ids,
                        dtype=np.int64)
    arrays = {}
    with np.load(previous, allow_pickle=False) as old:
        for key in ['protection_contexts', 'protection_labels']:
            arrays[key] = old[key].copy()
        for case in ['case_01', 'case_02', 'case_03']:
            for kind in ['prompt', 'target']:
                arrays[case + '_' + kind] = old[case + '_' + kind].copy()
    reference_starts = 10000 + 128 * np.arange(128)
    holdout_starts = 30000 + 160 * np.arange(64)
    assert reference_starts[-1] + 128 < holdout_starts[0]
    assert holdout_starts[-1] + 128 < len(tokens)
    for label, starts in [('reference', reference_starts), ('holdout', holdout_starts)]:
        arrays[label + '_contexts'] = np.stack([tokens[i:i + 128] for i in starts])
        arrays[label + '_labels'] = tokens[starts + 128]
    with (source / 'INPUTS.npz').open('xb') as stream:
        np.savez_compressed(stream, **arrays)
    manifest = {'schema': 'pft.covariance-inputs.v1',
                'cases': [{'id': f'case_{i:02d}', 'role': 'same_fixed_Alice_target_new_reference_and_observation',
                           'target_length': len(arrays[f'case_{i:02d}_target'])} for i in (1, 2, 3)],
                'reference_starts': reference_starts.tolist(), 'retention_starts': holdout_starts.tolist(),
                'previous_observation_panel_reused_for_final_evaluation': False,
                'reference_windows_are_deterministic_not_iid': True,
                'pretraining_holdout_claim': False, 'real_model_calls': 0,
                'source_sha256': {p.name: digest for p, digest in expected.items()},
                'arrays': {k: {'shape': list(v.shape), 'dtype': str(v.dtype),
                               'sha256': hashlib.sha256(v.tobytes()).hexdigest()}
                           for k, v in arrays.items()},
                'archive_sha256': sha(source / 'INPUTS.npz')}
    with (source / 'INPUTS.json').open('x') as stream:
        json.dump(manifest, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'archive_sha256': manifest['archive_sha256'], 'model_calls': 0}))


if __name__ == '__main__':
    main()
