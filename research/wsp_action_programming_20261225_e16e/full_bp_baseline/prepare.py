from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import time

import numpy as np


def pin(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def read_input(manifest, name):
    entry = manifest['files'][name]
    payload = Path(entry['path']).read_bytes()
    assert pin(payload) == entry['pin'], name
    return payload


def import_source(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def prepare(manifest, output):
    started = time.process_time()
    for name in manifest['files']:
        read_input(manifest, name)
    reference = Path(manifest['roots']['reference'])
    sys.path[:0] = [str(reference), str(reference.parent)]
    scientific = json.loads(read_input(manifest, 'scientific_protocol'))
    storage = import_source(reference.parent / 'io_tools.py', 'full_bp_storage')
    for name, expected in scientific['source_files'].items():
        storage.read(reference / name, expected)
    for name, expected in scientific['shared_files'].items():
        storage.read(reference.parent / name, expected)
    action_source = import_source(Path(manifest['files']['build_constraints']['path']), 'full_bp_action_constraints')
    teacher = import_source(reference / 'prepare_teacher.py', 'full_bp_teacher')
    risk = import_source(reference / 'risk_graph.py', 'full_bp_risk')
    original = import_source(Path(manifest['files']['value_core']['path']), 'full_bp_original_value')
    interface = import_source(Path(manifest['files']['interface']['path']), 'full_bp_original_interface')
    closure = Path(manifest['files']['source_identity']['path']).parent
    interfaces = interface.load_interfaces(np, closure)
    model = json.loads(gzip.decompress(read_input(manifest, 'e6')))
    assert model['family'] == 'renewal' and model['head_dimensions'] == [85, 48, 4]
    actor = interfaces.Actor(model)
    dataset_root = Path(scientific['dataset_root'])
    dataset = json.loads(read_input(manifest, 'dataset'))
    preparation = json.loads(read_input(manifest, 'teacher_preparation'))
    assert len(dataset['cases']) == len(preparation['cases']) == 177
    output_entry = dataset['global_arrays']['out']
    parent_output = np.frombuffer(storage.read(dataset_root / output_entry['file'], output_entry), dtype='<f8').reshape(-1, 4)
    eta = Fraction(scientific['risk']['eta'])
    inputs, extras, parents, cached_features, mappings = [], [], [], [], []
    matrix, rhs, world_labels, pair_rows, coefficients = [], [], [], [], []
    counts, input_pins = Counter(), []
    for world_number, (case, prepared) in enumerate(zip(dataset['cases'], preparation['cases'], strict=True)):
        world = storage.load(dataset_root / case['world']['file'], case['world'])
        saved = storage.load(Path(scientific['preparation_output']) / prepared['case']['file'], prepared['case'])
        assert case['name'] == prepared['name'] == saved['name']
        assert case['world'] == saved['world'] and case['features'] == saved['features']
        hidden = np.load(io.BytesIO(storage.read(dataset_root / case['features']['file'], case['features'])), allow_pickle=False)
        keys = [(position, Fraction(fee)) for position, fee in saved['keys']]
        law = original.parse_law(world['raw_laws']['learned'], world['states'], world['masks'])
        edges = risk.rebind(law, keys, {key: number for number, key in enumerate(keys)})
        actions = bytes.fromhex(saved['teacher_actions_hex'])
        support = sorted(action_source.formal_support(edges, actions))
        physical, features = teacher.feature_rows(np, hidden, world, [keys[row] for row in support], eta)
        posterior = [Fraction(value) for value in world['raw_laws']['learned']['posterior']]
        representations = {}
        for local_row, row_index in enumerate(support):
            position = int(physical[local_row])
            state = world['states'][position]
            if position not in representations:
                mass, bank, public = actor.represent(world['public'], state)
                representation = np.r_[public, mass, bank]
                assert representation.shape == (85,) and representation[3] == state['charges']
                reconstructed_hidden = np.tanh(actor.network['w1'] @ representation + actor.network['b1'])
                reconstructed_output = actor.network['w2'] @ reconstructed_hidden + actor.network['b2']
                assert reconstructed_hidden.tobytes() == hidden[position, :48].tobytes()
                assert reconstructed_output.tobytes() == parent_output[case['start'] + position].tobytes()
                representations[position] = representation
                counts['original_represent_calls'] += 1
                counts['original_row_forward_bit_checks'] += 1
            feature = features[local_row]
            parent_q = parent_output[case['start'] + position, :3]
            belief = float(2 * posterior[position] - 1)
            scores = np.array([0.0, *parent_q, -belief - float(feature[51]), belief - float(feature[51])])
            desired = actions[row_index]
            assert world['masks'][position][desired]
            training_row = len(inputs)
            inputs.append(representations[position])
            extras.append(feature[49:53])
            parents.append(parent_q)
            cached_features.append(feature)
            mappings.append(dict(world=case['name'], augmented_row=row_index, physical_row=position,
                                 exact_fee=str(keys[row_index][1]), teacher_action=desired))
            for competitor, legal in enumerate(world['masks'][position]):
                if not legal or competitor == desired:
                    continue
                coefficient, gap = action_source.pair_constraint(feature, scores, desired, competitor)
                if not np.any(coefficient):
                    continue
                signed_actions = np.zeros(3)
                if desired in (1, 2, 3):
                    signed_actions[desired - 1] += 1
                if competitor in (1, 2, 3):
                    signed_actions[competitor - 1] -= 1
                matrix.append(coefficient)
                rhs.append(gap + 2.0 ** -20)
                world_labels.append(world_number)
                pair_rows.append(training_row)
                coefficients.append(signed_actions)
        input_pins.append(dict(world=case['world'], features=case['features'], prepared=prepared['case']))
    labels = np.asarray(world_labels)
    frequencies = np.bincount(labels, minlength=177)
    weights = 1.0 / (177 * frequencies[labels])
    rebuilt = dict(matrix=np.asarray(matrix, dtype='<f8'), rhs=np.asarray(rhs, dtype='<f8'), weights=weights)
    with np.load(io.BytesIO(read_input(manifest, 'constraints')), allow_pickle=False) as frozen:
        for name, actual in rebuilt.items():
            expected = frozen['teacher_support_' + name]
            assert actual.shape == expected.shape and actual.tobytes() == expected.tobytes(), name
    assert rebuilt['matrix'].shape == (2765, 159) and len(inputs) == 1052 and np.all(frequencies > 0)
    fixture = dict(encoder_inputs=np.asarray(inputs), risk_features=np.asarray(extras), parent_q=np.asarray(parents),
                   cached_features=np.asarray(cached_features), pair_rows=np.asarray(pair_rows, dtype=np.int64),
                   coefficients=np.asarray(coefficients), rhs=rebuilt['rhs'], weights=weights)
    np.savez_compressed(output / 'TRAINING_INPUTS.private.npz', **fixture)
    (output / 'ROW_MAPPING.private.json').write_text(json.dumps(mappings, sort_keys=True) + '\n')
    manifest_identity = pin(storage.encoded(input_pins))
    assert manifest_identity['sha256'] == 'fb421dbbf05be21111f15a57300a812f3ba11c8edb816679a1abc0745f8dc2e3'
    details = dict(worlds=177, support_rows=1052, adjustable_constraints=2765, counts=dict(counts),
                   exact_constraint_bytes_matched=True, source_bound_input_manifest=manifest_identity,
                   training_inputs=pin((output / 'TRAINING_INPUTS.private.npz').read_bytes()),
                   constraint_array_pins={name: pin(value.tobytes()) for name, value in rebuilt.items()},
                   representation_independent_of_edited_tensors=True, original_physical_charge_input_preserved=True,
                   teacher_DPs=0, new_worlds=0, new_PMFS=0, CPU_seconds=time.process_time() - started)
    return model, fixture, details
