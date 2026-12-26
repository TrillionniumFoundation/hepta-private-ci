from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import io
from pathlib import Path
import time

import numpy as np
from common import document, identity, load_member, read


LABEL = 'full_bp_4287_adam4096'


def cases_and_inputs(descriptor, reference, protocol, evidence):
    fresh, development = Path(descriptor['fresh_run']), Path(descriptor['development_run'])
    primary_protocol = document(Path(descriptor['external']['primary_protocol']))
    primary_result = document(fresh / 'RESULT.json')
    assert primary_result['completed'] and primary_result['new_worlds'] == 512 and not primary_result['candidate_reselection']
    intent = document(fresh / 'INTENT.json')
    assert intent['protocol'] == primary_protocol and intent['protocol_identity'] == identity(read(Path(descriptor['external']['primary_protocol'])))
    assert primary_protocol['historical_signatures']['count'] == 6992
    family = load_member(fresh, primary_result['family'])
    assert set(family['parameters']) == set(protocol['confirmation_comparators']) - {'e6', 'zero159', 'exact_fixed_eta_teacher'}
    development_raw_pin = identity(read(development / 'RESULT.private.json', primary_protocol['program_result']))
    development_family = document(development / 'FAMILY_BEFORE_EVALUATION.json', family['sources']['program_family'])
    assert set(development_family['parameters']) == set(family['parameters'])
    assert all({key: entry[key] for key in ('bytes', 'sha256')} == {key: family['parameters'][label][key] for key in ('bytes', 'sha256')}
               for label, entry in development_family['parameters'].items())
    manifests, input_pins = {}, dict(primary_result=identity(read(fresh / 'RESULT.json')), primary_intent=identity(read(fresh / 'INTENT.json')),
                                   development_result=development_raw_pin)
    for name in ('ALL_GRAPHS_BEFORE_EDITED_POLICY.json', 'ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json', 'ALL_PMFS.json'):
        payload = read(fresh / name, primary_result['saved_manifests'][name])
        manifests[name] = document(fresh / name, identity(payload))
        input_pins['confirmation/' + name] = identity(payload)
    graphs = manifests['ALL_GRAPHS_BEFORE_EDITED_POLICY.json']['cases']
    actions = manifests['ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json']['cases']
    pmfs = manifests['ALL_PMFS.json']['records']
    assert len(graphs) == len(actions) == len(pmfs) == 512
    assert Counter(case['split'] for case in graphs) == {'iid': 256, 'ood': 256}
    cases = []
    for graph, action, pmf in zip(graphs, actions, pmfs, strict=True):
        assert graph['name'] == action['name'] and graph['world'] == action['world']
        cases.append(dict(dataset='confirmation', name=graph['name'], split=graph['split'], states=graph['states'],
            world_root=fresh, world=graph['world'], key_root=fresh, keys=action['action'],
            comparator_root=fresh, comparator_actions=action['action'], comparator_pmf=pmf))
    development_actions = document(development / 'ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json')
    development_pmfs = document(development / 'ALL_PMFS.json')
    assert development_actions['complete'] and development_pmfs['complete']
    for name in ('ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json', 'ALL_PMFS.json'):
        input_pins['development/' + name] = identity(read(development / name))
    assert len(development_actions['actions']) == len(development_pmfs['records']) == 177
    for case, prepared, action, pmf in zip(reference['dataset']['cases'], reference['preparation']['cases'],
                                          development_actions['actions'], development_pmfs['records'], strict=True):
        cases.append(dict(dataset='development', name=case['name'], split='development', states=case['states'],
            world_root=reference['dataset_root'], world=case['world'], key_root=reference['prepared_root'], keys=prepared['case'],
            comparator_root=development, comparator_actions=action, comparator_pmf=pmf))
    input_pin = evidence.save('INPUTS_FROZEN.private.json', dict(pins=input_pins, cases=[{key: str(value) if isinstance(value, Path) else value
        for key, value in case.items()} for case in cases], historical_exclusion_count=6992,
        frozen_at_UTC=datetime.now(timezone.utc).isoformat(), independent_PMF_files_read=0))
    return cases, input_pin, input_pins


