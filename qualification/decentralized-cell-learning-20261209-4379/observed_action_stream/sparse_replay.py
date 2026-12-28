"""Record read keys, invalidate downstream rows, and rebuild only affected queries."""
from pathlib import Path
import lzma,json,sys
from observe_id_join import read, source, repair
from evaluate import digest
from slots import visible, Circuit


def solve():
    q = Path(__file__).resolve().parent
    fit, test = source(Path(sys.argv[1]))
    def old(name, expected):
        return json.loads(lzma.decompress(read(q / name, expected)))
    full = old('CAUSAL_RESULT.json.xz', '187a5e75d74b634010ef98cbd334d2c7a1e31b083d3b9cb8175cd879bb214c64')
    frozen = old('LAST_RESULT.json.xz', '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')
    table = json.loads(read(q.parent / 'semantic_circuit' / 'RESULT.json',
                           '35a2826ffb17687bdbefb5521ce3afd3734bb08eccf2b6dfe043ff94fbdc293e'))
    grades = {r['observation']: r['offline_probes'] for r in table['fit_records']}
    old_steps = [[a for a in t['steps'] if a in 'ABCD'] for t in frozen['extended']]
    views = [visible(o) for _, o, *_ in fit]
    grade = [grades[digest(o)] for _, o, *_ in fit]
    model = Circuit('shared')
    def writing(i, history):
        c, actions = views[i]
        a = history[-1]
        return model.entries(c, actions[a]) if all(grade[i][a]) else []
    def needs(i):
        c, actions = views[i]
        first = fit[i][-1]
        if all(grade[i][first]):
            return set()
        return {k for a in actions if a != first for k, _ in model.entries(c, actions[a])}
    original = [writing(i, history) for i, history in enumerate(old_steps)]
    dependencies = [[j for j in range(i) if any(k in needs(i) for k, _ in original[j])]
                    for i in range(len(fit))]
    def ask(i, before, cache_only):
        first = fit[i][-1]
        c, actions = views[i]
        attempts = [first]
        if not all(grade[i][first]):
            alt = repair(before, c, actions, first)
            attempts.append(alt)
            if cache_only and alt not in old_steps[i]:
                return None
            if not all(grade[i][alt]):
                last = min((a for a in actions if a not in attempts), key=lambda a: digest([c, actions[a]]))
                if cache_only and last not in old_steps[i]:
                    return None
                attempts.append(last)
        return attempts
    def incremental(erase, cache_only):
        before = Circuit('shared')
        dirty = set()
        repaired, blocked, changed, missing = [], [], [], []
        for i in range(8):
            if erase & (1 << i):
                dirty.update(k for k, _ in original[i])
                continue
            if needs(i) & dirty:
                repaired.append(i)
                attempts = ask(i, before, cache_only)
                if attempts is None:
                    blocked.append(i)
                    # Fail closed for the whole answer. We do not issue an
                    # allegedly exact counterfactual when a probe is missing.
                    return None, repaired, blocked, changed, missing
                if attempts != old_steps[i]:
                    changed.append(i)
                    missing.extend([i, a] for a in attempts if a not in old_steps[i])
                active = writing(i, attempts)
                if active != original[i]:
                    dirty.update(k for k, _ in original[i] + active)
            else:
                active = original[i]
            before.weights.update(active)
        return [before.choose(*visible(o)) for _, o, *_ in test], repaired, blocked, changed, missing
    runs = []
    for mask, expected_changed, _, _, _, truth in full['subset_records']:
        got, touched, blocked, changed, missing = incremental(mask, False)
        assert got == truth and not blocked and expected_changed == changed
        restricted, _, pending, _, _ = incremental(mask, True)
        assert (restricted == truth and not pending) or (restricted is None and pending and missing)
        runs.append([mask, touched, changed, missing, pending])
    print(json.dumps({'schema': 'hepta.sparse-counterfactual-invalidation.v1',
        'source_dependencies': dependencies, 'masks':len(runs),
        'total_retained_rows': sum(8-x[0].bit_count() for x in runs),
        'replanned_rows': sum(len(x[1]) for x in runs), 'changed_queries': sum(len(x[2]) for x in runs),
        'num_board_missing': sum(bool(x[4]) for x in runs),
        'new_probe_keys_outside_original_transcript': sorted(set(tuple(y) for x in runs for y in x[3])),
        'offline_reference_match': len(runs), 'rows':runs,
        'additional_public_calls': 0, 'new_tasks':0},indent=2))


if __name__ == '__main__':
    solve()
