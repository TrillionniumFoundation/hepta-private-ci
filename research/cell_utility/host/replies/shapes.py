"""Upper bound from archived roles only. A syntactic match supplies no SDK object or permission."""
from collections import Counter
from pathlib import Path
import json
import sys

from prefix import ACTIONS,DOMAINS,read
from .memory import LIMIT


def split_runs(events):
    groups = []
    for row in events:
        if row['role']=='user':
            groups.append([])
        elif groups:
            groups[-1].append(row)
    return groups


def classify(rows,domain):
    pending,seen = set(),set()
    turns = items = 0
    for j,m in enumerate(rows):
        if m['role']=='tool':
            if m.get('requestor')!='assistant' or m.get('id') not in pending or m.get('error'):
                return 'unsupported_result'
            pending.remove(m['id'])
            items += 1
            continue
        if m['role']!='assistant' or pending:
            return 'ordering'
        calls = m.get('tool_calls') or []
        if calls:
            if m.get('content') or len(calls)>16:
                return 'mixed_or_wide'
            for c in calls:
                key = c.get('id')
                if (type(key) is not str or not key or key in seen or c.get("requestor")!="assistant"
                    or c.get('name') not in ACTIONS[domain][1:]):
                    return 'unsupported_call'
                pending.add(key)
                seen.add(key)
                items += 1
            turns += 1
        else:
            if j!=len(rows)-1 or items+1>510:
                return 'intermediate_or_long'
            s = m.get('content')
            if type(s) is not str or not 0<len(s.encode())<=LIMIT:
                return 'unsupported_answer'
            return 'tools' if turns else 'plain'
    return 'no_terminal'


def run(repo):
    out = {}
    for domain in DOMAINS:
        for teacher in ('gpt','claude','o4'):
            _,eps = read(repo,domain,teacher)
            counts = {}
            for ok in [False,True]:
                trial,segment = Counter(),Counter()
                for e in eps:
                    if (e['reward_info']['reward']==1)!=ok:
                        continue
                    groups = split_runs(e['messages'])
                    states = [classify(g,domain) for g in groups]
                    segment.update(states)
                    trial['total'] += 1
                    trial['any_tools'] += 'tools' in states
                    trial['any_plain'] += 'plain' in states
                    trial['whole_run'] += (e['messages'][0]['role']=='user' and len(states)==1 and
                                          states[0] in ('tools','plain'))
                counts["passed" if ok else "other"] = dict(episodes=dict(trial),segments=dict(segment))
            out[domain+'_'+teacher] = counts
    return out


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