def all_actions(cases, reference, actor, core, parameters, risk_weights, evidence, counts):
    frozen = []
    for case in cases:
        world = load_member(case['world_root'], case['world'])
        assert len(world['states']) == case['states']
        saved = load_member(case['key_root'], case['keys'])
        keys = [(position, Fraction(fee)) for position, fee in saved['keys']]
        assert keys == sorted(keys) and len(keys) == len(set(keys)) and keys[0] == (0, Fraction())
        posterior = [Fraction(value) for value in world['raw_laws']['learned']['posterior']]
        encoder_inputs, actor_q, core_q = [], [], []
        for state in world['states']:
            actor_started = time.process_time()
            prediction = actor.predict(world['public'], state)
            counts['original_Actor_predict_CPU_seconds'] += time.process_time() - actor_started
            mass, bank, public = actor.represent(world['public'], state)
            representation = np.r_[public, mass, bank]
            compared, _hidden = core.continuation(parameters, representation.reshape(1, 85), np.zeros((1, 4)))
            encoder_inputs.append(representation)
            actor_q.append(prediction['q'][1:4])
            core_q.append(compared[0])
            counts['original_Actor_predict_calls'] += 1
            counts['explicit_representation_calls'] += 1
            counts['core_zero_extra_forward_calls'] += 1
        actor_q, core_q = np.asarray(actor_q, dtype='<f8'), np.asarray(core_q, dtype='<f8')
        authoritative, compared_scores = np.empty((len(keys), 6)), np.empty((len(keys), 6))
        selected, compared_actions = bytearray(len(keys)), bytearray(len(keys))
        for row, (position, fee) in enumerate(keys):
            scale, shift, _baseline = reference['risk'].terms(fee, reference['eta'])
            risk_feature = np.array([float(fee), float(Fraction(6 - world['states'][position]['tick'], 6)), float(shift), float(scale)])
            continuation = actor_q[position] + risk_weights @ risk_feature
            belief = float(2 * posterior[position] - 1)
            scores = np.array([0.0, *continuation, -belief - float(shift), belief - float(shift)])
            mask = world['masks'][position]
            selected[row] = int(np.argmax(np.where(mask, scores, -np.inf)))
            compared_actions[row], compared_scores[row] = core.decode(parameters, encoder_inputs[position], risk_feature, posterior[position], mask)
            authoritative[row] = scores
            counts['core_decode_calls'] += 1
        assert np.isfinite(authoritative).all() and np.isfinite(compared_scores).all()
        differences = dict(raw_continuation_word_mismatches=int(np.count_nonzero(actor_q.view('u8') != core_q.view('u8'))),
            raw_continuation_max_absolute_error=float(np.max(np.abs(actor_q - core_q))),
            score_word_mismatches=int(np.count_nonzero(authoritative.view('u8') != compared_scores.view('u8'))),
            score_max_absolute_error=float(np.max(np.abs(authoritative - compared_scores))),
            action_mismatches=sum(left != right for left, right in zip(selected, compared_actions, strict=True)))
        for name, value in differences.items():
            counts[name] = max(counts[name], value) if name.endswith('error') else counts[name] + value
        buffer = io.BytesIO()
        np.savez_compressed(buffer, actor_continuation=actor_q, core_continuation=core_q, actor_scores=authoritative,
                            core_scores=compared_scores, actor_actions=np.frombuffer(selected, dtype='u1'),
                            core_actions=np.frombuffer(compared_actions, dtype='u1'))
        prefix = case['dataset'] + '/' + case['name']
        forward_pin = evidence.save('forwards/' + prefix + '.npz', buffer.getvalue(), binary=True)
        action_pin = evidence.save('actions/' + prefix + '.json.gz', dict(name=case['name'], dataset=case['dataset'], split=case['split'],
            world=case['world'], keys=[[position, str(fee)] for position, fee in keys], actions={LABEL: selected.hex()},
            comparisons=differences, complete_forward_evidence=forward_pin))
        frozen.append(dict(name=case['name'], dataset=case['dataset'], split=case['split'], action=action_pin, rows=len(keys), comparisons=differences))
        counts[case['dataset'] + '_physical_states'] += len(world['states'])
        counts[case['dataset'] + '_augmented_states'] += len(keys)
        counts['action_worlds'] += 1
        if len(frozen) % 32 == 0:
            print({'phase': 'actions', 'worlds': len(frozen), 'CPU_seconds': time.process_time()}, flush=True)
    assert counts['action_worlds'] == 689 and counts['development_physical_states'] == 76984 and counts['development_augmented_states'] == 80425
    pin = evidence.save('ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json', dict(complete=True, cases=frozen, candidate=LABEL,
        frozen_at_UTC=datetime.now(timezone.utc).isoformat(), independent_PMF_files_read=0, new_gradients=0))
    return frozen, pin


