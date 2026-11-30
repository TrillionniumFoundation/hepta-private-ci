"""New manufactured/process controls only; no Torch, provider or model inputs."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import gpu_supervisor as G
import parent_admission as A


def document(value):
    raw = A.canonical(value) + b'\n'
    return dict(raw_utf8=raw.decode(), pin=A.pin(raw))


def fixture():
    science = {k: str(i) * 64 for i, k in enumerate((
        'protocol_sha256', 'source_closure_sha256', 'science_profile_sha256', 'panels_sha256'), 1)}
    runtime = dict(supervisor_source_sha256='a' * 64, runner_source_sha256='b' * 64,
                   profile_sha256='c' * 64, adapter_source_sha256='d' * 64)
    admission = dict(schema='hepta-scalenet-parent-admission-v1', science=science,
        runtime=runtime, parents={}, global_dev_barrier_sha256='e' * 64)
    observed = {}
    for arm in A.ARMS:
        identity = dict(job_id='job-' + arm, payload_sha256=A.digest(arm), endpoint='fixture-only',
                        kernel_id='kernel-' + arm, session_id='session-' + arm)
        inputs = [dict(name='source.zip', bytes=5, sha256=A.digest('source'))]
        launch = dict(schema='hepta-scalenet-worker-launch-v1', request_sha256=A.digest('request-' + arm),
            phase='A', arm=arm, protocol_sha256=science['protocol_sha256'],
            source_closure_sha256=science['source_closure_sha256'], limits=A.LIMITS,
            supervisor_source_sha256=runtime['supervisor_source_sha256'], runtime=runtime)
        owner = dict(schema='hepta-scalenet-worker-final-v1', launch_pin=document(launch)['pin'],
            request_sha256=launch['request_sha256'], status='SUCCEEDED', worker_started=True,
            worker_exit_code=0, worker_signal=None, worker_reaped=True, cleanup_certain=True,
            scientific_cost_complete=True, scientific_cpu_seconds=0.25, scientific_wall_seconds=0.5,
            same_official_process_group=True, unexpected_descendants=[], errors=[],
            worker_pid=42, waited_cpu_seconds=0.25,
            waited_usage=[dict(pid=42, user_cpu_seconds=0.2, system_cpu_seconds=0.05, max_rss_kib=1)])
        input_receipt = dict(identity, schema='hepta-whole-inputs-v1', phase='before_user_child',
                             complete=True, user_code_started=False,
                             inputs_sha256=A.digest(inputs), files=inputs)
        original = {name: (arm + '/' + name).encode() for name in A.ARTIFACTS}
        for key, name, value in (('owner_launch', 'owner/OWNED_LAUNCH.json', launch),
                                 ('owner_final', 'owner/OWNED_FINAL.json', owner),
                                 ('input_receipt', 'INPUT_RECEIPT.json', input_receipt)):
            original[name] = document(value)['raw_utf8'].encode()
        pins = {k: A.pin(v) for k, v in original.items()}
        entries = {k: dict(remote_path='fixture/' + k, size=p['bytes'], sha256=p['sha256'])
                   for k, p in pins.items()}
        manifest = document(dict(identity, entries=entries, errors=[]))
        cloud = dict(identity, state='succeeded', exit_code=0, cloud_execution_stopped=True,
            cloud_process_group_alive=False, artifact_manifest_size=manifest['pin']['bytes'],
            artifact_manifest_sha256=manifest['pin']['sha256'])
        status = dict(identity, state='succeeded', submit_attempts=1, local_only_cancel=False,
            code_sha256=A.digest('code-' + arm), cloud_observation='fresh', refresh_error=None,
            cloud_receipt=cloud, cloud_execution_stopped=True, artifacts=entries,
            inputs=inputs, inputs_sha256=A.digest(inputs))
        content = dict(bindings=dict(science, arm=arm, checkpoint_sha256=A.digest('parent-' + arm)),
            completion_pin=pins['science/PACKS.json'],
            packs={k: pins['science/' + k] for k in A.PACK_NAMES},
            result_pin=A.pin(b'original-result-' + arm.encode()),
            all_dev_seal_sha256=A.digest('seal-' + arm),
            selected_candidate_map_sha256=A.digest('selected-' + arm))
        admission['parents'][arm] = dict(job_identity=identity, code_sha256=status['code_sha256'],
            owner_request_sha256=launch['request_sha256'], status=document(status),
            artifact_manifest=manifest, owner_launch=document(launch), owner_final=document(owner),
            input_receipt=document(input_receipt), fetched_file_pins=pins, content=content,
            fetches={k: document(dict(job_id=identity['job_id'], artifact=k, verified=True,
                                      size=p['bytes'], sha256=p['sha256'], path='fixture/' + k))
                     for k, p in pins.items()})
        observed[arm] = content
    return admission, science, runtime, observed


class AdmissionControls(unittest.TestCase):
    def test_complete_chain_and_late_outer_failure(self):
        self.assertEqual(G.worker_argv('python', 'entry.py', 'config.json', 'f' * 64),
                         ['python', '-B', '-u', 'entry.py', 'config.json', 'f' * 64])
        value, science, runtime, observed = fixture()
        raw = A.canonical(value)
        gate = A.admit(raw, A.pin(raw)['sha256'], science, runtime)
        result = A.match_contents(gate, observed, value['global_dev_barrier_sha256'])
        self.assertFalse(result['provider_authentication_established_here'])
        changed = copy.deepcopy(value)
        status, _ = A.document(changed['parents']['full']['status'])
        status['cloud_receipt']['exit_code'] = 1  # PACKS/owner claims still success.
        status['state'] = status['cloud_receipt']['state'] = 'failed'
        changed['parents']['full']['status'] = document(status)
        raw = A.canonical(changed)
        with self.assertRaisesRegex(ValueError, 'terminal'):
            A.admit(raw, A.pin(raw)['sha256'], science, runtime)
        changed = copy.deepcopy(value)
        del changed['parents']['full']['fetches']['science/CAUSAL.zip']
        raw = A.canonical(changed)
        with self.assertRaisesRegex(ValueError, 'fetch set'):
            A.admit(raw, A.pin(raw)['sha256'], science, runtime)
        wrong = copy.deepcopy(observed)
        wrong['noprice']['selected_candidate_map_sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'candidates'):
            A.match_contents(gate, wrong, value['global_dev_barrier_sha256'])


class ProcessControls(unittest.TestCase):
    def limits(self, wall=3.0):
        return dict(soft_cpu_seconds=2, hard_cpu_seconds=3,
                    hard_wall_seconds=wall, provider_wall_seconds=10)

    def test_wait4_success_and_nonzero_preserve_group(self):
        group = os.getpgrp()
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / 'entry.py'
            entry.write_text("import sys\nassert sys.dont_write_bytecode\n"
                             "assert sys.argv[1:] == ['input.json', '" + 'f' * 64 + "']\n")
            ok = G.observe(G.worker_argv(sys.executable, str(entry), 'input.json', 'f' * 64), self.limits())
        self.assertEqual(ok['status'], 'SUCCEEDED')
        self.assertTrue(ok['worker_reaped'] and ok['scientific_cost_complete'])
        self.assertEqual(ok['official_process_group'], group)
        self.assertEqual(os.getpgrp(), group)
        self.assertGreater(ok['scientific_cpu_seconds'], 0)
        bad = G.observe([sys.executable, '-c', 'raise SystemExit(7)'], self.limits())
        self.assertEqual(bad['status'], 'FAILED')
        self.assertEqual(bad['worker_exit_code'], 7)
        self.assertTrue(bad['worker_reaped'] and bad['cleanup_certain'])

    def test_timeout_and_adopted_orphan_are_not_success(self):
        timed = G.observe([sys.executable, '-c', 'import time; time.sleep(30)'], self.limits(0.10))
        self.assertEqual(timed['status'], 'TIMED_OUT')
        self.assertTrue(timed['worker_reaped'] and timed['scientific_cost_complete'])
        orphan = G.observe([sys.executable, '-c',
            'import os,time; p=os.fork(); time.sleep(30) if p==0 else os._exit(0)'], self.limits())
        self.assertEqual(orphan['status'], 'FAILED')
        self.assertTrue(orphan['worker_reaped'] and orphan['scientific_cost_complete'])
        self.assertEqual(len(orphan['unexpected_descendants']), 1)
        self.assertEqual(G.children(), [])

    def test_pidfd_open_refusal_and_lost_wait_accounting(self):
        with mock.patch.object(os, 'pidfd_open', side_effect=OSError('manufactured pidfd failure')):
            refused = G.observe([sys.executable, '-c', 'pass'], self.limits())
        self.assertNotEqual(refused['status'], 'SUCCEEDED')
        self.assertTrue(refused['worker_reaped'] and refused['scientific_cost_complete'])
        real_wait = os.wait4
        def lost_wait(pid, options):
            real_wait(pid, 0)  # The control safely reaps; owner never receives the usage.
            raise ChildProcessError('manufactured lost wait4 receipt')
        with mock.patch.object(os, 'wait4', side_effect=lost_wait):
            unknown = G.observe([sys.executable, '-c', 'pass'], self.limits())
        self.assertEqual(unknown['status'], 'UNKNOWN_CLEANUP')
        self.assertFalse(unknown['scientific_cost_complete'])
        self.assertIsNone(unknown['scientific_cpu_seconds'])
        self.assertEqual(G.children(), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
