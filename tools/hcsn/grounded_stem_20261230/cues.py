"""Validate every action of both held-out portal traces. No feedback into policy."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from effector import render, events, verify

ROOT=Path(__file__).resolve().parent


def check(event):
    cue=render(event)
    if verify(cue)!=event:
        raise ValueError(event)
    return [sha256(s).hexdigest() for s in (cue.text.encode(),cue.png,cue.wav,cue.gif)]


def audit():
    result={}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for name in ('mouse','touch'):
            rows=[json.loads(line) for line in (ROOT/(name+'.jsonl')).read_text().splitlines()]
            acts=[e for r in rows for e in events(r)]
            identities=list(pool.map(check,acts,chunksize=16))
            result[name]=dict(episodes=len(rows),verified=len(identities),unique=len(set(acts)),
                              counts=Counter(e.role for e in acts),
                              ordered=sha256(json.dumps(identities,separators=(',',':')).encode()).hexdigest())
    return result


if __name__=='__main__':
    print(json.dumps(audit(),indent=2))
