"""Read retained first-run bytes only; never imports solver or runs a model."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import zipfile

BASE = Path('/tmp/hepta_bounded_tree400_29c21622cfa1')
SCIENCE = BASE / 'fixed_law_vector_first_execution_v1/science'
ARCHIVE = BASE / 'fixed_law_vector_first_execution_v1.transport.zip'
EXPECTED = '2ccf5e0eb1cffe36fb482fbcd2ba682433c8cf3d90101c4b55be5367a396148d'


def read(path):
    return json.loads(path.read_text())


def atom_value(plan, atom, nodes, node):
    work, factor, depth = 0, F(1), 0
    while True:
        assert plan is not None
        action_name, children = plan
        action = next(a for a in nodes[node]['actions'] if a['id'] == action_name)
        work += action['work']
        if action['kind'] == 'stop':
            assert action_name in ('stop0', 'stop1') and children == []
            return factor * F(atom['complete_stop_net_factors'][int(action_name[-1])]), work
        branch = atom['potential_observations'][depth]
        factor *= F(action['cost_factors'][branch])
        node, plan = action['children'][branch], children[branch]
        depth += 1


def main():
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == EXPECTED
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('control/TRANSPORT_MANIFEST.json'))
        assert set(archive.namelist()) == set(manifest['files']) | {'control/TRANSPORT_MANIFEST.json'}
        for name, entry in manifest['files'].items():
            raw = archive.read(name)
            assert len(raw) == entry['bytes']
            assert hashlib.sha256(raw).hexdigest() == entry['sha256']
    result = read(SCIENCE / 'RESULT.json')
    rows, records, evaluations, maximum = 0, 0, 0, 0.0
    cases = []
    for case in result['cases']:
        directory = SCIENCE / case['name']
        model = read(directory / 'MODEL.json')
        nodes = {node['id']: node for node in model['nodes']}
        atoms = {law['law_id']: law['atoms'] for law in read(directory / 'COMPLETE_ATOMS.json')}
        weights = {law: F(weight) for law, weight in model['initial_weights']}
        frontier = read(directory / 'FRONTIER.json')
        assert len(frontier['records']) == case['all_records']
        records += len(frontier['records'])
        oracles = sorted(directory.glob('ORACLE_*.json'))
        assert len(oracles) == case['root_policies']
        for path in oracles:
            oracle = read(path)
            computed, work = [], 0
            for law in model['law_ids']:
                moment = F(0)
                assert sum(F(a['mass']) for a in atoms[law]) == 1
                for atom in atoms[law]:
                    mass = F(atom['mass'])
                    assert mass > 0
                    value, count = atom_value(oracle['plan'], atom, nodes, model['root'])
                    moment += mass * value
                    work = max(work, count)
                    evaluations += 1
                computed.append(moment)
            assert computed == list(map(F, oracle['solver_moments']))
            assert computed == list(map(F, oracle['full_atom_moments']))
            mixture = sum(weights[law] * moment for law, moment in zip(model['law_ids'], computed))
            assert mixture == F(oracle['fixed_initial_mixture_moment']) == F(oracle['oracle_mixture'])
            assert work == oracle['solver_max_work'] == oracle['full_atom_max_work']
            witness = frontier['records'][oracle['ordinal']]
            assert witness['ordinal'] == oracle['ordinal'] and witness['node'] == model['root']
            assert witness['moments'] == oracle['solver_moments']
            assert witness['utility'] == oracle['solver_ndu']
            comparison = float(oracle['decimal100_ndu'])
            error = abs(oracle['solver_ndu'] - comparison) / max(1, abs(comparison), abs(oracle['solver_ndu']))
            assert error == oracle['scaled_error']
            maximum = max(maximum, error)
            rows += 1
        cases.append({'name': case['name'], 'root_policies_read': len(oracles), 'exact_atom_risk_work': True})
    assert rows == result['root_witnesses'] == 148
    assert records == result['total_frontier_records'] == 248
    assert len(cases) == result['complete_fixture_models'] == 14
    assert maximum == result['max_scaled_ndu_error'] <= 2e-13
    output = {
        'schema': 'hepta.fixed-law-vector.root-retained-readback.v1',
        'status': 'passed', 'archive_sha256': EXPECTED,
        'archive_payloads_verified': len(manifest['files']),
        'root_policies': rows, 'frontier_records': records,
        'complete_atom_policy_evaluations_from_retained_json': evaluations,
        'max_scaled_ndu_error_recomputed_from_retained_values': maximum,
        'independent_fraction_atom_risk_work_and_initial_mixture': True,
        'ndu_solver_reexecutions': 0, 'new_data_or_model_runs': 0,
        'decimal_values_recomputed': False,
        'scope': 'All root risks, possible-path work and mixtures independently recomputed from retained full atoms and serialized public policies. Decimal100 values are retained oracle outputs; only their reported F64 errors were recomputed.',
        'cases': cases,
    }
    destination = Path(__file__).with_name('ROOT_RESULT_READBACK.json')
    destination.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps({key: value for key, value in output.items() if key != 'cases'}))


if __name__ == '__main__':
    main()
