"""Read-only observation can time out without replaying its scientific job."""
import hashlib
import json
import os
import signal
import subprocess
import time

import controller as original
import continue_after_waiter as previous

ROOT = original.ROOT


def run_and_observe(prefix, submitted):
    step = ROOT/'steps'/(prefix+'-run-observed')
    step.mkdir(mode=0o700, parents=True, exist_ok=False)
    assert not (ROOT/'steps'/(prefix+'-run')).exists()
    arguments = ['--provision-key', original.KEY, 'run', 'run', '--job-id', submitted['job_id']]
    original.document(step/'ADMITTED.json', {'arguments': arguments, 'run_dispatch_attempts': 1, 'automatic_run_retry': False})
    deadline = time.monotonic()+700
    with (step/'stdout.original').open('xb') as stdout, (step/'stderr.original').open('xb') as stderr:
        process = subprocess.Popen([original.VENv, '-B', str(original.LAUNCHER), 'tomas', *arguments],
            stdout=stdout, stderr=stderr, start_new_session=True)
        original.document(step/'HOST_WAITER.json', {'pid': process.pid, 'host_process_group': process.pid})
        terminal = None
        for index in range(32):
            remaining = deadline-time.monotonic()
            if remaining <= 0: break
            if index: time.sleep(min(10, remaining))
            remaining = deadline-time.monotonic()
            if remaining <= 0: break
            args = [original.VENv, '-B', str(original.LAUNCHER), 'tomas', '--provision-key', original.KEY,
                'run', 'status', '--job-id', submitted['job_id']]
            try:
                response = subprocess.run(args, capture_output=True, timeout=min(90, remaining))
            except subprocess.TimeoutExpired as error:
                original.publish(step/f'observe_{index:02}.stdout.original', error.stdout or b'')
                original.publish(step/f'observe_{index:02}.stderr.original', error.stderr or b'')
                original.document(step/f'observe_{index:02}.timeout.json', {'read_only_status_timed_out': True,
                    'remote_state_inferred': False, 'run_replay_forbidden': True})
                continue
            original.publish(step/f'observe_{index:02}.stdout.original', response.stdout)
            original.publish(step/f'observe_{index:02}.stderr.original', response.stderr)
            original.document(step/f'observe_{index:02}.exit.json', {'returncode': response.returncode})
            if response.returncode != 0: continue
            value = json.loads(response.stdout)
            if 'error' in value: continue
            if previous.stopped_identity(value, submitted): terminal = value; break
        if terminal is None:
            original.document(step/'REMOTE_STATE_UNRESOLVED.json', {'run_replay_forbidden': True, 'host_waiter_exit': process.poll()})
            raise RuntimeError('No immutable remote terminal proof within observation budget')
        original.document(step/'REMOTE_STOP_PROOF.json', terminal)
        terminated = process.poll() is None
        if terminated:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL); process.wait(timeout=10)
        else: process.wait()
        stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        original.document(step/'HOST_WAITER_FINISHED.json', {'returncode': process.returncode,
            'terminated_only_after_remote_stop_proof': terminated, 'remote_job_id': submitted['job_id'],
            'remote_payload_execution_started': terminal['cloud_receipt'].get('execution_started') is True})
    print(json.dumps({'batch': prefix, 'remote_state': terminal['state'], 'original_run_dispatches': 1}), flush=True)


def main():
    os.umask(0o077)
    os.environ['XDG_RUNTIME_DIR'] = '/run/user/1000'
    os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=/run/user/1000/bus'
    for name, expected in [('controller.py', '819a8de6bc8a04f0b6cca07bf2dc5b5e84c3b4e7f6d410fb6df56d09cee05130'),
                           ('continue_after_waiter.py', '37e60de39b92cef538d4ab8acc44acb108479e48753da7294500c432ac0d3445')]:
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected
    pins = json.loads((ROOT/'SOURCE_PINS.json').read_text())
    for name, pin in pins.items():
        raw = (ROOT/name).read_bytes()
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256']
    owner = json.loads((original.INPUT_ROOT/'SCIENCE_EXECUTION_OWNER.json').read_text())
    assert owner['owner'] == 'neuron_audit' and owner['venue'] == 'Colab/tomas/v2'
    assert owner['input_sha256'] == original.WHOLE_SHA and owner['seeds_sha256'] == original.SEEDS_SHA
    results = []
    for batch in range(4):
        folder = ROOT/'batches'/f'b{batch:02}'
        result = json.loads((folder/'COMPLETE_READBACK.json').read_text())
        assert result['batch'] == batch and result['worlds'] == 64
        assert hashlib.sha256((folder/'SCIENTIFIC_RAW.zip').read_bytes()).hexdigest() == result['raw_zip_sha256']
        results.append(result)
    submitted = json.loads((ROOT/'steps/b04-submit/stdout.original').read_text())
    assert submitted['job_id'] == '98f72b14-a09e-4f5d-8ccc-6a0ca7b9ef7f'
    terminal = json.loads((ROOT/'recovery/b04_status_after_timeout_v1/stdout.original').read_text())
    assert previous.stopped_identity(terminal, submitted)
    original.document(ROOT/'CONTINUATION_STARTED_v2.json', {'b04_original_job': submitted['job_id'],
        'b04_replay': False, 'new_allocation': False, 'remaining': [5, 6, 7]})
    results.append(previous.fetch(4, submitted))
    bootstrap = (ROOT/'batch_bootstrap_parts.py').read_text()
    for batch in (5, 6, 7):
        prefix = f'b{batch:02}'; path = ROOT/f'{prefix}.code.py'
        code = 'BATCH_INDEX='+str(batch)+'\n'+bootstrap
        compile(code, str(path), 'exec'); original.publish(path, code.encode())
        args = ['--provision-key', original.KEY, 'run', 'submit', '--key', f'{original.KEY}-{prefix}',
            '--code-file', str(path), '--wall-seconds', '600']
        for name in ['BATCH_TRANSPORT.json']+[f'part_{i:02}.bin' for i in range(8)]: args += ['--artifact', name]
        submitted = original.invoke(prefix+'-submit', args)
        assert submitted['state'] == 'queued' and submitted['submit_attempts'] == 0
        assert submitted['code_sha256'] == hashlib.sha256(code.encode()).hexdigest()
        run_and_observe(prefix, submitted)
        results.append(previous.fetch(batch, submitted))
    original.document(ROOT/'ALL_BATCHES_COMPLETE.json', {'status': 'ALL_512_FROZEN_WORLDS_FULL_RAW_READBACK',
        'venue': 'Colab/tomas/v2', 'input_sha256': original.WHOLE_SHA, 'batches': results,
        'b01_and_b04_recovered_without_replay': True})


if __name__ == '__main__':
    try: main()
    except BaseException as error:
        record = {'status': 'CONTINUATION_STOPPED_NO_AUTOMATIC_REPLAY', 'error_type': type(error).__name__, 'original_execution_preserved': True}
        if not (ROOT/'CONTINUATION_STOPPED_v2.json').exists(): original.document(ROOT/'CONTINUATION_STOPPED_v2.json', record)
        print(json.dumps(record), flush=True); raise SystemExit(2)
