"""Read-only scalar checks of archived endpoint diagnostics; never runs a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mean(values):
    return math.fsum(float(v) for v in values)/len(values)


def check(directory):
    directory = Path(directory)
    result = json.loads((directory/'result.json').read_text())
    if sha(directory/'result.json') != 'efc7283fabdb0ab121cf1328c1a4c0c0f7a1f6a7ec790244d3f165b88406cd82':
        raise ValueError('unexpected original first result')
    output = {'schema': 'hepta.pythia-first-result-independent-readback.v1',
              'result_sha256': sha(directory/'result.json'), 'tolerance_absolute': 1e-10,
              'model_forwards': 0, 'gram_solves': 0, 'new_candidates': 0,
              'scope': 'independent scalar aggregation and endpoint identity from saved rows; no re-evaluation of full logits',
              'saved_models': {}, 'panels': {}, 'checks': []}
    def equal(name, actual, expected):
        error = abs(actual-expected)
        output['checks'].append({'name': name, 'absolute_error': error, 'passed': error <= 1e-10})
        if error > 1e-10:
            raise ValueError(name)
    for mode in ('saved_f64', 'saved_f32'):
        root = directory/mode
        manifest = json.loads((root/'MANIFEST.json').read_text())
        if sha(root/'MANIFEST.json') != result[mode+'_storage']['manifest_sha256']:
            raise ValueError('saved manifest identity')
        if manifest['binding'] != result['saved_binding']:
            raise ValueError('saved parent/protocol binding')
        for file in manifest['files']:
            path = root/file['file']
            if Path(file['file']).name != file['file'] or sha(path) != file['sha256']:
                raise ValueError('saved file identity')
            value = np.load(path, allow_pickle=False)
            if list(value.shape) != file['shape'] or value.dtype.str != file['dtype'] or not np.isfinite(value).all():
                raise ValueError('saved shape/dtype/finiteness')
        output['saved_models'][mode] = {'manifest_sha256': sha(root/'MANIFEST.json'),
            'columns': manifest['columns'], 'anchors': manifest['anchors'], 'dtype': manifest['dtype']}
    for mode, panels in result['replays'].items():
        output['panels'][mode] = {}
        for name, reported in panels.items():
            path = directory/reported['per_row_file']
            if sha(path) != reported['per_row_file_sha256']:
                raise ValueError('row artifact identity')
            with np.load(path, allow_pickle=False) as saved:
                row = {k: saved[k] for k in saved.files}
            count = len(row['parent_argmax'])
            equal(mode+'/'+name+'/rows', count, reported['rows'])
            changes = sum(int(a != b) for a, b in zip(row['parent_argmax'], row['candidate_argmax']))
            equal(mode+'/'+name+'/argmax_changes', changes, reported['argmax_changes'])
            info = {'rows': count, 'argmax_changes': changes,
                    'mean_kl': mean(row['kl_parent_candidate']),
                    'maximum_abs_logit_change': max(float(x) for x in row['max_abs_logit_change'])}
            equal(mode+'/'+name+'/kl', info['mean_kl'], reported['mean_kl_parent_candidate'])
            equal(mode+'/'+name+'/max_change', info['maximum_abs_logit_change'], reported['max_abs_logit_change'])
            if 'labels' in row:
                info.update(parent_correct=sum(int(a == b) for a, b in zip(row['parent_argmax'], row['labels'])),
                            candidate_correct=sum(int(a == b) for a, b in zip(row['candidate_argmax'], row['labels'])),
                            parent_nll=mean(row['parent_nll']), candidate_nll=mean(row['candidate_nll']),
                            mean_nll_change=mean(row['nll_change']),
                            mean_endpoint_direction=mean(row['nll_directional_derivative_at_zero']))
                for key, reported_key in (('parent_correct','parent_correct'), ('candidate_correct','candidate_correct'),
                    ('parent_nll','parent_mean_nll'), ('candidate_nll','candidate_mean_nll'),
                    ('mean_nll_change','mean_nll_change'),
                    ('mean_endpoint_direction','mean_nll_directional_derivative_at_zero')):
                    equal(mode+'/'+name+'/'+key, info[key], reported[reported_key])
                identities = [float(d)-float(k)-float(f) for d, k, f in zip(
                    row['nll_change'], row['kl_parent_candidate'], row['nll_directional_derivative_at_zero'])]
                info['max_endpoint_identity_error'] = max(abs(x) for x in identities)
                equal(mode+'/'+name+'/deltaNLL=KL+Fprime', info['max_endpoint_identity_error'], 0)
                directions = [float(a)-float(b)-float(c) for a,b,c in zip(row['parent_expected_logit_change'],
                    row['label_logit_change'], row['nll_directional_derivative_at_zero'])]
                equal(mode+'/'+name+'/direction', max(abs(x) for x in directions), 0)
                if 'article_index' in row:
                    unique = sorted(set(int(x) for x in row['article_index']))
                    article = [mean([d for d,g in zip(row['nll_change'], row['article_index']) if int(g)==u]) for u in unique]
                    tail = sorted(article, reverse=True)[:math.ceil(len(article)/4)]
                    info['worst_quarter_article_cvar'] = mean(tail)
                    equal(mode+'/'+name+'/articleCVaR', info['worst_quarter_article_cvar'],
                          reported['worst_quarter_article_cvar_nll_change'])
            output['panels'][mode][name] = info
    output['passed'] = all(x['passed'] for x in output['checks'])
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise FileExistsError(arguments.output)
    report = check(arguments.directory)
    arguments.output.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps({'passed': report['passed'], 'checks': len(report['checks']), 'output': str(arguments.output)}))
