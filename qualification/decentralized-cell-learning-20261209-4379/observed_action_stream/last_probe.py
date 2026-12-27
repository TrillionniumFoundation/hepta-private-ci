"""Spend the last 2 tool actions for learning only; evaluate the uniqueness premise."""
from pathlib import Path
import sys
import json
import lzma
from itertools import combinations

from observe_id_join import read, source
from evaluate import digest, run_public
from slots import Circuit, visible, concepts, patch_semantics


def extend(fit, old):
    result = []
    for (rid, obs, claim, output, first), past in zip(fit, old, strict=True):
        assert rid == past['task'] and digest(obs) == past['state']
        assert first == past['teacher_proposal'] and claim == past['decision'] and output == past['child_output']
        steps, probes = past['shadow_steps'].copy(), past['probes'].copy()
        positive = past['admitted']
        inferred = None
        if positive is None:
            assert len(steps) == 4 and steps[1::2] == ['E', 'E'] and not any(map(all, probes))
            contract, actions = visible(obs)
            remaining = [a for a in actions if a not in steps]
            assert len(remaining) == 2
            trial, last = sorted(remaining, key=lambda a: digest([contract, actions[a]]))
            steps.extend([trial, 'E'])
            probes.append(run_public(obs, trial))
            if all(probes[-1]):
                positive = trial
            else:
                inferred = last
        assert len(steps) <= 6
        result.append({'task': rid, 'steps': steps, 'probes': probes, 'observed_positive': positive,
                       'implied_only_under_existence': inferred,
                       'submit_available_and_chosen': steps[-1] == 'F'})
    return result


def boolean_constraints(fit, log, test, bijective):
    # Latent table bit order: preserve, strip, case-sensitive, casefold.
    from itertools import product
    worlds = [w for w in product([False, True], repeat=4)
              if not bijective or (w[0] != w[1] and w[2] != w[3])]

    def project(w, symbols):
        return w[int(symbols[0] == 'strip surrounding whitespace')], w[2 + int(symbols[1] == 'use casefold()')]

    for (_, obs, *_), trace in zip(fit, log, strict=True):
        contract, actions = visible(obs)
        family, symbols = concepts(contract)
        if family == 'unique':
            for token, grades in zip((x for x in trace['steps'] if x in 'ABCD'),
                                     trace['probes'], strict=True):
                y = patch_semantics(family, actions[token])
                worlds = [w for w in worlds if (project(w, symbols) == y) == all(grades)]
    choices = {}
    for rid, obs, *_ in test:
        contract, actions = visible(obs)
        family, symbols = concepts(contract)
        if family == 'unique':
            feasible = {project(w, symbols) for w in worlds}
            acceptable = [a for a in actions if patch_semantics(family, actions[a]) in feasible]
            choices[rid] = acceptable[0] if len(acceptable) == 1 else None
    return {'possible_tables': worlds, 'choices': choices}


def worlds_check():
    checks = []
    # Exchangeable unknown passing subsets, fixed trial order. If there is a
    # passing action it is unique only for size 1; after three failures mere
    # existence is sufficient. Size 0 violates existence, not at-most-one.
    for size in range(5):
        count = submit = third_pass = inferred = error = 0
        for allowed in combinations(range(4), size):
            count += 1
            if 0 in allowed or 1 in allowed:
                submit += 1
            elif 2 in allowed:
                third_pass += 1
            else:
                inferred += 1
                error += 3 not in allowed
        checks.append([size, count, submit, third_pass, inferred, error])
    return checks

def main(path):
    fit, test = source(path)
    old = json.loads(lzma.decompress(read(Path(__file__).with_name('ID_JOIN_RESULT.json.xz'),
                       'd700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')))
    repair = old['arms']['repair']
    baseline = [r['choice'] for r in repair['select']]
    before = [dict(row, steps=row['shadow_steps']) for row in repair['training_rows']]
    log = extend(fit, repair['training_rows'])
    decisions = {}
    prior = {}
    for key, rows in [('at_two', before), ('at_three', log)]:
        for flag in [False, True]:
            tag = key + ('_bijection' if flag else '_unrestricted')
            prior[tag] = boolean_constraints(fit, rows, test, flag)
            decisions[tag] = [prior[tag]['choices'].get(t[0], b) for t, b in zip(test, baseline, strict=True)]
    for mode in ['positive', 'existence']:
        student = Circuit('shared')
        for (_, obs, *_), t in zip(fit, log, strict=True):
            label = t['observed_positive']
            if mode == 'existence' and label is None:
                label = t['implied_only_under_existence']
            if label is not None:
                contract, actions = visible(obs)
                student.update(contract, actions[label])
        decisions[mode] = [student.choose(*visible(obs)) for _, obs, *_ in test]
    seal = digest(decisions)
    # Cache measured old scores where already available, grade a new choice
    # only once per observation. This does not reduce the per-arm action bill.
    cache = {}
    for arm in old['arms'].values():
        for item in arm['select']:
            if item['choice'] is not None:
                cache[(item['task'], item['choice'])] = item['public']
    new = []
    scores = {}
    for tag, chosen in decisions.items():
        passed = attempts = 0
        for (rid, obs, *_), a in zip(test, chosen, strict=True):
            if a is None:
                continue
            attempts += 1
            if (rid, a) not in cache:
                cache[(rid, a)] = run_public(obs, a)
                new.append([rid, a, cache[(rid, a)]])
            passed += all(cache[(rid, a)])
        scores[tag] = [attempts, passed, attempts * 2 + passed]
    assert seal == digest(decisions)
    print(json.dumps({'schema': 'hepta.last-probe.v1', 'extended': log, 'tables': prior,
                      'prior_fit_steps': repair['fit_steps'], 'extended_fit_steps': sum(len(t['steps']) for t in log),
                      'extra_fit_probes': sum(len(t['probes']) for t in log) - repair['fit_probes'],
                      'decisions': decisions, 'decision_sha256': seal, 'additional_select_probes': new,
                      'attempts_passed_steps': scores, 'all_passing_subsets': worlds_check(),
                      'new_native_calls': 0, 'new_teacher_calls': 0, 'real_submissions': 0}, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