def all_pmfs(cases, actions, reference, protocol, descriptor, input_pins, evidence, counts):
    development = Path(descriptor['development_run'])
    previous = document(development / 'RESULT.private.json', input_pins['development_result'])
    assert previous['completed'] and previous['new_gradient_steps'] == 0
    for filename, expected in previous['saved_manifests'].items():
        assert expected == input_pins['development/' + filename]
    records = []
    for case, entry in zip(cases, actions, strict=True):
        world = load_member(case['world_root'], case['world'])
        saved = load_member(evidence.root, entry['action'])
        keys = [(position, Fraction(fee)) for position, fee in saved['keys']]
        augmented = dict(keys=keys, index={key: number for number, key in enumerate(keys)})
        action = bytes.fromhex(saved['actions'][LABEL])
        previous = load_member(case['comparator_root'], case['comparator_pmf'])
        assert previous['name'] == case['name']
        labels = set(protocol['confirmation_comparators'])
        if case['dataset'] == 'development':
            labels.remove('exact_fixed_eta_teacher')
        recorded = dict(name=case['name'], dataset=case['dataset'], split=case['split'], laws={})
        own = reference['original'].parse_law(world['raw_laws']['learned'], world['states'], world['masks'])
        for law_name in ('learned', 'independent'):
            assert set(previous['laws'][law_name]) == labels
            law = own if law_name == 'learned' else reference['original'].parse_law(world['raw_laws'][law_name], world['states'], world['masks'])
            if law_name == 'independent':
                for position, mask in enumerate(world['masks']):
                    for selected in (1, 2, 3):
                        if mask[selected]:
                            assert sorted((child, fee) for _probability, child, fee in law['edges'][position][selected]) == sorted((child, fee) for _probability, child, fee in own['edges'][position][selected])
            posterior = [Fraction(value) for value in world['raw_laws'][law_name]['posterior']]
            distribution = reference['risk'].policy_pmf(law, posterior, augmented, action, counts)
            candidate = dict(payoff=[[str(value), str(mass)] for value, mass in sorted(distribution['payoff'].items())],
                             **{name: str(distribution[name]) for name in ('mean', 'calls', 'fees', 'completion')})
            recorded['laws'][law_name] = dict(previous['laws'][law_name], **{LABEL: candidate})
        records.append(evidence.save('pmfs/' + case['dataset'] + '/' + case['name'] + '.json.gz', recorded))
        counts['verified_comparator_PMF_members'] += 1
        if len(records) % 32 == 0:
            print({'phase': 'PMFs', 'worlds': len(records), 'CPU_seconds': time.process_time()}, flush=True)
    manifest = evidence.save('ALL_PMFS.json', dict(complete=True, records=records, new_BP_PMFS=1378, saved_comparator_worlds=689))
    return records, manifest
