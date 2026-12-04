"""Portable byte, pairing, count and exact-moment audit; no model or network."""
from collections import defaultdict
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


def require(condition, label):
    if not condition:
        raise ValueError(label)


def exact_mean(values):
    return sum(values, Fraction(0))/len(values)



class FrozenEvidence:
    """Read original named payloads from separately bounded evidence assets."""

    def __init__(self, root):
        layout_raw = (root/'EVIDENCE_LAYOUT.json').read_bytes()
        require(hashlib.sha256(layout_raw).hexdigest() == '0f8795cb62551f02c569479e80356c9fb3f40b6855b36920254d2680454c6fb9', 'layout SHA256')
        layout = json.loads(layout_raw)
        self.payloads = {}
        for asset in layout['assets']:
            raw = (root/asset['path']).read_bytes()
            require(len(raw) == asset['bytes'] <= 512000, 'bounded asset')
            require(hashlib.sha256(raw).hexdigest() == asset['sha256'], 'asset SHA256')
            if 'original_path' in asset:
                self.payloads[asset['original_path']] = raw
            else:
                with tarfile.open(fileobj=io.BytesIO(raw), mode='r:xz') as records:
                    names = records.getnames()
                    require(len(names) == len(set(names)), 'unique record paths')
                    require(set(names) == set(asset['original_paths']), 'complete record paths')
                    for member in records.getmembers():
                        require(member.isfile() and member.size <= 512000, 'regular bounded record')
                        require(member.name not in self.payloads, 'unique original payload')
                        self.payloads[member.name] = records.extractfile(member).read()
        require(hashlib.sha256(self.read('BUNDLE_MANIFEST.json')).hexdigest() ==
                layout['original_manifest_sha256'], 'original manifest SHA256')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def namelist(self):
        return list(self.payloads)

    def read(self, name):
        return self.payloads[name]


def main():
    root = Path(__file__).resolve().parent
    with FrozenEvidence(root) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), 'unique archive entries')
        manifest = json.loads(archive.read('BUNDLE_MANIFEST.json'))
        require(set(names) == {x['path'] for x in manifest['files']} | {'BUNDLE_MANIFEST.json'}, 'complete manifest')
        for row in manifest['files']:
            data = archive.read(row['path'])
            require(len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'], row['path'])
        result = json.loads(archive.read('cpu_reanalysis_v1/RESULT.json'))
        scores = json.loads(archive.read('cpu_reanalysis_v1/PROBLEM_SCORES.json'))
        paired = json.loads(archive.read('cpu_reanalysis_v1/INDEPENDENT_PAIRED_STATISTICS.json'))
        marks = [json.loads(x) for x in gzip.decompress(archive.read('cpu_reanalysis_v1/SAMPLE_MARKS.jsonl.gz')).splitlines()]
        require(len(marks) == 10000, 'all original and exploratory answers')
        require(len(scores['ids']) == len(set(scores['ids'])) == 500, '500 unique problems')
        groups = defaultdict(list)
        for mark in marks:
            require(isinstance(mark['correct'], bool) and isinstance(mark['n_tokens'], int), 'discrete marks')
            groups[mark['condition'], mark['id']].append(mark)
        reconstructed = {}
        for condition, values in scores['scores'].items():
            per_problem = []
            condition_rows = []
            for problem in scores['ids']:
                rows = groups[condition, problem]
                require(sorted(r['sample'] for r in rows) == [0, 1, 2, 3], 'complete paired samples')
                per_problem.append(Fraction(sum(r['correct'] for r in rows), 4))
                condition_rows.extend(rows)
            require(per_problem == [Fraction(v) for v in values], 'exact per-problem score means')
            reported = result['conditions'][condition]
            require(sum(r['correct'] for r in condition_rows) == reported['correct_count'], 'exact accuracy count')
            require(abs(float(Fraction(sum(r['n_tokens'] for r in condition_rows), 2000))-reported['diagnostics']['mean_tokens']) <= 1e-12, 'mean token count')
            require({label:sum(r['finish_reason'] == label for r in condition_rows) for label in reported['finish_counts']} == reported['finish_counts'], 'finish counts')
            reconstructed[condition] = per_problem
        c1, c2, c3, c4 = [reconstructed[c] for c in ['think35__base','think35__edited','nothink35__base','nothink35__edited']]
        differences = {'primary':[a-b for a,b in zip(c2,c3)], 'nonthinking':[a-b for a,b in zip(c4,c3)]}
        expected = {'primary':Fraction(157,2000), 'nonthinking':Fraction(2,125)}
        pair_keys = {'primary':'primary_D1_c2_minus_c3', 'nonthinking':'secondary_D2_c4_minus_c3'}
        for name, values in differences.items():
            require(exact_mean(values) == expected[name], 'exact paired mean '+name)
            variance = sum((v-expected[name])**2 for v in values)/(len(values)-1)
            require(variance == Fraction(paired[pair_keys[name]]['variance_exact']), 'exact paired sample variance '+name)
        interaction = [b-a-d+c for a,b,c,d in zip(c1,c2,c3,c4)]
        require(exact_mean(interaction) == Fraction(419,1000), 'exact paired configuration interaction')
        require(result['published_vs_recomputed_discrepancies'] == [] and result['independent_vs_official_statistics_discrepancies'] == [], 'retained original statistical agreement')
        require(result['model_forward_calls'] == 0 and result['gpu_used'] is False, 'scope')
    print(json.dumps({'status':'PASS','manifest_payloads':len(manifest['files']), 'answers':len(marks),
                      'paired_problems':500, 'conditions':len(reconstructed), 'independent_model_inference':False,
                      'primary_mean_exact':str(expected['primary']), 'nonthinking_mean_exact':str(expected['nonthinking']),
                      'configuration_interaction_exact':'419/1000',
                      'ci_tost_recomputation':'included frozen SciPy scripts and original execution; not rerun by this portable checker'}, sort_keys=True))


if __name__ == '__main__':
    main()
