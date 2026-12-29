"""A predeclared research comparison. This program never activates a controller."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .replay import SIZES,summary

BASES = ('no_stem','compact_mix','ema','constant','unmodified')


def check(card):
    stats = summary(card['streams'])
    if any(stats[k]!=card[k] for k in ('repos','n','methods')):
        raise ValueError('score mismatch')
    tests = {}
    n = len(stats['repos'])
    for name in BASES:
        r = stats['methods'][name]
        dif = r['leave_one_out']
        tests[name] = dict(mean_difference=r['inside_minus'],wins=r['inside_wins'],
                           losses=r['inside_losses'],largest_omission=max(dif,default=None),
                           accepted=bool(n>=6 and r['inside_minus']<0 and
                               2*r['inside_wins']>n and dif and max(dif)<0))
    return dict(size=card['size'],eligible_research_candidate=all(t['accepted'] for t in tests.values()),
                n_repos=n,events=stats['n'],streams=len(stats['streams']),
                outside_max=card['paired_max'],evaluation=tests,
                primary={k:v['repository_mean'] for k,v in stats['methods'].items()},
                pooled={k:v['pooled'] for k,v in stats['methods'].items()})


def measure(folder,panel):
    digest = sha256(panel.read_bytes()).hexdigest()
    reports = {}
    for s in SIZES:
        card = json.loads((folder/(s+'.json')).read_bytes())
        if card['size']!=s or card['panel']!=digest or card['paired_max']>1e-5:
            raise ValueError('invalid identity or outside disagreement')
        reports[s] = check(card)
    return dict(freeze='983373ab0a9351fc70d33f41c4e973d5110bbfdb',
                primary_size='0.1B',panel=digest,decision=reports['0.1B']['eligible_research_candidate'],
                deployed=False,replicates=reports)


if __name__=='__main__':
    print(json.dumps(measure(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
