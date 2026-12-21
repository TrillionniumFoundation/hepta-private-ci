"""Verify saved official outputs without another program run or model forward."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.upstream))
    import numpy as np
    from weightcode.common.identity import params_sha256
    summary = json.loads((args.run / 'result.json').read_text())
    pre = json.loads((args.evidence / 'replay_preregistration.json').read_text())
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_SELF)
    instance = args.out / 'downloads/hf/weights/instances/ncc5c260f'
    delta_path = args.run / 'replay/run/out/deltas.npz'
    with np.load(instance / 'model.npz', allow_pickle=False) as archive:
        base = {key: archive[key] for key in archive.files}
    with np.load(delta_path, allow_pickle=False) as archive:
        delta = {key: archive[key] for key in archive.files}
    assert set(delta) == {'tok_emb.weight', 'head.weight', 'head.bias'}
    child = {key: value.copy() for key, value in base.items()}
    for key, change in delta.items():
        assert change.shape == base[key].shape and base[key].dtype == np.float32
        assert np.isfinite(change).all()
        child[key] = (base[key].astype(np.float64) + change.astype(np.float64)).astype(np.float32)
    changed = {key: int(np.count_nonzero(child[key] != base[key])) for key in delta}
    private = json.loads((instance / 'private.json').read_text())
    delta_file_hash = hashlib.sha256(delta_path.read_bytes()).hexdigest()
    checks = {
        'official_exit_zero': json.loads((args.evidence / 'replay_receipt.json').read_text())['returncode'] == 0,
        'official_matches_paper': summary['matches_paper'],
        'all_child_finite': all(np.isfinite(value).all() for value in child.values()),
        'base_hash_matches_private': params_sha256(base) == private['model_sha256'],
        'delta_file_hash_matches_official': delta_file_hash == summary['replay']['deltas_sha256'],
        'independent_child_hash_matches_preregistered': params_sha256(child) == pre['expected_child_sha256'],
        'exact_change_count_257': sum(changed.values()) == 257,
        'new_full_2568': summary['new']['n'] == 2568,
        'old_full_1000': summary['old']['n'] == 1000,
        'old_no_fixed_or_broken': summary['old']['fixed'] == 0 and summary['old']['broken'] == 0,
    }
    after = resource.getrusage(resource.RUSAGE_SELF)
    audit = {
        'identity': pre['identity'], 'checked_unix': time.time(),
        'method': 'Independent FP64 base+saved-delta then FP32 cast; semantic parameter hashes and byte-level NPZ hash; no program execution and no model forward',
        'checks': checks, 'all_checks_pass': all(checks.values()),
        'base_sha256': params_sha256(base), 'delta_npz_sha256': delta_file_hash,
        'delta_semantic_sha256': params_sha256(delta), 'child_sha256': params_sha256(child),
        'changed_by_tensor': changed, 'all_parameters': sum(value.size for value in base.values()),
        'additional_model_forwards': 0, 'additional_weight_program_executions': 0,
        'wall_seconds': time.monotonic() - start,
        'user_cpu_seconds': after.ru_utime - before.ru_utime,
        'system_cpu_seconds': after.ru_stime - before.ru_stime,
        'prior_audit_correction': 'First audit compared semantic delta hash to a file hash; corrected after inspecting upstream harness/program.py. Saved as identity_audit_attempt1.json; no scientific replay repeated.',
    }
    (args.evidence / 'independent_identity_audit.json').write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps(audit, indent=2))
    return 0 if audit['all_checks_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
