"""Fixed native noninterference controls on the actual fit53 checkpoint."""
import copy
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time

from mcp_transport import Client, digest, encoded


def read_pin(pin):
    p = Path(pin['path'])
    before = p.stat()
    raw = p.read_bytes()
    after = p.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
    assert len(raw) == pin['bytes'] and digest(raw) == pin['sha256']
    return raw


def network_words(model):
    n = model['network']
    flat = [v for r in n['w1'] for v in r] + n['b1']
    flat += [v for r in n['w2'] for v in r] + n['b2']
    assert len(flat) == 4324
    return struct.pack('<4324d', *flat)


def traces(public):
    rows = [{'source_row': n, 'steps': [{'action': 1, 'completion': None} for _ in range(n)]}
            for n in (0, 1, 3, 6)]
    due = public['read_delay'][0]
    for index, (failed, observation) in enumerate(((False, 0), (False, 1), (True, None))):
        steps = [{'action': 2 if tick == 0 else 1,
                  'completion': {'observation_tick': due, 'failure': failed, 'observation': observation}
                  if tick + 1 == due else None} for tick in range(due)]
        rows.append({'source_row': 10 + index, 'steps': steps})
        if failed:
            rows.append({'source_row': 13, 'steps': steps + [{'action': 3, 'completion': None}]})
    assert len(rows) == 8
    return rows


def variants(original):
    raw = copy.deepcopy(original)
    raw['core']['raw'] = [x + 0.125 for x in raw['core']['raw']]
    raw['core']['physical']['reset_plus'] = 0.25
    raw['core']['physical']['reset_minus'] = -0.25
    raw['core']['physical']['reset_sd'] = 0.125
    erased = copy.deepcopy(original)
    for name in ('raw', 'physical', 'generators', 'optimizer_constraint'):
        erased['core'][name] = None
    erased['nominal_raw'] = None
    erased['parameter_count'] = 0
    bias = copy.deepcopy(original)
    bias['network']['b2'][0] += 0.25
    law = copy.deepcopy(original)
    for table in law['core']['tables']:
        for i, row in enumerate(table['matrix']):
            for j, value in enumerate(row):
                row[j] = 0.5 * value + (0.5 if i == j else 0.0)
    return [('baseline', original), ('raw_reset_annotations', raw),
            ('ignored_annotations_erased', erased), ('wait_bias_positive_control', bias),
            ('transition_mixture_positive_control', law)]


