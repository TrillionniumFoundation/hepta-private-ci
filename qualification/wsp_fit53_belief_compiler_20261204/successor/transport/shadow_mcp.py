#!/usr/bin/env python3
"""Exercise an isolated full Rust runtime through real stdio MCP requests.

Only synthetic fixtures and a new private state directory are used. The policy
declares a disabled fixture host, no worker profiles, and one local fixture root.
This qualifies tool transport, bounded native operations and immutable recovery;
it does not activate a model or measure unseen task quality.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import selectors
import struct
import subprocess
import time

from owned_cleanup import cleanup_owned


NATIVE_TOOLS = {
    'weight_cohort_patch', 'weight_cohort_restore', 'weight_linear_ridge_plan',
    'weight_bellman_plan', 'weight_continuation_certificate',
    'weight_semantic_replay', 'weight_semantic_certificate',
    'weight_guarded_linear_patch',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()


def f32(value):
    return struct.pack('<f', value).hex()


def f64(value):
    return struct.pack('<d', value).hex()


class Client:
    def __init__(self, binary, policy, fixtures, output, number, transcript):
        self.transcript = transcript
        self.number = number
        self.serial = 0
        self.buffer = bytearray()
        self.successful_tools = set()
        self.errors = (output / f'stdio-session-{number}.stderr').open('wb')
        env = os.environ.copy()
        env['TOKIO_WORKER_THREADS'] = '2'
        self.process = subprocess.Popen(
            [str(binary), 'mcp', '--path', str(fixtures), '--runtime-config', str(policy)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors,
            cwd=fixtures, env=env, start_new_session=True,
        )
        os.set_blocking(self.process.stdout.fileno(), False)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        try:
            self.server = self.rpc('initialize', {
                'protocolVersion': '2026-07-28', 'capabilities': {},
                'clientInfo': {'name': 'hepta-wsp-shadow-qualification', 'version': '1'},
            })['result']
            self.notify('notifications/initialized')
        except BaseException:
            self.transcript.append({'initialization_cleanup': cleanup_owned(self),
                                    'session': self.number})
            raise

    def notify(self, method):
        self.process.stdin.write(encoded({'jsonrpc': '2.0', 'method': method}) + b'\n')
        self.process.stdin.flush()

    def receive(self, request_id, deadline):
        while time.monotonic() < deadline:
            while b'\n' in self.buffer:
                line, _, rest = self.buffer.partition(b'\n')
                self.buffer = bytearray(rest)
                if not line:
                    continue
                response = json.loads(line)
                if response.get('id') == request_id:
                    return response
            if not self.selector.select(max(0, deadline - time.monotonic())):
                break
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise RuntimeError(f'owned stdio runtime closed: {self.process.poll()}')
            self.buffer.extend(chunk)
            if len(self.buffer) > 4 * 1024 * 1024:
                raise RuntimeError('stdio response exceeds the qualification byte ceiling')
        raise TimeoutError('owned stdio MCP response exceeded 45 seconds')

    def rpc(self, method, params):
        self.serial += 1
        request = {'jsonrpc': '2.0', 'id': self.serial, 'method': method, 'params': params}
        raw = encoded(request)
        started = time.monotonic()
        self.process.stdin.write(raw + b'\n')
        self.process.stdin.flush()
        response = self.receive(self.serial, started + 45)
        retained = response
        if method == 'tools/list' and 'result' in response:
            retained = {'tool_names': sorted(t['name'] for t in response['result']['tools']),
                        'next_cursor': response['result'].get('nextCursor')}
        self.transcript.append({
            'session': self.number, 'request': request, 'request_sha256': digest(raw),
            'response_sha256': digest(encoded(response)), 'response': retained,
            'elapsed_seconds': time.monotonic() - started,
        })
        return response

    def call(self, name, arguments, expect_error=False):
        response = self.rpc('tools/call', {'name': name, 'arguments': arguments})
        result = response.get('result', {})
        failed = 'error' in response or result.get('isError', False)
        if expect_error:
            if not failed:
                raise AssertionError(f'{name}: expected explicit refusal')
            return response
        if failed:
            raise AssertionError(f'{name}: {response}')
        texts = [c['text'] for c in result['content'] if c.get('type') == 'text']
        if len(texts) != 1:
            raise AssertionError(f'{name}: expected one complete JSON text response')
        self.successful_tools.add(name)
        return json.loads(texts[0])

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                # This PID is exclusively owned by this qualification; no service is touched.
                self.transcript.append({'eof_timeout_cleanup': cleanup_owned(self),
                                        'session': self.number})
                raise RuntimeError('owned stdio runtime did not close normally on EOF')
        self.selector.close()
        self.errors.close()
        if self.process.returncode != 0:
            raise RuntimeError(f'owned stdio runtime exited {self.process.returncode}')


def semantic_fixture(source):
    coords = [-1.0 + i / 16.0 for i in range(1, 32)] + [-1.0, 1.0]
    identity = [[float(i == j) for j in range(33)] for i in range(33)]
    model = {
        'schema': 'joint-policy-v1', 'family': 'renewal', 'fit': 11,
        'public_dimensions': 43, 'head_dimensions': [85, 48, 4], 'n_grid': 31,
        'coordinates': coords, 'confusion': [[0.75, 0.25], [0.25, 0.75]],
        'network': {'w1': [[0.0] * 85 for _ in range(48)], 'b1': [0.0] * 48,
                    'w2': [[0.0] * 48 for _ in range(4)], 'b2': [1.0, -1.0, 0.0, 0.0]},
        'core': {'kind': 'full_distribution_ctmc',
                 'tables': [{'dt': 1.0, 'drive': 0, 'matrix': identity}],
                 'generators': None, 'raw': None, 'physical': None,
                 'optimizer_constraint': None},
        'nominal_raw': None, 'parameter_count': 0,
        'target': 'sign(X_deadline6)>0, including early submit; learned belief is not privileged posterior',
        'bank_semantics': 'no-new-observation predictive state probability at next boundary, two boundaries and deadline6; thresholds normalized(-.5,0,.5), strict>; actual scheduled future drives and durations',
    }
    public = {
        'schema': 'joint-current-at-due-fixed-deadline-v1', 'id': 'analytic-fixture',
        'deadline': 6, 'target_tick': 6, 'initial_budget': 3, 'duration': [1.0] * 6,
        'drive': [0] * 6, 'reliability': [1.0] * 6, 'read_price': [0.0] * 6,
        'read_delay': [1] * 6, 'latency_price': 0.025, 'repair_price': 0.0,
        'failure_probability': 0.1, 'prior_distance': 0.375,
        'packets': ['unused'] * 6, 'packet_sha256': ['0' * 64] * 6,
    }
    request = {
        'profile': 'hepta.joint-renewal.endpoint-replay.v1',
        'checkpoint_json': encoded(model).decode(), 'public_json': encoded(public).decode(),
        'expected_checkpoint_sha256': digest(encoded(model)),
        'expected_public_sha256': digest(encoded(public)),
        'traces': [{'source_row': 0, 'steps': []}],
    }
    raw = encoded(request)
    envelope = {
        'request_json': raw.decode(), 'expected_request_sha256': digest(raw),
        'expected_core_source_sha256': digest((source / 'src/mcp/weight_semantic/lib.rs').read_bytes()),
        'expected_target_contract_sha256': digest((source / 'src/mcp/weight_semantic/target_contract.json').read_bytes()),
    }
    joined = {'replay': envelope, 'witnesses': [
        {'source_row': 0, 'competitor_action': 1, 'multiplier_f64_le_hex': f64(1.0)}]}
    for field, path in {
        'expected_join_source_sha256': 'weight_semantic_certificate.rs',
        'expected_semantic_adapter_source_sha256': 'weight_semantic.rs',
        'expected_certificate_source_sha256': 'weight_certificate.rs',
        'expected_arithmetic_source_sha256': 'weight_certificate_exact.rs',
    }.items():
        joined[field] = digest((source / 'src/mcp' / path).read_bytes())
    return request, envelope, joined


def run(args):
    binary = args.binary.resolve(strict=True)
    source = args.source.resolve(strict=True)
    actual_binary_sha = digest(binary.read_bytes())
    if actual_binary_sha != args.expected_binary_sha256:
        raise ValueError('selected shadow binary differs from its build receipt')
    output = args.output.absolute()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    state, fixtures = output / 'state', output / 'fixtures'
    state.mkdir(mode=0o700)
    fixtures.mkdir(mode=0o700)
    policy = output / 'runtime.json'
    policy_value = {
        'state_dir': str(state), 'controller_workspace_roots': [str(fixtures)],
        'hosts': {'disabled_fixture': {
            'ssh_target': 'never-connect.invalid', 'platform': 'linux',
            'remote_state_dir': str(output / 'never-launch'),
            'allow_execute': False, 'allow_pty': False, 'allow_write': False,
            'allow_job_network': False, 'allow_detached_fallback': False,
        }}, 'weight_workers': {},
    }
    policy.write_bytes(encoded(policy_value))
    policy.chmod(0o600)
    header = encoded({
        'weight': {'dtype': 'F32', 'shape': [1, 2], 'data_offsets': [0, 8]},
        'bias': {'dtype': 'F32', 'shape': [1], 'data_offsets': [8, 12]},
    })
    header += b' ' * (-len(header) % 8)
    original = struct.pack('<Q', len(header)) + header + struct.pack('<3f', 0.0, 0.0, 0.0)
    model = fixtures / 'synthetic-parent.safetensors'
    model.write_bytes(original)
    original_sha = digest(original)
    transcript, checks, clients = [], [], []
    report = {
        'schema': 'hepta.shadow-mcp-wsp-qualification.v1', 'status': 'running',
        'binary_sha256': actual_binary_sha, 'binary_path': str(binary),
        'policy_sha256': digest(policy.read_bytes()), 'policy': policy_value,
        'fixture_sha256': original_sha, 'fixture_is_synthetic': True,
        'existing_runtime_mutated': False, 'production_model_activated': False,
        'heldout_task_quality_measured': False, 'checks': checks,
    }

    def check(name, predicate, **details):
        if not predicate:
            raise AssertionError(name)
        checks.append({'name': name, 'passed': True, **details})

    def restored(receipt):
        path = Path(receipt['artifact_path']).resolve(strict=True)
        path.relative_to(state)
        return receipt['sha256'] == original_sha and path.read_bytes() == original

    def artifact_count():
        root = state / 'weight-artifacts-v1'
        return sum(p.is_dir() and p.name.startswith(('wa1_', 'wc1_'))
                   for p in root.iterdir()) if root.exists() else 0

    try:
        client = Client(binary, policy, fixtures, output, 1, transcript)
        clients.append(client)
        report['server_info'] = client.server.get('serverInfo')
        report['protocol_version'] = client.server['protocolVersion']
        tools = client.rpc('tools/list', {})['result']
        names = {t['name'] for t in tools['tools']}
        check('all_eight_native_tools_advertised', NATIVE_TOOLS <= names)
        check('no_resident_worker_profile_or_shell', 'weight_open' not in names and 'shell' not in names)
        report['tool_count'] = len(names)
        inputs = [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]
        base_forward = client.call('weight_linear_forward', {
            'source': {'kind': 'path', 'path': str(model), 'expected_sha256': original_sha,
                       'tensor_name': 'weight'}, 'inputs': inputs, 'bias': None})
        check('baseline_f32_predictions', base_forward['outputs'] == [[0.0], [0.0], [0.0]])
        plan = client.call('weight_linear_ridge_plan', {
            'features': [[1.0, 1.0]], 'targets': [[2.0]], 'sample_weights': [[1.0]],
            'base_weights': [[0.0, 0.0]], 'lambda': 1e-16})
        check('lost_penalty_uses_qr_through_mcp', plan['augmented_qr_fallback_outputs'] == 1
              and plan['weights_f32'] == [[1.0, 1.0]] and plan['gradient_steps'] == 0)
        patch = {'path': str(model), 'expected_sha256': original_sha,
                 'tensor_name': 'weight', 'edits': plan['f32_element_edits']}
        guard = {'patch': patch, 'inputs': inputs, 'bias': None,
                 'objective': {'kind': 'squared_error', 'targets': [[1.0], [1.0], [2.0]]},
                 'minimum_gain': 0.0, 'constraints': [], 'max_update_l2_norm': 1.5}
        accepted = client.call('weight_guarded_linear_patch', guard)
        check('ridge_to_authenticated_guard_acceptance', accepted['outcome'] == 'accepted_on_supplied_rows'
              and accepted['primary_after'] == 0.0 and not accepted['production_eligible'])
        after = client.call('weight_linear_forward', {
            'source': {'kind': 'artifact', 'artifact_id': accepted['candidate']['artifact_id'],
                       'tensor_name': 'weight'}, 'inputs': inputs, 'bias': None})
        check('candidate_native_forward_matches_targets', after['outputs'] == [[1.0], [1.0], [2.0]])
        explicit = client.call('weight_artifact_restore', {'artifact_id': accepted['candidate']['artifact_id']})
        check('explicit_restore_has_every_original_byte', restored(explicit))
        harmful = copy.deepcopy(guard)
        for edit in harmful['patch']['edits']:
            edit['replacement_hex'] = f32(-1.0)
        rejected = client.call('weight_guarded_linear_patch', harmful)
        check('harmful_edit_automatically_restored', rejected['outcome'] == 'rejected_and_restored'
              and not rejected['accepted'] and restored(rejected['restoration']))
        preserved = copy.deepcopy(guard)
        preserved['constraints'] = [{'kind': 'preserve', 'column': 0, 'max_absolute_change': 0.0}]
        rejected_preserve = client.call('weight_guarded_linear_patch', preserved)
        check('better_score_cannot_override_preservation', rejected_preserve['gain'] > 0
              and rejected_preserve['outcome'] == 'rejected_and_restored'
              and restored(rejected_preserve['restoration']))
        no_op = copy.deepcopy(guard)
        for edit in no_op['patch']['edits']:
            edit['replacement_hex'] = edit['expected_hex']
        rejected_noop = client.call('weight_guarded_linear_patch', no_op)
        check('zero_gain_is_rejected_and_restored', rejected_noop['gain'] == 0
              and rejected_noop['outcome'] == 'rejected_and_restored'
              and restored(rejected_noop['restoration']))
        too_small = copy.deepcopy(guard)
        too_small['max_update_l2_norm'] = 1.4
        count = artifact_count()
        client.call('weight_guarded_linear_patch', too_small, expect_error=True)
        check('exact_f32_norm_refuses_before_publication', artifact_count() == count)
        wrong_source = copy.deepcopy(guard)
        wrong_source['patch']['expected_sha256'] = '0' * 64
        client.call('weight_guarded_linear_patch', wrong_source, expect_error=True)
        check('source_sha_refuses_before_publication', artifact_count() == count)
        cohort = {
            'request_id': digest(b'shadow-cohort-v1'), 'path': str(model),
            'expected_sha256': original_sha,
            'identity': {key: digest(encoded({'fixture': original_sha, 'binding': key})) for key in
                         ['code_sha256', 'tensor_map_sha256', 'data_manifest_sha256',
                          'objective_sha256', 'dependency_manifest_sha256']},
            'members': [{'tensor_name': name, 'maximum_update_l2_norm': 1.0,
                         'edits': [{'index': 0, 'expected_hex': f32(0.0), 'replacement_hex': f32(1.0)}]}
                        for name in ['weight', 'bias']],
            'maximum_update_l2_norm': 1.5, 'training': {'policy': 'inference_only'},
        }
        cohort_result = client.call('weight_cohort_patch', cohort)
        check('two_tensor_cohort_is_atomic_and_inference_only', cohort_result['members'] == 2
              and cohort_result['all_members_verified'] and not cohort_result['incumbent_pointer_modified'])
        cohort_restore = client.call('weight_cohort_restore', {
            'request_id': digest(b'shadow-cohort-restore-v1'), 'artifact_id': cohort_result['artifact_id']})
        check('cohort_restore_has_every_original_byte', restored(cohort_restore))
        bad_cohort = copy.deepcopy(cohort)
        bad_cohort['request_id'] = digest(b'shadow-cohort-too-small-v1')
        bad_cohort['maximum_update_l2_norm'] = 1.4
        count = artifact_count()
        client.call('weight_cohort_patch', bad_cohort, expect_error=True)
        check('joint_cohort_budget_refuses_before_publication', artifact_count() == count)
        terminal = lambda value: {'kind': 'terminal', 'value': value}
        branch = lambda probability, successor, reward, fee: {
            'probability': probability, 'successor': successor, 'reward': reward, 'fee': fee}
        continuation = lambda branches: {'kind': 'continue', 'branches': branches}
        bellman = client.call('weight_bellman_plan', {'states': [
            {'actions': [terminal(2.0), None, None, None, None, None]},
            {'actions': [terminal(0.0), None, None, None, None, terminal(4.0)]},
            {'actions': [terminal(0.0), continuation([branch(0.25, 0, 0.0, 0.5),
                                                     branch(0.75, 1, 0.0, 0.5)]), None, None, None, None]},
            {'actions': [terminal(3.0), None, terminal(3.0),
                         continuation([branch(1.0, 2, 1.0, 0.25)]), None, None]},
        ]})
        check('finite_dag_has_analytic_values_and_actions',
              [s['value'] for s in bellman['states']] == [2.0, 4.0, 3.0, 3.75]
              and [s['action'] for s in bellman['states']] == [0, 5, 1, 3]
              and not bellman['environment_law_verified'])
        request, envelope, joined = semantic_fixture(source)
        replay = client.call('weight_semantic_replay', envelope)
        check('semantic_replay_constructs_hidden_and_teacher', replay['rows'][0]['target_action'] == 2
              and len(replay['rows'][0]['hidden']) == 49 and replay['hidden_program_reexecuted'])
        proof = client.call('weight_semantic_certificate', joined)
        check('semantic_join_produces_exact_separation_witness',
              proof['certificate']['proof']['verdict'] == 'F64_NECESSARY_SYSTEM_INFEASIBLE'
              and proof['witness_semantics_reexecuted_and_joined'] and not proof['production_eligible'])
        direct = client.call('weight_continuation_certificate', {
            'semantics': 'binary64_rne_gradual_separate_products_sum49_v1',
            'checkpoint_json': request['checkpoint_json'],
            'expected_checkpoint_sha256': request['expected_checkpoint_sha256'],
            'expected_witness_sha256': proof['certificate']['witness_sha256'],
            'source': proof['certificate']['source'], 'rows': proof['generated_witness_rows'],
        })
        check('direct_exact_checker_matches_joined_witness', direct['proof'] == proof['certificate']['proof'])
        forged = copy.deepcopy(envelope)
        forged['expected_core_source_sha256'] = '0' * 64
        client.call('weight_semantic_replay', forged, expect_error=True)
        check('all_eight_native_tools_executed_successfully', NATIVE_TOOLS <= client.successful_tools)
        first_ids = (accepted['evaluation_id'], accepted['candidate']['artifact_id'],
                     rejected['evaluation_id'], rejected['restoration']['artifact_id'])
        client.close()
        client = Client(binary, policy, fixtures, output, 2, transcript)
        clients.append(client)
        accepted_again = client.call('weight_guarded_linear_patch', guard)
        rejected_again = client.call('weight_guarded_linear_patch', harmful)
        second_ids = (accepted_again['evaluation_id'], accepted_again['candidate']['artifact_id'],
                      rejected_again['evaluation_id'], rejected_again['restoration']['artifact_id'])
        check('durable_guard_receipts_survive_owned_stdio_restart', first_ids == second_ids
              and rejected_again['outcome'] == 'rejected_and_restored'
              and restored(rejected_again['restoration']))
        check('parent_file_remains_byte_identical', model.read_bytes() == original)
        client.close()
        report.update(status='passed', successful_native_tools=sorted(NATIVE_TOOLS),
                      checks_passed=len(checks), rpc_count=len(transcript),
                      owned_stdio_sessions=2, candidate_artifacts=artifact_count(),
                      interrupted_inflight_request_tested=False,
                      scope='synthetic whole-service stdio integration and graceful restart; no task efficacy or live-service migration')
    except Exception as error:
        report.update(status='failed', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        report['owned_process_cleanup'] = [cleanup_owned(client) for client in clients]
        (output / 'rpc-transcript.json').write_text(json.dumps(transcript, indent=2) + '\n')
        report['transcript_sha256'] = digest((output / 'rpc-transcript.json').read_bytes())
        (output / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--expected-binary-sha256', required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args())
