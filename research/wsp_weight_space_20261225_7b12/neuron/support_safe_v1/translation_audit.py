"""Post-hoc identity check on saved PMFs; no optimization or forward rollout.

This source was reconstructed after the environment reset.  The original
PMF_TRANSLATION_AUDIT.json remains the receipt of the first execution; running
this entry again must use a new output path and is an additional scalar audit.
"""
import argparse
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import sys
import tempfile
import time
import zipfile


def run(input_zip, artifacts):
    raw = input_zip.read_bytes()
    assert len(raw) == 727420
    assert hashlib.sha256(raw).hexdigest() == 'fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94'
    result_raw = (artifacts / 'RESULT.json').read_bytes()
    assert hashlib.sha256(result_raw).hexdigest() == 'c96ba1080c4ca1b0975b5058c0b64a7bc9ecfe1ab56e57cfd441e7557144a57a'
    result = json.loads(result_raw)
    fee = F(3602879701896397, 72057594037927936)
    started = time.process_time()
    checks = {}
    with tempfile.TemporaryDirectory(prefix='support-saved-pmf-audit-') as temp:
        folder = Path(temp)
        with zipfile.ZipFile(input_zip) as z:
            assert len(z.namelist()) == 29 and len(set(z.namelist())) == 29
            # Only immutable Python readers are materialized, no model/data files.
            for name in ('evidence.py', 'evidence_decode.py', 'io_tools.py', 'quantize.py', 'support_evidence.py'):
                (folder / name).write_bytes(z.read('code/' + name))
            sys.path.insert(0, str(folder))
            import evidence_decode
            import support_evidence
            for law in ('learned_exact', 'archived_independent'):
                parent = evidence_decode.pmf(z.read('PMF_' + law + '_e6.private.bin'))
                meta = result['metrics'][law]['support_safe']['PMF']
                candidate_raw = (artifacts / meta['file']).read_bytes()
                assert len(candidate_raw) == meta['bytes']
                assert hashlib.sha256(candidate_raw).hexdigest() == meta['sha256']
                candidate = support_evidence.decode_pmf(candidate_raw)
                assert all(n == 7 for _, n in parent)
                translated = {(reward + fee, 1): p for (reward, _), p in parent.items()}
                assert candidate == translated
                checks[law] = {'parent_atoms': len(parent), 'candidate_atoms': len(candidate),
                    'same_terminal_probability_atoms': True, 'exact_fee': str(fee),
                    'exact_expected_J_gain': str(F(5, 4) * fee + F(6, 100))}
    return {'schema': 'hepta-support-safe-reconstructed-translation-audit-v2',
        'completed': True, 'checks': checks, 'CPU_seconds': time.process_time() - started,
        'new_scalar_PMF_transformations': 2, 'new_forward_PMFs': 0,
        'new_optimization_DPs': 0, 'new_Actor_calls': 0, 'new_worlds': 0}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--artifacts', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    assert not args.output.exists(), 'never overwrite an earlier audit receipt'
    answer = run(args.input, args.artifacts)
    with args.output.open('x') as stream:
        json.dump(answer, stream, sort_keys=True, indent=2)
        stream.write('\n')
