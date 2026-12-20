"""Exact history dependence over all subsets and local source orders."""
import json
import lzma
from math import factorial
from pathlib import Path
import sys
from observe_id_join import source, read, repair
from evaluate import digest
from slots import Circuit, visible, concepts


def main(path):
    q = Path(__file__).resolve().parent
    fit, test = source(path)
    previous = json.loads(read(q.parent / 'semantic_circuit' / 'RESULT.json',
                          '35a2826ffb17687bdbefb5521ce3afd3734bb08eccf2b6dfe043ff94fbdc293e'))
    gold = {z['observation']: z['offline_probes'] for z in previous['fit_records']}
    verified = json.loads(lzma.decompress(read(q / 'LAST_RESULT.json.xz',
                           '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))
    families = {}
    for i, (_, obs, *_) in enumerate(fit):
        family = concepts(obs['contract'])[0]
        families.setdefault(family, []).append(i)
    assert list(families.values()) == [[0, 1], [2, 3], [4, 5], [6, 7]]

    def roll(ids, fixed=None):
        model = Circuit('shared')
        history = {}
        for i in ids:
            _, obs, _, _, first = fit[i]
            contract, actions = visible(obs)
            public = gold[digest(obs)]
            if fixed is None:
                attempts = [first]
                if not all(public[first]):
                    second = repair(model, contract, actions, first)
                    attempts.append(second)
                    if not all(public[second]):
                        attempts.append(min((a for a in actions if a not in attempts),
                                            key=lambda a: digest([contract, actions[a]])))
            else:
                attempts = fixed[i]
            history[i] = attempts
            if all(public[attempts[-1]]):
                model.update(contract, actions[attempts[-1]])
        guesses = [model.choose(*visible(o)) for _, o, *_ in test]
        return history, model.active(), guesses

    base, trained, pred = roll(range(8))
    assert pred == verified['decisions']['positive']
    for i, t in enumerate(verified['extended']):
        assert base[i] == [x for x in t['steps'] if x in 'ABCD']
    subsets = []
    for mask in range(256):
        kept = [i for i in range(8) if not mask & (1 << i)]
        exp, old, before = roll(kept, fixed=base)
        actual, new, after = roll(kept)
        changed = [i for i in kept if exp[i] != actual[i]]
        subsets.append([mask, changed, old != new, before != after, before, after])
    # The only shared state a query or repair can read is its family. All
    # interleavings preserving its two-item order are interchangeable.
    order_records = []
    for mask in range(16):
        order = [i for j, ids in enumerate(families.values()) for i in (ids[::-1] if mask & 1 << j else ids)]
        history, weights, actions = roll(order)
        changed = [i for i in range(8) if base[i] != history[i]]
        order_records.append([order, changed, weights != trained, actions != pred, actions])
    def counts(xs):
        return {'changed_queries': sum(bool(x[1]) for x in xs),
                'changed_active_counts': sum(x[2] for x in xs),
                'changed_decisions': sum(x[3] for x in xs)}
    print(json.dumps({'schema': 'hepta.withdrawal-and-order.v1', 'retractions': counts(subsets),
                      'single_retractions': counts([s for s in subsets if s[0].bit_count() == 1]),
                      'orders': counts(order_records), 'per_order_class': factorial(8) // 16,
                      'subset_records': subsets, 'local_order_records': order_records,
                      'new_grades': 0, 'new_agent_calls': 0, 'new_user_tasks': 0}, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
