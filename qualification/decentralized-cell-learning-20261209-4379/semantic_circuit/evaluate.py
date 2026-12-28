"""Visible-test diagnostic on immutable historical tasks; no private grader."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from slots import Circuit, check_relabeling, concepts, patch_semantics, visible


def digest(x):
    b = json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    return sha256(b).hexdigest()


def run_public(obs, action):
    # No execution of supplied Python. The two exact recognized templates are
    # interpreted directly. SQL is the pinned SELECT over a fresh memory database.
    _, candidates = visible(obs)
    kind, _ = concepts(obs['contract'])
    patch = candidates[action]
    fields = patch_semantics(kind, patch)
    checks = []
    for case in obs['public_tests']:
        raw = case['input']
        if kind == 'interval':
            lo, hi = raw['low'], raw['high']
            actual = [v for v in raw['items'] if
                      (lo <= v if fields[0] == '<=' else lo < v) and
                      (v <= hi if fields[1] == '<=' else v < hi)]
        elif kind == 'unique':
            seen, actual = set(), []
            for v in raw['items']:
                key = v.strip() if fields[0] else v
                if fields[1]:
                    key = key.casefold()
                if key not in seen:
                    actual.append(v)
                    seen.add(key)
        else:
            schema = obs['schema_sql']
            m = re.fullmatch(r'CREATE TABLE people_(\d+) \(id INTEGER PRIMARY KEY\);\n'
                             r'CREATE TABLE visits_\1 \(event_id INTEGER PRIMARY KEY, '
                             r'owner_id INTEGER, kind TEXT\);', schema)
            assert m is not None
            table = m.group(1)
            db = sqlite3.connect(':memory:')
            try:
                db.executescript(schema)
                db.executemany('INSERT INTO people_' + table + ' VALUES (?)',
                               [(a,) for a in raw['people']])
                db.executemany('INSERT INTO visits_' + table + ' VALUES (?,?,?)', raw['visits'])
                rows = db.execute(patch, (raw['wanted'],) if '?' in patch else ()).fetchall()
                actual = [list(r) for r in rows] if kind == 'counts' else [r[0] for r in rows]
            finally:
                db.close()
        checks.append(actual == case['expected'])
    assert len(checks) > 0
    return checks


def main(path):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == 'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'
    data = json.loads(raw)
    parts = {}
    for key in ['router_fit', 'router_select']:
        parts[key] = []
        for row in data['splits'][key]:
            obs = row['original_encoding_cost']['observation']
            assert digest(obs) == row['observation_digest']
            assert obs['actions_used'] == 0 and obs['actions_remaining'] == 6
            parts[key].append((row['observation_digest'], obs))
        assert len(parts[key]) == 8
    fit, exposed = parts['router_fit'], parts['router_select']
    assert len({d for d, _ in fit + exposed}) == 16
    modes = ['whole', 'factorized', 'shared']
    circuits = {mode: Circuit(mode) for mode in modes}
    fit_records, admitted = [], []
    for d, obs in fit:
        probes = {a: run_public(obs, a) for a in 'ABCD'}
        passing = [a for a, outcomes in probes.items() if all(outcomes)]
        entry = {'observation': d, 'offline_probes': probes, 'passing': passing}
        fit_records.append(entry)
        if len(passing) != 1:
            continue
        contract, patches = visible(obs)
        source = patches[passing[0]]
        admitted.append((d, contract, source))
        for circuit in circuits.values():
            circuit.update(contract, source)
    # Freeze all three arms and all inputs chosen from the eight fit cases only.
    frozen = {name: model.active() for name, model in circuits.items()}
    frozen_digest = digest(frozen)
    selections = {name: [] for name in modes}
    started = time.perf_counter_ns()
    for name, model in circuits.items():
        for d, obs in exposed:
            selection = model.choose(*visible(obs))
            selections[name].append({'observation': d, 'choice': selection})
    selection_ns = time.perf_counter_ns() - started
    pregrade_digest = digest(selections)
    results = {}
    for name, model in circuits.items():
        n_relabels, cases, passed, attempted, details = 0, 0, 0, 0, []
        for (d, obs), selection in zip(exposed, selections[name]):
            assert selection['observation'] == d
            action = selection['choice']
            details.append(dict(selection))
            n_relabels += check_relabeling(model, *visible(obs), action)
            if action is not None:
                attempted += 1
                outcomes = run_public(obs, action)
                cases += len(outcomes)
                passed += int(all(outcomes))
                details[-1]['offline_public_cases'] = outcomes
        results[name] = {'attempted': attempted, 'public_pass': passed,
                         'abstained': len(exposed) - attempted, 'public_cases': cases,
                         'relabeling_checks': n_relabels, 'rows': details}
    assert digest(selections) == pregrade_digest and digest(frozen) == frozen_digest
    # The same public action can be inferred through a different routing role.
    # Leave-one-source-out is a source-dependence control, not a new test split.
    retractions = []
    for removed, contract, source in admitted:
        model = circuits['shared']
        model.update(contract, source, sign=-1)
        fresh = Circuit('shared')
        for d, other, code in admitted:
            if d != removed:
                fresh.update(other, code)
        assert fresh.active() == model.active()
        changed = sum(model.choose(*visible(obs)) != before['choice']
                      for (_, obs), before in zip(exposed, selections['shared']))
        retractions.append({'removed': removed, 'matches_fresh': True, 'changed_choices': changed})
        model.update(contract, source)
        assert model.active() == frozen['shared']
    result = {
        'schema': 'hepta.visible-semantic-role-sharing.v1', 'input_sha256': sha256(raw).hexdigest(),
        'new_user_tasks': 0, 'new_teacher_calls': 0, 'new_hidden_grade_calls': 0,
        'new_native_circuit_calls': 0, 'original_tool_submissions': 0,
        'fit_sources': len(fit), 'exposed_select_sources': len(exposed),
        'fit_offline_candidate_probes': len(fit) * 4,
        'fit_public_cases': sum(len(xs) for r in fit_records for xs in r['offline_probes'].values()),
        'fit_unique_pass_admitted': len(admitted), 'fit_records': fit_records,
        'frozen_integer_weights': frozen, 'frozen_weight_digest': frozen_digest,
        'sealed_choices_pregrade_digest': pregrade_digest, 'selection_ns_24_choices': selection_ns,
        'results': results, 'retraction_checks': retractions,
        'nonproduction_scope': 'Handwritten grammar and topology, integer edits learned on fit public tests. Historical exposed tasks only. No original hidden grader, real submissions, or learned parser.',
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
