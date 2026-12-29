"""Root supplied provenance and source review. Templates cannot grant admission."""
from pathlib import Path
import pc_contract as C
import pc_io as io

def descriptors(review):
    rows = review.get('origin_originals')
    io.need(type(rows) is list and 1 <= len(rows) <= 8, 'One to eight genuine source/origin review originals')
    seen = set()
    for r in rows:
        io.need(type(r) is dict and set(r) == {'role', 'path', 'bytes', 'sha256'}
            and type(r['role']) is str and 0 < len(r['role']) <= 80 and r['role'] not in seen
            and type(r['bytes']) is int and 0 < r['bytes'] <= 1 << 20,
            'Complete bounded review-original descriptor')
        io.sha(r['sha256']); p = Path(r['path'])
        io.need(p.is_absolute() and str(p) == r['path'] and '..' not in p.parts, 'Exact root-supplied original path')
        seen.add(r['role'])
    return rows

def admit(source_sha, binding_raw, review_raw):
    binding, review = io.parse(binding_raw, 65536), io.parse(review_raw, 65536)
    io.need(binding == {'schema': C.PROFILE + '.binding', 'key': C.KEY + '-first',
        'source_manifest_sha256': source_sha, 'root': C.ROOT, 'output': C.OUTPUT,
        'root_review': io.pin(review_raw), 'baseline': C.BASELINE, 'trial': C.TRIAL,
        'cut_order': list(C.CUTS), 'new_evaluator_calls': 2, 'old_corner_calls': 0}, 'Exact fixed execution binding')
    io.need(review.get('schema') == C.PROFILE + '.root-review' and review.get('source_manifest_sha256') == source_sha
        and review.get('key') == C.KEY + '-first' and review.get('output') == C.OUTPUT
        and review.get('method_source_manifest_sha256') == C.METHOD_SHA
        and review.get('baseline') == C.BASELINE and review.get('trial') == C.TRIAL
        and review.get('historical_attribution_archive_sha256') ==
            '6c80ef8f185f56e56a9ba326d68b9ddbd4c7da7ea5156424aa7a93fce66e402b'
        and review.get('new_evaluator_calls') == 2 and review.get('old_corner_calls') == 0
        and review.get('candidate_adoption_authorized') is False
        and all(review.get(k) is True for k in C.FLAGS),
        'Root must explicitly review real origins and this new counterfactual interpretation')
    return descriptors(review)
