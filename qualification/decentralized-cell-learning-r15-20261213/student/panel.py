"""Freeze dataset membership independently of learner and reward code."""
from pathlib import Path
import re

DOMAINS = ('blocks', 'ferry', 'gripper', 'miconic')
PIN = '4bd0b42d89ea02bd38af6f93cf20a0ab0cbda9d9'

def clean(path):
    return re.sub(r';[^\n]*', '', path.read_text().lower())

def cases(root, domain):
    base = Path(root) / 'classical' / domain
    rows = []
    for p in base.glob('*.pddl'):
        if p.name != 'domain.pddl':
            n = len(re.search(r'\(:objects\s+(.*?)\)', clean(p), re.S).group(1).split())
            rows.append((n,p))
    assert len(rows) > 8
    return sorted(rows)

if __name__ == '__main__':
    import sys
    for d in DOMAINS:
        rows=cases(sys.argv[1],d)
        test=[n for n,p in rows[8:] if n <= 32]
        print(d,len(rows),len(test),len(set(test)),[n for n,p in rows[:8]])