def main():
    root = Path(sys.argv[1])
    raw_plan = (root / 'PLAN.json').read_bytes()
    assert digest(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, value in plan['sources'].items():
        assert digest((root / name).read_bytes()) == value
    binary = read_pin(plan['binary'])
    baseline = read_pin(plan['checkpoint'])
    public_bytes = [(pin, read_pin(pin)) for pin in plan['public']]
    assert ctypes.CDLL(None).fegetround() == 0
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    original = json.loads(baseline)
    before_words = network_words(original)
    models = variants(original)
    for label, model in models:
        if label != 'wait_bias_positive_control':
            assert network_words(model) == before_words
        if label != 'transition_mixture_positive_control':
            assert model['core']['tables'] == original['core']['tables']
        if label.startswith(('raw_', 'ignored_')):
            assert model['confusion'] == original['confusion']
    assert sum(a != b for a, b in zip(struct.unpack('<4324Q', before_words),
           struct.unpack('<4324Q', network_words(models[3][1])))) == 1
    output = root / 'output'
    output.mkdir(mode=0o700)
    state = output / 'state'
    state.mkdir(mode=0o700)
    policy = output / 'runtime.json'
    policy.write_bytes(encoded({'state_dir': str(state), 'controller_workspace_roots': [str(root)],
        'hosts': {'disabled_fixture': {'ssh_target': 'never-connect.invalid', 'platform': 'linux',
        'remote_state_dir': str(output/'never-launch'), 'allow_execute': False, 'allow_pty': False,
        'allow_write': False, 'allow_job_network': False, 'allow_detached_fallback': False}},
        'weight_workers': {}}))
    policy.chmod(0o600)
    started = time.monotonic()
    transcript, rows = [], []
    client = None
    failure = None
    close_failure = None
    try:
        client = Client(Path(plan['binary']['path']), policy, root, output, 1, transcript)
        listed = client.rpc('tools/list', {})['result']['tools']
        assert 'weight_semantic_replay' in {x['name'] for x in listed}
        for pin, public_raw in public_bytes:
            public = json.loads(public_raw)
            baseline_rows = None
            for label, model in models:
                model_raw = baseline if label == 'baseline' else encoded(model)
                request = encoded({'profile': 'hepta.joint-renewal.endpoint-replay.v1',
                    'checkpoint_json': model_raw.decode(), 'expected_checkpoint_sha256': digest(model_raw),
                    'public_json': public_raw.decode(), 'expected_public_sha256': digest(public_raw),
                    'traces': traces(public)})
                actual = client.call('weight_semantic_replay', {'request_json': request.decode(),
                    'expected_request_sha256': digest(request),
                    'expected_core_source_sha256': plan['core_source_sha256'],
                    'expected_target_contract_sha256': plan['target_contract_sha256']})
                assert actual['core_source_sha256'] == plan['core_source_sha256']
                assert actual['target_contract_sha256'] == plan['target_contract_sha256']
                assert actual['checkpoint_sha256'] == digest(model_raw)
                assert not actual['production_eligible'] and not actual['task_value_improvement_qualified']
                assert len(actual['rows']) == 8
                if label == 'baseline':
                    baseline_rows = actual['rows']
                equal = encoded(actual['rows']) == encoded(baseline_rows)
                if label in ('raw_reset_annotations', 'ignored_annotations_erased'):
                    assert equal, label
                changed_wait = sum(struct.pack('<d', a['network_scores'][1]) != struct.pack('<d', b['network_scores'][1])
                                   for a, b in zip(actual['rows'], baseline_rows))
                changed_mass = sum(encoded(a['mass']) != encoded(b['mass'])
                                   for a, b in zip(actual['rows'], baseline_rows))
                if label == 'wait_bias_positive_control':
                    assert changed_wait == 8 and not equal
                    for a, b in zip(actual['rows'], baseline_rows):
                        for key in ('state', 'public_features', 'mass', 'bank', 'hidden', 'teacher_q', 'legal', 'target_action'):
                            assert encoded(a[key]) == encoded(b[key]), key
                        assert encoded([a['network_scores'][i] for i in (0, 2, 3, 4, 5)]) == encoded([b['network_scores'][i] for i in (0, 2, 3, 4, 5)])
                if label == 'transition_mixture_positive_control':
                    assert changed_mass > 0 and not equal
                record = {'world': pin['world'], 'variant': label,
                    'checkpoint_sha256': digest(model_raw), 'network_payload_sha256': digest(network_words(model)),
                    'rows_sha256': digest(encoded(actual['rows'])), 'rows_equal_baseline': equal,
                    'wait_score_rows_changed': changed_wait, 'mass_rows_changed': changed_mass,
                    'teacher_cache_states': actual['bellman_cache_states'], 'native_wall_seconds': actual['wall_seconds']}
                rows.append(record)
                (output / (pin['world'] + '-' + label + '.json')).write_bytes(encoded(actual))
                print(json.dumps(record), flush=True)
    except BaseException as error:
        failure = repr(error)
    finally:
        if client is not None:
            try:
                client.close()
            except BaseException as error:
                close_failure = repr(error)
        (output / 'TRANSCRIPT.json').write_bytes(encoded(transcript))
        unchanged = read_pin(plan['checkpoint']) == baseline and read_pin(plan['binary']) == binary
        unchanged &= all(read_pin(pin) == raw for pin, raw in public_bytes)
        result = {'schema': 'hepta.actual-fit53-metadata-noninterference.v1',
            'passed': failure is None and close_failure is None and unchanged and len(rows) == 10,
            'failure': failure, 'close_failure': close_failure, 'plan_sha256': digest(raw_plan),
            'rows': rows, 'native_replay_calls': len(rows), 'trace_rows': sum(8 for _ in rows),
            'source_inputs_and_binary_unchanged': unchanged, 'gradient_updates': 0,
            'cost_or_quality_improvement_claimed': False, 'production_adoption': False,
            'task_contract': 'fixed-deadline endpoint; sensor repair; supplied stored T/C law',
            'not_a_physical_reset_or_first_passage_qualification': True,
            'wall_seconds': time.monotonic() - started}
        (output / 'RESULT.json').write_bytes(encoded(result))
        print(json.dumps({'passed': result['passed'], 'result_sha256': digest(encoded(result)),
            'wall_seconds': result['wall_seconds'], 'failure': failure, 'close_failure': close_failure}), flush=True)
    if not result['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
