"""Read graph indices only; no probabilities, values, policies or model calls."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent/'joint_law_history_v2/inputs/CLOSURE_LAYOUT.private.json'
EXPECTED = 'cd59fd3e'


def main():
    start = time.process_time()
    raw = SOURCE.read_bytes()
    pins = json.loads((ROOT.parent/'joint_law_history_v2/INPUT_PINS.json').read_bytes())['files']
    assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} == pins[SOURCE.name]
    rows = json.loads(raw)['nodes']
    assert len(rows) == 396
    ticks, legal, fan, actions = Counter(), Counter(), Counter(), Counter()
    edges = 0
    for index, row in enumerate(rows):
        ticks[row['tick']] += 1
        legal[len(row['legal'])] += 1
        assert row['reachable'] is True
        if row['tick'] == 6:
            assert not row['edges']
        for action, branches in row['edges'].items():
            fan[len(branches)] += 1
            actions[action] += 1
            edges += len(branches)
            for branch in branches:
                child = branch['child']
                assert index < child < len(rows)
                assert rows[child]['tick'] == row['tick']+1
    # Enumerate structural history visits only; never evaluate a policy/value.
    stack = [0]
    reached = set()
    visits = Counter()
    while stack:
        index = stack.pop()
        reached.add(index)
        row = rows[index]
        visits[row['tick']] += 1
        assert sum(visits.values()) <= 1000000
        stack.extend(branch['child'] for branches in row['edges'].values() for branch in branches)
    result = dict(schema='joint-law-full-horizon-structure-only-v1', input_pin=pins[SOURCE.name],
        graph_nodes=len(rows),graph_edges=edges,nodes_by_tick=dict(ticks),
        legal_action_count_histogram=dict(legal),branch_count_histogram=dict(fan),
        continuation_action_nodes=dict(actions),structurally_reached_nodes=len(reached),
        unfolded_history_visits_by_tick=dict(visits),total_unfolded_history_visits=sum(visits.values()),
        value_DP_calls=0,Actor_calls=0,PMF_replays=0,new_worlds=0,probability_arithmetic=0,
        CPU_seconds=time.process_time()-start,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with (ROOT/'STRUCTURE_RESULT.json').open('x') as out:
        json.dump(result,out,indent=2,sort_keys=True);out.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
