"""Fixed paired complete-decoder experiment, not a network benchmark."""
import hashlib
import time
import packet
from trial_bindings import array_records


def benchmark(blobs, original, parent_id, expected_final, trace=None):
    if trace is None:
        trace = {}
    trace.update(status='running', calls={}, records=[], initial_validation={})
    timings = {'rank2': [], 'dense': []}
    digests = {k: hashlib.sha256(v).hexdigest() for k, v in blobs.items()}
    trace.update(full_packet_bytes={k: len(v) for k, v in blobs.items()}, packet_sha256=digests)
    validation = trace['initial_validation']
    final_records = array_records(expected_final)

    def invoke(key, mode, phase, pair=None, first=None):
        label = key+'_'+mode
        counter = trace['calls'].setdefault(label, {'attempted': 0, 'completed': 0})
        counter['attempted'] += 1
        item = {'kind': key, 'mode': mode, 'phase': phase, 'pair': pair,
            'first_in_pair': first, 'completed': False}
        trace['records'].append(item)
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            decoded = packet.decode_packet(blobs[key], original, parent_id, digests[key], mode=mode)
            counter['completed'] += 1
            item['completed'] = True
            return decoded
        except Exception as error:
            item['error_type'] = type(error).__name__
            trace['status'] = 'failed'
            raise
        finally:
            item.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)

    for key in ['rank2', 'dense']:
        decoded = invoke(key, 'vector', 'initial_validation')
        validation[key+'_vector'] = array_records(decoded) == final_records
    decoded = invoke('rank2', 'scalar', 'initial_validation')
    scalar = {k: trace['records'][-1][k] for k in ['wall_seconds', 'cpu_seconds']}
    validation['rank2_scalar'] = array_records(decoded) == final_records
    if not all(validation.values()):
        trace['status'] = 'failed'
        raise ValueError('independent receiver byte mismatch')
    for _ in range(2):
        for key in ['rank2', 'dense']:
            invoke(key, 'vector', 'warmup')
    for pair in range(32):
        order = ['rank2', 'dense'] if pair % 2 == 0 else ['dense', 'rank2']
        for key in order:
            invoke(key, 'vector', 'measured', pair, key == order[0])
            timings[key].append(trace['records'][-1])
    trace.update(status='complete', scalar_cost=scalar, measurements=timings,
        timing_scope='Decode, integrity, parent binding and output materialization; common parent loading and network excluded.')
    return trace
