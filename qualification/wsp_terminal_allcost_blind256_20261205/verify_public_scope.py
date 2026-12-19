"""Verify the narrowed public aggregate package, not the original experiment."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json

root = Path(__file__).resolve().parent
checks = 0
def require(ok, label):
    global checks
    if not ok:
        raise AssertionError(label)
    checks += 1

manifest = json.loads((root / 'MANIFEST.json').read_bytes())
expected = set(manifest['files']) | {'MANIFEST.json'}
require({p.name for p in root.iterdir() if p.name != '__pycache__'} == expected,
        'only public whitelist files')
for name, pin in manifest['files'].items():
    raw = (root / name).read_bytes()
    require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], name)
summary = json.loads((root / 'SUMMARY.json').read_bytes())
require(summary['status'] == 'COMPLETE_ALL_FIXED_CANDIDATES_AND_WORLDS', 'complete original evaluation')
require(summary['feature_calls'] == 128 and summary['policy_calls'] == 512
        and summary['ndu_calls'] == 512, 'original forward invocation accounting')
require(summary['independent_graph_checks'] == 6862250, 'original graph check count')
contrasts = 0
for domain in ('iid', 'ood'):
    data = summary['statistics']['domains'][domain]
    require(data['n'] == 128, 'fixed domain size')
    for objective in ('linear', 'ndu'):
        report = data['objectives'][objective]
        require(len(report['models']) == 4 and len(report['contrasts']) == 7, 'complete fixed arms and contrasts')
        for name, model in report['models'].items():
            require(model['all_state_retention'] is False and model['negative_states'] > 0,
                    'retention failure remains visible')
            require(model['negative_states'] + model['unresolved_states'] <= model['states'],
                    'candidate-specific state accounting')
        for row in report['contrasts']:
            contrasts += 1
            interval = row['simultaneous_95_percent_population_interval']
            require(Fraction(interval['lo']) <= 0 <= Fraction(interval['hi'])
                    and row['positive_population_gain_certified'] is False, 'no certified population gain')
            finite = row['finite_mean_gain']
            require(Fraction(finite['lo']) <= Fraction(finite['hi']), 'ordered finite enclosure')
            require(sum(row[k] for k in ['negative_roots','positive_roots','unresolved_roots','zero_roots']) == 128,
                    'all roots accounted for each contrast')
            if domain == 'ood' and row['baseline'] == 'original':
                require(Fraction(finite['hi']) < 0, 'negative OOD finite means retained')
require(contrasts == 28, 'complete simultaneous contrast family')
ref = json.loads((root / 'PRIVATE_EVIDENCE_REFERENCE.json').read_bytes())
require(ref['previous_public_history_erased'] is False and ref['current_public_raw_reconstruction'] is False,
        'publication limits retained')
print(json.dumps(dict(status='PASS_PUBLIC_AGGREGATE_INTEGRITY', checks=checks,
                     original_scientific_experiment_rerun=False, raw_evidence_verified_by_this_script=False)))
