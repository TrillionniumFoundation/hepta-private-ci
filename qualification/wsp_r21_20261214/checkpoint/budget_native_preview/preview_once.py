"""One predeclared m=1 budget-candidate preview, using the qualified HIA module.

This reads private checkpoint bytes but publishes only counts, identities and
transaction evidence. It does not evaluate quality, norm admission or market data.
"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
QUALIFICATION_SHA = '61a9ef828d355112b79a0709cb5cda1b2af95f4f97a505e831da331b37afd421'
REPORTED_RUNTIME_COMMIT = '640f0daccf81c63fab67f50c76d4afd22a8eac39'


def digest(body):
    return sha256(body).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded_checkpoint(path):
    with Path(path).open('rb') as source:
        body = source.read(9989)
    require(len(body) == 9988, 'pinned checkpoint extent differs')
    return body


def publish_new(path, value):
    body = (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()
    with Path(path).open('xb') as output:
        output.write(body)
        output.flush()
    return digest(body)


def run(runtime, source_path, candidate_path, candidate_sha, evidence_path):
    runtime = Path(runtime).resolve(strict=True)
    attempt_path, result_path = ROOT / 'actual_budget_attempt.json', ROOT / 'actual_budget_result.json'
    require(not attempt_path.exists() and not result_path.exists(), 'one-shot preview already attempted; refusing duplicate application')
    module_root = runtime / 'examples/wsp21/tensor_preview'
    qualification_bytes = (module_root / 'qualification.json').read_bytes()
    require(digest(qualification_bytes) == QUALIFICATION_SHA, 'Runtime qualification identity changed')
    qualification = json.loads(qualification_bytes)
    require(qualification['passed'] and len(qualification['cases']) == 13, 'Runtime qualification did not pass')
    for name, expected in qualification['artifacts_sha256'].items():
        require(digest((module_root / name).read_bytes()) == expected, 'Runtime source/build identity changed: ' + name)
    source, candidate = bounded_checkpoint(source_path), bounded_checkpoint(candidate_path)
    require(digest(source) == SOURCE_SHA, 'source identity changed')
    require(digest(candidate) == candidate_sha and len(candidate_sha) == 64, 'candidate identity changed')
    require(candidate[:472] == source[:472], 'candidate changed the literal header')
    before_words, after_words = (np.frombuffer(body[472:], dtype='<u4') for body in (source, candidate))
    bit_changed = before_words != after_words
    numeric_changed = before_words.view('<f4') != after_words.view('<f4')
    permit = np.zeros(2379, dtype='u1')
    permit[1610:2378] = 1
    require(not np.any(bit_changed[permit == 0]), 'candidate changed protected words')
    evidence_bytes = Path(evidence_path).read_bytes()
    evidence_identity = {'name': Path(evidence_path).name, 'sha256': digest(evidence_bytes)}
    sys.path.insert(0, str(runtime))
    module = importlib.import_module('examples.wsp21.tensor_preview.preview')
    require(Path(module.__file__).resolve() == module_root / 'preview.py', 'unexpected Runtime import location')
    attempt = {'schema': 'hepta.wsp21.actual-budget-preview-attempt.v1',
               'candidate_choice': 'm=1, declared before candidates or their quality results were read',
               'created_at_utc': datetime.now(timezone.utc).isoformat(),
               'source_sha256': SOURCE_SHA, 'candidate_sha256': candidate_sha,
               'selection': {'tensor': 'model.scorer.3.A', 'flat_indices': list(range(768))},
               'qualification_sha256': QUALIFICATION_SHA,
               'runtime_commit_reported_by_parent': REPORTED_RUNTIME_COMMIT,
               'runtime_source_hashes_verified': qualification['artifacts_sha256'],
               'norm_evidence_identity_only': evidence_identity,
               'script_sha256': digest(Path(__file__).read_bytes())}
    attempt_sha = publish_new(attempt_path, attempt)
    started = time.perf_counter()
    preview = None
    result = {'schema': 'hepta.wsp21.actual-budget-native-preview.v1', 'passed': False,
              'attempt_sha256': attempt_sha, 'source_sha256': SOURCE_SHA,
              'candidate_sha256': candidate_sha, 'bit_changed_f32_words': int(bit_changed.sum()),
              'numeric_changed_f32_words': int(numeric_changed.sum()),
              'bit_only_equal_value_words': int(np.count_nonzero(bit_changed & ~numeric_changed)),
              'allowed_tensor': 'model.scorer.3.A', 'allowed_words': 768,
              'protected_words': 1611, 'protected_words_changed': 0,
              'header_bytes_unchanged': True, 'norm_evidence_identity_only': evidence_identity,
              'full_norm_report_recomputed_by_this_preview': False,
              'production_admission': False, 'quality_evaluated': False,
              'scope': 'One private in-process application and reverse recovery of the predeclared m=1 candidate. No inference-quality, trading or production-admission claim.'}
    try:
        preview = module.Preview(source_path)
        require(preview.digest() == SOURCE_SHA, 'private baseline differs')
        with preview.apply(candidate, candidate_sha256=candidate_sha,
                           selection={'model.scorer.3.A': list(range(768))}):
            result['private_candidate_sha256'] = preview.digest()
            require(preview.snapshot() == candidate, 'native candidate readback differs')
        require(preview.applied == preview.restored == 1 and not preview.invalid, 'one-shot recovery did not complete')
        require(preview.snapshot() == source, 'private source readback differs')
        event = dict(preview.events[-1])
        event.pop('selection')
        result.update(passed=True, private_source_after_sha256=preview.digest(),
                      private_applications=preview.applied, private_restorations=preview.restored,
                      native_event=event)
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        if preview is not None:
            result.update(private_source_after_sha256=preview.digest(), instance_invalid=preview.invalid,
                          private_applications=preview.applied, private_restorations=preview.restored)
    finally:
        result['wall_seconds'] = time.perf_counter() - started
        try:
            actual_after = bounded_checkpoint(source_path)
            result['source_file_after_sha256'] = digest(actual_after)
            result['source_file_unchanged'] = actual_after == source
            if not result['source_file_unchanged']:
                result['passed'] = False
        except BaseException as error:
            result.update(passed=False, source_file_unchanged=False, source_after_error=type(error).__name__)
        result_sha = publish_new(result_path, result)
    print(json.dumps({'result_sha256': result_sha, **result}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--candidate-sha256', required=True)
    parser.add_argument('--budget-evidence', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.runtime, args.source, args.candidate, args.candidate_sha256, args.budget_evidence))
