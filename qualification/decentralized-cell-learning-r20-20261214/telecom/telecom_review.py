"""Small independent source/data-isolation audit; does not fit or run a policy."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def run(args):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.source))
    import world
    from repair import features
    s = world.Suite(args.tau)
    groups = s.groups
    allkeys = sum((list(v) for v in groups.values()), [])
    assert len(allkeys) == len(set(allkeys)) == len(s.tasks)
    actions = Counter()
    basis = Counter()
    signatures = {}
    initial_signatures = {}
    reference_covered = {}
    samples = {}
    for group, keys in groups.items():
        signatures[group] = set()
        initial_signatures[group] = set()
        reference_covered[group] = 0
        for key in keys:
            task = s.tasks[key]
            goal = s.goal(key)
            init = task['initial_state']['initialization_actions']
            assert not task['initial_state']['initialization_data'] and not task['initial_state']['message_history']
            sig = sha(encoded([goal, init]))
            signatures[group].add(sig)
            initial_signatures[group].add(sha(encoded(init)))
            basis[tuple(task['evaluation_criteria']['reward_basis'])] += 1
            reference = [world.project(a['name'], a['arguments']) for a in task['evaluation_criteria']['actions']]
            reference_covered[group] += int(None not in reference)
            for action in init:
                actions[(action['env_type'], action['func_name'])] += 1
            samples.setdefault((group, goal[0], goal[1]), key)
    observations = []
    for descriptor, key in sorted(samples.items()):
        w = s.reset(key)
        before = encoded([w.tools.db.model_dump(mode='json'), w.user_tools.db.model_dump(mode='json')])
        first = world.observe(w)
        middle = encoded([w.tools.db.model_dump(mode='json'), w.user_tools.db.model_dump(mode='json')])
        second = world.observe(w)
        after = encoded([w.tools.db.model_dump(mode='json'), w.user_tools.db.model_dump(mode='json')])
        z = features(s.goal(key), first)
        assert len(z) == 21 and all(type(v) is bool for v in z.values())
        observations.append(dict(group=list(descriptor), task_sha256=sha(key.encode()),
                                 observation_repeat_equal=first == second, state_repeat_equal=middle == after,
                                 first_observation_state_equal=before == middle, feature_order=list(z)))
    overlaps = {}
    for a,b in (('train','test'), ('train','extra'), ('test','extra')):
        overlaps[a+'-'+b] = dict(initialization_sequences=len(initial_signatures[a]&initial_signatures[b]),
                                 goal_and_initialization_sequences=len(signatures[a]&signatures[b]))
    return dict(schema='r20-telecom-independent-limited-review-v1', passed=True,
                sources={n:sha((args.source/n).read_bytes()) for n in ('world.py','learn.py','run.py','repair.py','lower.py')},
                manifest_sha256=sha((args.source/'manifest.json').read_bytes()),
                split_counts={k:len(v) for k,v in groups.items()}, unique_task_ids=len(set(allkeys)),
                initialization_signatures={k:len(v) for k,v in initial_signatures.items()},
                exact_initialization_overlap=overlaps, reference_projection_covered=reference_covered,
                reward_basis={','.join(k):v for k,v in basis.items()}, observed_state_samples=observations,
                sampled_observation_repetitions=2*len(observations), new_policy_evaluations=0,
                new_training_trials=0, native_recompilations=0, formal_data_isolation_proven=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=lambda x:Path(x).resolve(), required=True)
    p.add_argument('--tau', type=lambda x:Path(x).resolve(), required=True)
    p.add_argument('--output', type=lambda x:Path(x).resolve(), required=True)
    a = p.parse_args()
    result = run(a)
    with a.output.open('xb') as stream:
        stream.write(encoded(result)+b'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('observed_state_samples','sources')}))
