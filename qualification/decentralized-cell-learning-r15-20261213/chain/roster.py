"""Freeze and check the four-domain panel independently of the student run."""
from collections import Counter
from pathlib import Path
import re
import sys

from protocol import digest, key, plan, encode, require, QUAL

PIN = '4bd0b42d89ea02bd38af6f93cf20a0ab0cbda9d9'
DESIGN = '58e0b5003573a9aac09fcb585b8f2717f4f2207dd08f33cd44323a4a687e566f'
STUDENT = QUAL / 'decentralized-cell-learning-r15-20261213/student'
COUNTS = 'd9a335b36cb827d58fbdc1f654e367d335d8bbf94d7248bf7768eeaf8f4f8d9c'
IDS = [f'{d}-{n}' for d, ns in [
    ('blocks', [*range(6,21),23,24,25,26,28,29,30,31]),
    ('ferry', range(18,25)), ('gripper', range(24,33,2)), ('miconic',range(6,31,3))
] for n in ns]
FAMILY = key('simulation-family', PIN)
SOURCE = key('four-domain-run', DESIGN)
USE = key('same-training-budget', PIN)
MEMBERS = [key('group', PIN, x) for x in IDS]
SPEC = plan(SOURCE, USE, key('selected-single-64', DESIGN), key('four-times-16', DESIGN),
            key('frozen-evaluation', DESIGN, COUNTS), MEMBERS)


def selected(root):
    groups = {}
    for domain in ('blocks','ferry','gripper','miconic'):
        rows = []
        for file in (Path(root)/'classical'/domain).glob('*.pddl'):
            if file.name == 'domain.pddl':
                continue
            text = re.sub(r';[^\n]*', '', file.read_text().lower())
            n = len(text.split('(:objects',1)[1].split(')',1)[0].split())
            rows.append((n,file.name,digest(file.read_bytes())))
        for n, name, sha in sorted(rows)[8:]:
            if n <= 32:
                groups.setdefault(f'{domain}-{n}',[]).append([name,sha])
    import json
    require(list(groups) == IDS and digest(json.dumps(groups,separators=(',',':')).encode()) == COUNTS,
            'unmatched problems')
    return groups


def verify_panel(root):
    groups = selected(root)
    return dict(groups=len(groups), tasks=sum(map(len,groups.values())),
                per_domain=dict(Counter(k.split('-')[0] for k in groups)))


if __name__ == '__main__':
    require(digest((STUDENT/'design.md').read_bytes()) == DESIGN, 'changed study design')
    print(encode(dict(study=key('reserved',SPEC),design_sha256=DESIGN,
                      panel_sha256=COUNTS, **verify_panel(sys.argv[1]))))
