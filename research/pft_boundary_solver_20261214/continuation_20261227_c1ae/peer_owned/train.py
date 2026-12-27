"""Central reference and peer-owned fixed-step training (separate processes)."""

import argparse
import json
from pathlib import Path
import resource
import signal
import socket
import struct
import sys
import time
import traceback

import numpy as np

from math_core import ALPHA, CHECKPOINTS, D, PARTS, R, STEPS
from math_core import environment, file_sha, local_gradient, save_json, sha
from wire import Channel, scalars


def array_bytes(value):
    return np.ascontiguousarray(value, dtype='<f8').tobytes()


def vector(payload):
    value = np.frombuffer(payload, dtype='<f8').copy()
    if value.shape != (R,) or not np.isfinite(value).all():
        raise ValueError('invalid normalization vector')
    return value


def append_trace(out, record):
    with (out / 'TRACE.jsonl').open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + '\n')
        stream.flush()


def checkpoint(out, step, matrix, metadata):
    name = f'checkpoint_B{step}.npy'
    temporary = out / (name + '.tmp')
    with temporary.open('wb') as stream:
        np.save(stream, matrix)
    temporary.replace(out / name)
    metadata['last_persisted_checkpoint'] = {'step': step, 'file': name, 'sha256': file_sha(out / name)}


def peer(block, connection, identity, run_id, out):
    started, cpu = time.perf_counter(), time.process_time()
    channel = Channel(connection, identity, run_id, out / 'WIRE.jsonl')
    matrix = np.zeros((PARTS[identity][1] - PARTS[identity][0], D))
    own_state = sha(array_bytes(matrix))
    remote_state = own_state
    trace, checkpoints = [], {'B0': matrix.copy()}
    pending = None
    metadata = {'completed': False, 'loop_completed': False, 'artifacts_saved': False,
                'last_verified_remote_commit_step': -1, 'phase': 'initialization', 'step': -1}
    try:
        metadata['environment'] = environment(1)
        checkpoint(out, 0, matrix, metadata)
        for step in range(STEPS + 1):
            tick = time.perf_counter()
            metadata.update(step=step, phase='MAX', local_state=own_state.hex(),
                            expected_remote_state=remote_state.hex(), pending_state=None, peer_pending_state=None)
            save_json(out / 'STATE.json', metadata)
            logits = block['base'] + block['phi'] @ matrix.T
            maximum = np.max(logits, axis=1)
            remote_max = vector(channel.exchange(1, step, own_state, remote_state, array_bytes(maximum)))
            maximum = np.maximum(maximum, remote_max)
            exponent = np.exp(logits - maximum[:, None])
            sums = exponent.sum(axis=1)
            metadata['phase'] = 'SUM'
            save_json(out / 'STATE.json', metadata)
            remote_sum = vector(channel.exchange(2, step, own_state, remote_state, array_bytes(sums)))
            if np.any(remote_sum < 0):
                raise ValueError('negative peer softmax partial sum')
            sums = sums + remote_sum if identity == 0 else remote_sum + sums
            if np.any(sums <= 0) or not np.isfinite(sums).all():
                raise ValueError('invalid complete softmax denominator')
            normalizer = sha(array_bytes(np.r_[maximum, sums]))
            gradient, term = local_gradient(block, matrix, exponent, sums)
            if identity == 0:
                term += float(block['weight_mass'] @ (maximum + np.log(sums)))
            norm2 = float(np.sum(gradient * gradient))
            scalars(struct.pack('<dd', term, norm2))
            record = {'step': step, 'input_state': own_state.hex(),
                      'remote_input_state': remote_state.hex(),
                      'gradient_sha256': sha(array_bytes(gradient)).hex(),
                      'normalizer_sha256': normalizer.hex()}
            if step == STEPS:
                metadata['phase'] = 'FINAL'
                save_json(out / 'STATE.json', metadata)
                reply = channel.exchange(5, step, own_state, remote_state,
                                         normalizer + struct.pack('<dd', term, norm2))
                if reply[:32] != normalizer:
                    raise ValueError('terminal normalization disagreement')
                other_term, other_norm2 = scalars(reply[32:])
            else:
                pending = matrix - ALPHA * gradient
                if not np.isfinite(pending).all():
                    raise ValueError('nonfinite pending coefficients')
                pending_state = sha(array_bytes(pending))
                metadata.update(phase='PREPARED', pending_state=pending_state.hex())
                save_json(out / 'STATE.json', metadata)
                reply = channel.exchange(3, step, own_state, remote_state,
                                         pending_state + normalizer + struct.pack('<dd', term, norm2))
                if reply[32:64] != normalizer:
                    raise ValueError('prepared normalization disagreement')
                other_pending = reply[:32]
                other_term, other_norm2 = scalars(reply[64:])
                ordered = pending_state + other_pending if identity == 0 else other_pending + pending_state
                manifest = sha(ordered)
                matrix, own_state = pending, pending_state
                metadata.update(phase='COMMITTED', local_state=own_state.hex(),
                                peer_pending_state=other_pending.hex(), commit_manifest=manifest.hex())
                save_json(out / 'STATE.json', metadata)
                reply = channel.exchange(4, step, own_state, other_pending, manifest)
                if reply != manifest:
                    raise ValueError('committed version manifest mismatch')
                remote_state = other_pending
                metadata.update(last_verified_remote_commit_step=step, expected_remote_state=remote_state.hex())
                record['output_state'] = own_state.hex()
                record['remote_output_state'] = remote_state.hex()
                if step + 1 in CHECKPOINTS:
                    checkpoints[f'B{step + 1}'] = matrix.copy()
                    checkpoint(out, step + 1, matrix, metadata)
            record.update(objective=term + other_term, gradient_l2=float(np.sqrt(norm2 + other_norm2)),
                          wall_seconds=time.perf_counter() - tick)
            trace.append(record)
            append_trace(out, record)
        metadata.update(loop_completed=True, updates=STEPS, gradient_evaluations=STEPS + 1,
                        final_state=own_state.hex(), final_peer_state=remote_state.hex())
        np.savez(out / 'checkpoints.npz', **checkpoints)
        np.save(out / 'final_gradient.npy', gradient)
        metadata['artifacts_saved'] = True
    finally:
        np.save(out / 'last_state.npy', matrix)
        if pending is not None and not metadata['loop_completed']:
            np.save(out / 'pending_on_failure.npy', pending)
        save_json(out / 'TRACE.json', trace)
        save_json(out / 'WIRE.json', channel.events)
        metadata.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu,
                        process_user_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                        process_system_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                        sent_bytes=channel.sent, received_bytes=channel.received,
                        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        frames_sent=sum(e['direction'] == 'send' and e['completed'] for e in channel.events),
                        completed=metadata['loop_completed'] and metadata['artifacts_saved'],
                        persistence='Flushed journals and periodic atomic checkpoints; no power-loss or SIGKILL recovery guarantee.')
        save_json(out / 'STATE.json', metadata)
        save_json(out / 'SUMMARY.json', metadata)
        connection.close()


