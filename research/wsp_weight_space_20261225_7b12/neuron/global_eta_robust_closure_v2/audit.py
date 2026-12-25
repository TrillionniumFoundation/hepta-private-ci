"""Audit preserved all-eta scores and a fixed common-policy robust witness."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile
import evidence_decode as decode

BASE = Path(__file__).resolve().parent


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def atomic(name, value):
    target = BASE / name
    body = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    assert len(body) <= 2 * 1024**2
    temporary = target.with_suffix(target.suffix + '.tmp')
    with temporary.open('wb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, target)
    fd = os.open(BASE, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def record(value):
    assert type(value) is F
    a = abs(value.numerator).to_bytes(max(1, (abs(value.numerator).bit_length()+7)//8), 'big')
    b = value.denominator.to_bytes((value.denominator.bit_length()+7)//8, 'big')
    body = struct.pack('>BII', int(value < 0), len(a), len(b)) + a + b
    scaled = value * (1 << 48)
    low = scaled.numerator // scaled.denominator
    return {'sha256': hashlib.sha256(body).hexdigest(), 'display': float(value),
            'Q48': [low, low + (scaled.numerator % scaled.denominator != 0)]}


def metrics(pmf):
    assert sum(pmf.values(), F(0)) == 1 and all(p > 0 for p in pmf.values())
    mean = sum((r*p for (r, _), p in pmf.items()), F(0))
    calls = sum((n*p for (_, n), p in pmf.items()), F(0))
    remaining, tail = F(1, 20), F(0)
    for (reward, _), probability in sorted(pmf.items()):
        take = min(remaining, probability)
        tail -= take * reward
        remaining -= take
        if not remaining:
            break
    assert remaining == 0
    risk = 20 * tail
    return {'mean': mean, 'calls': calls, 'CVaR': risk,
            'J': mean-risk/4-calls/100}


def support(pmf, eta):
    return sum((p*(r-5*max(-r-eta,F(0))-F(n,100))
                for (r,n),p in pmf.items()),F(0))-eta/4


def main():
    assert __debug__
    sys.set_int_max_str_digits(100000)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    def interrupt(signum, frame):
        raise TimeoutError('FROZEN_SAVED_ONLY_AUDIT_LIMIT')
    signal.signal(signal.SIGXCPU, interrupt)
    signal.signal(signal.SIGALRM, interrupt)
    signal.alarm(25)
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    state = {'schema': 'hepta-global-eta-robust-closure-result-v1', 'completed': False,
        'counts': {}, 'phase': 'HASH_VERIFICATION', 'unfinished_operation': 'UNKNOWN',
        'new_DP': 0, 'new_Actor': 0, 'new_probability_propagation': 0, 'new_worlds': 0,
        'new_gradients': 0, 'new_weights': 0, 'new_candidates': 0,
        'new_actual_eta_or_mixture_search': 0,
        'old_upper_source': 'original exact all-eta DAG execution, not independent repricing'}
    def phase(name):
        state['phase'] = name
        state['unfinished_operation'] = 'UNKNOWN_UNTIL_PHASE_COMPLETES'
        atomic('SUMMARY.json', state)
    try:
        frozen = json.loads((BASE/'SOURCE_FREEZE.json').read_bytes())
        for name, expected in frozen['files'].items():
            assert pin((BASE/name).read_bytes()) == expected, name
        inputs = json.loads((BASE/'INPUTS.json').read_bytes())
        bodies = {}
        for key, row in inputs['files'].items():
            body = Path(row['path']).read_bytes()
            assert pin(body) == row['pin'], key
            bodies[key] = body
        state['counts']['input_files_verified'] = len(bodies)
        old = json.loads(bodies['old_result'])
        old_protocol = json.loads(bodies['old_protocol'])
        full_protocol = json.loads(bodies['full_protocol'])
        full_audit = json.loads(bodies['full_audit'])
        full_aggregate = json.loads(bodies['full_aggregate'])
        provenance = json.loads(bodies['full_provenance'])
        assert full_audit['passed'] is True and full_aggregate['completed'] is True
        assert full_audit['all_14_parts_all_members_verified'] is True
        assert full_audit['all_396_complete_local_Bellman_certificates_rechecked'] is True
        assert full_audit['catalog_pin'] == pin(bodies['full_catalog'])
        assert full_aggregate['independent_audit_pin'] == pin(bodies['full_audit'])
        assert full_protocol['profile']['node'] == 0 and full_protocol['profile']['depth'] == 6
        assert full_protocol['profile']['prefix_calls'] == 0
        semantics = full_protocol['semantics']
        assert (semantics['gamma'],semantics['CVaR_alpha'],semantics['lambda'],
                semantics['per_inclusive_decision_cost']) == ('1/4','19/20','5','1/100')
        assert semantics['eta'] == old_protocol['anchor_eta']
        for field, key in (('previous_protocol','old_protocol'),('previous_input','old_input_zip'),
                           ('previous_result','old_result'),('previous_source','old_source')):
            assert provenance[field] == pin(bodies[key])
        assert old['completed'] is True and old['phase'] == 'completed'
        assert old['protocol'] == pin(bodies['old_protocol'])
        assert old['completed_eta_count'] == 276 and old['counts']['pricing_eta_completions'] == 277
        assert old['counts']['closure_merged_posterior_equalities'] == 42
        assert old_protocol['control_nodes'] == 396 and old_protocol['control_edges'] == 437
        assert (old_protocol['alpha'],old_protocol['gamma'],old_protocol['hinge_multiplier'],
                old_protocol['inclusive_call_cost']) == ('19/20','1/4','5','1/100')
        assert bodies['old_result'] == bodies['old_summary']
        official = json.loads(bodies['original_inspect'])['result']
        assert official['state'] == 'COLLECTED'
        assert official['receipts']['observation']['submit_attempts'] == 1
        assert official['receipts']['release']['phase'] == 'released'
        assert official['receipts']['observation']['code_sha256'] == pin(bodies['old_source'])['sha256']
        assert pin(bodies['old_input_zip']) == old_protocol['input_archive']
        with zipfile.ZipFile(io.BytesIO(bodies['old_input_zip'])) as archive:
            manifest_raw = archive.read('MANIFEST.json')
            assert pin(manifest_raw) == old_protocol['input_manifest']
            manifest = json.loads(manifest_raw)['files']
            assert set(archive.namelist()) == set(manifest) | {'MANIFEST.json'}
            assert len(archive.namelist()) == 25
            assert all(pin(archive.read(name)) == expected for name, expected in manifest.items())
            assert archive.read('AUGMENTED_KEYS.private.json') == bodies['full_keys']
            assert archive.read('world.json.gz') == bodies['full_world']
            assert archive.read('code/evidence.py') == bodies['full_secondary_helper']
            keys = json.loads(archive.read('AUGMENTED_KEYS.private.json'))
            world = json.loads(gzip.decompress(archive.read('world.json.gz')))
            assert pin(archive.read('code/scalar_oracle.py')) == old_protocol['source_files']['scalar_oracle.py']
            assert pin(archive.read('code/global_driver.py')) == old_protocol['source_files']['global_driver.py']
        phase('SAME_COMPLETE_GRAPH_AND_LOSS_KNOTS')
        closure = json.loads(bodies['old_closure'])
        assert bodies['old_closure'] == bodies['full_closure']
        program = json.loads(bodies['full_program'])
        scalar_values = []
        for number, part in enumerate(closure['parts']):
            raw = bodies['closure_part_'+str(number)]
            assert raw == bodies['full_closure_part_'+str(number)]
            assert pin(raw) == {k:part[k] for k in ('bytes','sha256')}
            first, rows = decode.slots(raw)
            assert first == number*209 and len(rows) == part['rows'] and part['width'] == 1
            scalar_values.extend(row[0] for row in rows)
        assert len(scalar_values) == 833 and all(0 <= x <= 1 for x in scalar_values)
        assert len(closure['nodes']) == len(program['nodes']) == len(keys) == 396
        used, edges = [], 0
        for index, (node, original) in enumerate(zip(closure['nodes'], program['nodes'])):
            assert [node['state'],node['fee']] == keys[index]
            assert (node['state'],F(node['fee']),node['tick']) == (original['state'],F(original['fee']),original['tick'])
            assert node['reachable'] is True
            assert node['legal'] == [a for a, legal in enumerate(world['masks'][node['state']]) if legal]
            used.append(node['positive_index'])
            assert set(node['edges']) == set(original['branches'])
            for action, rows in node['edges'].items():
                assert [x['child'] for x in rows] == [x['child'] for x in original['branches'][action]]
                assert all(index < x['child'] < 396 for x in rows)
                assert sum((scalar_values[x['probability_index']] for x in rows),F(0)) == 1
                used.extend(x['probability_index'] for x in rows)
                edges += len(rows)
        assert sorted(used) == list(range(833)) and edges == 437
        state['counts'].update(nodes=396,edges=437,closure_scalars=833)
        rows = []
        for number, part in enumerate(old['eta_parts']):
            raw = bodies['eta_part_'+str(number)]
            assert pin(raw) == {k:part[k] for k in ('bytes','sha256')}
            first, decoded = decode.slots(raw)
            assert first == number*138 and len(decoded) == 138 and part['width'] == 2
            rows.extend(decoded)
        expected_etas = sorted({F(fee)+offset for _,fee in keys for offset in (-1,0,1)})
        assert len({F(fee) for _,fee in keys}) == 92
        assert len(rows) == len(expected_etas) == 276
        assert [eta for eta,_ in rows] == expected_etas
        family = json.loads(bodies['old_policies'])
        assert family['completed'] is True and family['all_eta_complete_before_selection'] is True
        assert len(family['eta_policies']) == len(old['eta_records']) == 276
        for number, ((eta,value), policy, summary) in enumerate(zip(rows,family['eta_policies'],old['eta_records'])):
            assert number == policy['ordinal'] == summary['ordinal']
            assert eta == F(policy['eta']) == F(summary['eta'])
            assert record(value) == policy['score'] == summary['score']
            actions = bytes.fromhex(policy['policy']['hex'])
            assert pin(actions) == {k:policy['policy'][k] for k in ('bytes','sha256')}
            assert len(actions) == 396
            assert all(a in n['legal'] for a,n in zip(actions,closure['nodes']))
        chosen = max(range(276), key=lambda i:rows[i][1])
        assert chosen == old['selected']['ordinal'] == family['selected_ordinal']
        eta, upper = rows[chosen]
        assert F(old['selected']['eta']) == F(family['selected_eta']) == eta
        assert record(upper) == old['selected']['score']
        assert family['selected_policy'] == family['eta_policies'][chosen]['policy']
        state['counts'].update(complete_eta_scores=276,complete_eta_policy_words=276*396)
        state['known_law_upper'] = record(upper)
        state['selected_eta_exact'] = str(eta)
        state['selected_original_ordinal'] = chosen
        state['upper_is_reused_DAG_execution_not_repriced'] = True
        phase('FIXED_COMMON_POLICY_ALL_LAW_MIXTURES')
        laws = ('learned_exact','archived_independent')
        pmfs, all_metrics = {}, {}
        for law in laws:
            pmfs[law] = {}
            all_metrics[law] = {}
            for label in ('e6','global'):
                row = old['metrics'][law][label]
                raw = bodies[law+'_'+label+'_pmf']
                assert pin(raw) == {k:row['PMF'][k] for k in ('bytes','sha256')}
                pmf = decode.pmf(raw)
                assert len(pmf) == row['PMF']['atoms']
                value = metrics(pmf)
                assert {k:record(v) for k,v in value.items()} == row['metrics']
                pmfs[law][label] = pmf
                all_metrics[law][label] = value
            assert old['metrics'][law]['global']['policy_sha256'] == family['selected_policy']['sha256']
        assert all_metrics[laws[0]]['global']['J'] == upper
        assert support(pmfs[laws[0]]['global'],eta) == upper
        tail_rows = []
        for law in laws:
            pmf = pmfs[law]['global']
            maximum_loss = max(-r for r,_ in pmf)
            tail_mass = sum((p for (r,_),p in pmf.items() if -r == eta),F(0))
            assert maximum_loss == eta and tail_mass >= F(1,20)
            assert all_metrics[law]['global']['CVaR'] == eta
            assert support(pmf,eta) == all_metrics[law]['global']['J']
            tail_rows.append({'law':law,'maximum_loss_exact':str(eta),
                'probability_at_maximum_loss':record(tail_mass),'mass_at_least_1_20':True})
        assert all_metrics[laws[1]]['global']['J'] >= upper
        catalog = json.loads(bodies['full_catalog'])
        assert catalog['profile_node'] == 0 and catalog['depth'] == 6
        assert catalog['source_protocol_pin'] == pin(bodies['full_protocol'])
        assert len(catalog['policies']) == 3
        for policy in catalog['policies']:
            assert policy['component_law_order'] == list(laws)
            assert F(policy['initial_controller_prior']) in (F(0),F(1,2),F(1))
            for law, saved in zip(laws,policy['component_PMFS_including_all_calls']):
                parsed = {(F(r),n):F(p) for r,n,p in saved}
                assert len(parsed) == len(saved) and parsed == pmfs[law]['global']
        state['counts'].update(saved_joint_PMFS_decoded=4,new_full_root_PMFS_equal=6)
        state['common_policy'] = {'sha256':family['selected_policy']['sha256'],
            'same_396_action_table_for_both_laws':True,'same_maximum_loss_tail':tail_rows,
            'all_theta_CVaR_constant_exact':str(eta),'J_affine_in_theta':True,
            'worst_prior': 'theta=1 (learned_exact)', 'worst_J_equals_known_law_upper':True}
        state['fixed_common_policy_metrics'] = {law:{label:{k:record(v) for k,v in values.items()}
            for label,values in labels.items()} for law,labels in all_metrics.items()}
        gates = {}
        for law in laws:
            parent,candidate = all_metrics[law]['e6'],all_metrics[law]['global']
            gate = {'mean_not_lower':candidate['mean']>=parent['mean'],
                'risk_not_higher':candidate['CVaR']<=parent['CVaR'],
                'calls_not_higher':candidate['calls']<=parent['calls'],
                'J_strictly_higher':candidate['J']>parent['J']}
            gate['all_four'] = all(gate.values())
            gate['risk_increase'] = record(candidate['CVaR']-parent['CVaR'])
            gates[law] = gate
        state['original_E6_four_gates'] = gates
        state['robust_unconstrained_all_eta_common_history_optimum_closed'] = True
        state['hard_budget_optimum_closed'] = False
        state['population_or_parameter_domain_quality_closed'] = False
        state['all_theta_claim_scope'] = 'fixed original global policy, same frozen single-world two-law graph'
        state['completed'] = True
        state['phase'] = 'COMPLETED'
        state['unfinished_operation'] = None
    except BaseException as error:
        state['failure_type'] = type(error).__name__
        state['traceback'] = traceback.format_exc()
        state['completed'] = False
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        state['CPU_seconds'] = time.process_time()-started_cpu
        state['wall_seconds'] = time.perf_counter()-started_wall
        try:
            atomic('RESULT.json',state)
        except BaseException as error:
            state['completed'] = False
            state['result_write_failure_type'] = type(error).__name__
        atomic('SUMMARY.json',state)
    print(json.dumps({'completed':state['completed'],'CPU_seconds':state['CPU_seconds']}))
    return 0 if state['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
