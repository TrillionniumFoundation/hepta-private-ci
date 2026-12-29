"""Score two flat JSON prediction arrays. Output contains no benchmark text."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalize(value):
    if value is None:
        return ''
    if not isinstance(value, str):
        raise ValueError('each prediction must be a string or null')
    return value.strip().casefold()


def score(folder, original_path, rename_path):
    manifest = json.loads((folder/'manifest.json').read_bytes())
    if manifest['questions'] != 4000:
        raise ValueError('unexpected sample count')

    def read(name):
        raw = (folder/(name+'.json')).read_bytes()
        if manifest['output_sha256'][name+'.json'] != sha(raw):
            raise ValueError('artifact digest mismatch')
        return json.loads(raw)

    def answers(path):
        predictions = json.loads(path.read_bytes())
        if not isinstance(predictions, list) or len(predictions) != manifest['questions']:
            raise ValueError('predictions have wrong shape')
        return list(map(normalize, predictions))

    a, b = answers(original_path), answers(rename_path)
    g = list(map(normalize, read('gold')))
    h = list(map(normalize, read('renamed_gold')))
    provenance = read('provenance')
    maps = read('alias_maps')
    groups = defaultdict(list)
    for row, (task, story, seq, line, support, lag, seen) in enumerate(provenance):
        groups['all'].append(row)
        groups['qa'+str(task)].append(row)
        groups['lag_'+('0' if lag == 0 else '1_to_3' if lag <= 3 else '4_plus')].append(row)
        groups['facts_'+('1_to_5' if seen <= 5 else '6_to_20' if seen <= 20 else '21_plus')].append(row)
    if len(groups['all']) != len(a) or len(g) != len(h) or len(h) != len(a):
        raise ValueError('missing rows')

    def aggregate(rows):
        exact_a = [a[i] == g[i] for i in rows]
        exact_b = [b[i] == h[i] for i in rows]
        n = len(rows)
        both, lost, gained, equiv = 0, 0, 0, 0
        stories = defaultdict(list)
        for i, x, y in zip(rows, exact_a, exact_b, strict=True):
            story = provenance[i][1]
            equiv += int(bool(a[i]) and maps[story].get(a[i]) == b[i])
            both += x and y
            lost += x and not y
            gained += y and not x
            stories[story].append((x,y))
        result = dict(n=n, correct=sum(exact_a), renamed_correct=sum(exact_b),
                      accuracy=sum(exact_a)/n, renamed_accuracy=sum(exact_b)/n,
                      declined=sum(not a[i] for i in rows), renamed_declined=sum(not b[i] for i in rows),
                      both=both, lost_after_rename=lost, gained_after_rename=gained,
                      neither=n-both-lost-gained, paired_accuracy=both/n,
                      held_after_rename=both/sum(exact_a) if any(exact_a) else None,
                      equivariant_nonempty=equiv, equivariance=equiv/n)
        return result, stories

    report = {}
    for name, rows in groups.items():
        report[name], stories = aggregate(rows)
        if name == 'all' or name.startswith('qa'):
            report[name].update(stories=len(stories),
                all_correct=sum(all(x for x,y in s) for s in stories.values()),
                all_renamed_correct=sum(all(y for x,y in s) for s in stories.values()),
                all_both_correct=sum(all(x and y for x,y in s) for s in stories.values()))
    return dict(metrics=report, scorer_sha256=sha(Path(__file__).read_bytes()),
                manifest_sha256=sha((folder/'manifest.json').read_bytes()),
                prediction_sha256=sha(original_path.read_bytes()),
                renamed_prediction_sha256=sha(rename_path.read_bytes()))


if __name__=='__main__':
    print(json.dumps(score(*map(Path, sys.argv[1:])), indent=2, sort_keys=True, allow_nan=False))