def central(blocks, out):
    started, cpu = time.perf_counter(), time.process_time()
    metadata = {'completed': False, 'loop_completed': False, 'artifacts_saved': False, 'step': -1}
    matrices = [np.zeros((hi - lo, D)) for lo, hi in PARTS]
    checkpoints = {'B0': np.concatenate(matrices)}
    trace = []
    try:
        metadata['environment'] = environment(2)
        checkpoint(out, 0, np.concatenate(matrices), metadata)
        for step in range(STEPS + 1):
            tick = time.perf_counter()
            metadata['step'] = step
            record = {'step': step, 'input_states': [sha(array_bytes(m)).hex() for m in matrices]}
            logits = [b['base'] + b['phi'] @ m.T for b, m in zip(blocks, matrices)]
            maximum = np.maximum(logits[0].max(axis=1), logits[1].max(axis=1))
            exponents = [np.exp(z - maximum[:, None]) for z in logits]
            sums = exponents[0].sum(axis=1) + exponents[1].sum(axis=1)
            if np.any(sums <= 0) or not np.isfinite(sums).all():
                raise ValueError('invalid central normalization')
            gradients, terms = zip(*(local_gradient(b, m, e, sums) for b, m, e in zip(blocks, matrices, exponents)))
            objective = sum(terms) + float(blocks[0]['weight_mass'] @ (maximum + np.log(sums)))
            norm2 = float(sum(np.sum(g * g) for g in gradients))
            scalars(struct.pack('<dd', objective, norm2))
            record.update(objective=objective, gradient_l2=float(np.sqrt(norm2)),
                          gradient_sha256=[sha(array_bytes(g)).hex() for g in gradients],
                          normalizer_sha256=sha(array_bytes(np.r_[maximum, sums])).hex())
            if step < STEPS:
                matrices = [m - ALPHA * g for m, g in zip(matrices, gradients)]
                if not all(np.isfinite(m).all() for m in matrices):
                    raise ValueError('nonfinite central update')
                record['output_states'] = [sha(array_bytes(m)).hex() for m in matrices]
                if step + 1 in CHECKPOINTS:
                    checkpoints[f'B{step + 1}'] = np.concatenate(matrices)
                    checkpoint(out, step + 1, checkpoints[f'B{step + 1}'], metadata)
            record['wall_seconds'] = time.perf_counter() - tick
            trace.append(record)
            append_trace(out, record)
            save_json(out / 'STATE.json', metadata)
        metadata.update(loop_completed=True, updates=STEPS, gradient_evaluations=STEPS + 1)
        np.savez(out / 'checkpoints.npz', **checkpoints)
        np.save(out / 'final_gradient.npy', np.concatenate(gradients))
        metadata['artifacts_saved'] = True
    finally:
        np.save(out / 'last_state.npy', np.concatenate(matrices))
        save_json(out / 'TRACE.json', trace)
        metadata.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu,
                        process_user_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                        process_system_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        completed=metadata['loop_completed'] and metadata['artifacts_saved'])
        save_json(out / 'STATE.json', metadata)
        save_json(out / 'SUMMARY.json', metadata)


def main():
    def interrupted(signum, frame):
        raise InterruptedError('supervisor requested graceful shutdown: ' + str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('central', 'peer'), required=True)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--peer', type=int, choices=(0, 1))
    parser.add_argument('--fd', type=int)
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    try:
        manifest = json.loads((args.stage / 'MANIFEST.json').read_text())
        if manifest['run_id'] != args.run_id:
            raise ValueError('staged run identity mismatch')
        ids = (0, 1) if args.mode == 'central' else (args.peer,)
        blocks = []
        for i in ids:
            path = args.stage / f'block_{i}.npz'
            identity = manifest['files'][path.name]
            if path.stat().st_size != identity['bytes'] or file_sha(path) != identity['sha256']:
                raise ValueError('owned input block changed after source freeze')
            with np.load(path, allow_pickle=False) as archive:
                blocks.append({key: archive[key] for key in archive.files})
        if args.mode == 'central':
            central(blocks, args.out)
        else:
            peer(blocks[0], socket.socket(fileno=args.fd), args.peer, bytes.fromhex(args.run_id), args.out)
    except Exception:
        (args.out / 'FAILURE.txt').write_text(traceback.format_exc())
        raise


if __name__ == '__main__':
    main()
