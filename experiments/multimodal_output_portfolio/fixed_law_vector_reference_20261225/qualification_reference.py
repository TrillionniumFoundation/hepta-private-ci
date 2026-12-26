"""Retain every complete witness and independently compare all full-atom outcomes."""
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path
from vector_admission import model_payload
from vector_atoms import atom_moments, atom_payload
from vector_oracle import all_public_plans, nominal_utility
from vector_promises import selection_payload
from vector_recording import Trace, write
from vector_solver import compile_model, record_payload

TOLERANCE = 2e-13


def run_case(root, case):
    directory = Path(root)/case['name']
    directory.mkdir()
    model, laws = case['model'], case['laws']
    write(directory/'MODEL.json', model_payload(model))
    write(directory/'COMPLETE_ATOMS.json', atom_payload(laws))
    trace = Trace(directory/'journal.jsonl')
    compiled = compile_model(model, case['cap'], trace=trace)
    complete = sorted((r for rows in compiled.frontiers.values() for r in rows), key=lambda r: r.ordinal)
    write(directory/'FRONTIER.json', {'model_id': compiled.admitted.model_id,
        'root_cap': compiled.root_cap, 'ledger': dict(compiled.ledger),
        'records': [record_payload(r) for r in complete],
        'histories': [asdict(h) for h in compiled.admitted.histories.values()]})
    expected = all_public_plans(model, case['cap'])
    plans = tuple(r.plan for r in compiled.records)
    write(directory/'PUBLIC_POLICY_SETS.json', {'oracle': expected, 'solver': plans})
    if len(set(plans)) != len(plans) or set(plans) != set(expected):
        raise AssertionError('The complete deterministic public-policy sets differ')
    rows = []
    for index, record in enumerate(compiled.records):
        trace.emit('before_full_atom_oracle', ordinal=record.ordinal, plan=record.plan)
        moments, units = atom_moments(model, record.plan, laws)
        decimal_value = nominal_utility(model, record.plan, laws)
        reference = float(decimal_value)
        error = abs(record.utility-reference)/max(1., abs(record.utility), abs(reference))
        nominal_moment = sum((weight*value for (_, weight), value in
                             zip(model.family.initial_weights, record.moments)), Fraction(0))
        oracle_mixture = sum((weight*value for (_, weight), value in
                             zip(model.family.initial_weights, moments)), Fraction(0))
        selected = compiled.against_baseline(record)
        row = {'ordinal': record.ordinal, 'plan': record.plan, 'solver_moments': record.moments,
            'full_atom_moments': moments, 'solver_max_work': record.max_work,
            'full_atom_max_work': units, 'solver_ndu': record.utility,
            'decimal100_ndu': str(decimal_value), 'scaled_error': error,
            'fixed_initial_mixture_moment': nominal_moment, 'oracle_mixture': oracle_mixture,
            'baseline_selection': selection_payload(selected)}
        write(directory/f'ORACLE_{index:04d}.json', row)
        if (record.moments != moments or record.max_work != units or nominal_moment != oracle_mixture
                or error > TOLERANCE or selected.record.utility < record.utility
                or any(a > b for a, b in zip(selected.record.moments, record.moments))):
            raise AssertionError('Full-atom risk/work, conditional nominal NDU or per-law baseline selection differs')
        rows.append(row)
    result = {'name': case['name'], 'root_policies': len(rows), 'all_records': len(complete),
              'maximum_scaled_ndu_error': max(row['scaled_error'] for row in rows),
              'exact_risk_and_work': True, 'ledger': dict(compiled.ledger),
              'null_history_count': sum(h.zero_nominal_extension for h in compiled.admitted.histories.values())}
    write(directory/'RESULT.json', result)
    return compiled, result


def run_all(root, cases):
    owners, results = {}, []
    for case in cases:
        compiled, result = run_case(root, case)
        owners[case['name']] = compiled
        results.append(result)
    return owners, results
