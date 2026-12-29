"""Post-evaluation provenance check: reproduce seen streams, never fit a model."""
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np
from models import gate_probabilities
from streams import data_identity, fresh_stream, horizon_view

BASE = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(memory, valid):
    return ((memory[0] & 65535) | ((memory[1] & 65535) << 16)
            | (int(valid[0]) << 32) | (int(valid[1]) << 33))


def main():
    started = time.perf_counter()
    plan = json.loads((BASE / 'PLAN.json').read_text())
    artifact_bytes = (BASE / 'TRAINED_MODEL.json').read_bytes()
    artifact = json.loads(artifact_bytes)
    seal = json.loads((BASE / 'TRAINING_SEAL.json').read_text())
    complete = json.loads((BASE / 'EVALUATION_COMPLETE.json').read_text())
    model_sha = digest(artifact_bytes)
    assert model_sha == seal['model_sha256'] == complete['model_sha256']
    layouts = []
    for profile in plan['tests']:
        name = profile['name']
        manifest = json.loads((BASE / 'replay' / (name + '.manifest.json')).read_text())
        assert manifest['model_sha256'] == model_sha
        full, target, kind, corrupted = fresh_stream(plan, profile)
        x, lengths, hidden, changes = horizon_view(full, kind, corrupted,
            profile['prefix_length'], max(profile['gaps']))
        assert data_identity(x, lengths, target) == manifest['input']
        probabilities, logits = gate_probabilities(x, artifact['gate'])
        gates = probabilities >= plan['training']['hard_gate_threshold']
        pieces = []
        for chunk in manifest['chunks']:
            raw = (BASE / chunk['path']).read_bytes()
            assert len(raw) == chunk['bytes'] and digest(raw) == chunk['sha256']
            pieces.append(raw)
        records = list(struct.iter_unpack('<QQQqQ', b''.join(pieces)))
        assert len(records) == manifest['records']
        carry, index, episodes, op_counts = 0, 0, [], [0, 0, 0]
        for row in manifest['selected_episode_indices']:
            start, prior_to_reset = index, carry
            assert records[index] == (carry, 2, 0, 0, 0)
            index += 1
            op_counts[2] += 1
            memory, valid, carry = [0, 0], [False, False], 0
            for t in range(x.shape[1]):
                prior = carry
                if gates[row, t]:
                    op = 1
                    address = int(np.argmax(x[row, t, 1:3]))
                    payload = int(round(float(x[row, t, 0]) * 4096))
                    memory[address], valid[address] = payload, True
                else:
                    op, address, payload = 0, 0, 0
                carry = packed(memory, valid)
                assert records[index] == (prior, op, address, payload, carry)
                index += 1
                op_counts[op] += 1
            query_address = int(np.argmax(x[row, -1, 1:3]))
            episodes.append(dict(base_episode=row, reset_record_index=start,
                first_event_record_index=start + 1, last_event_record_index=index - 1,
                record_end_exclusive=index, reset_prior_packed_state=prior_to_reset,
                initial_packed_state_after_reset=0, final_packed_state=carry,
                query_address=query_address, final_selected_payload_q12=memory[query_address],
                legitimate_target_q12=int(round(float(target[row]) * 4096))))
        assert index == len(records)
        layouts.append(dict(profile=name, record_format='<QQQqQ', record_bytes=40,
            records=len(records), initial_packed_state=0,
            operation_counts=dict(hold=op_counts[0], write=op_counts[1], reset=op_counts[2]),
            episodes=episodes, all_records_equal_original_stream_learned_decisions=True,
            mismatches=0, model_sha256=model_sha, input=manifest['input']))
    weight = np.asarray(artifact['gate']['weight'], dtype=np.float64)
    bias = float(artifact['gate']['bias'])
    epsilon = float(plan['input_contract']['code_jitter']) + 2**-24
    gamma8 = (8 * 2**-24) / (1 - 8 * 2**-24)
    intervals = {}
    for code in ['hold_code', 'write_code', 'query_code']:
        center = np.asarray(plan['input_contract'][code], dtype=np.float32).astype(np.float64)
        midpoint = float(center @ weight + bias)
        radius = epsilon * float(np.abs(weight).sum())
        bound = gamma8 * (float(np.sum(np.abs(weight) * (np.abs(center) + epsilon))) + abs(bias))
        intervals[code] = dict(affine_midpoint=midpoint, lower=midpoint-radius-bound,
            upper=midpoint+radius+bound, conservative_f32_basic_arithmetic_error=bound)
    report = dict(schema='hepta.memory-hold.posthoc-replay-provenance.v1',
        purpose='Reproduction of the already evaluated streams; not additional independent tests.',
        verifier_sha256=digest(Path(__file__).read_bytes()), model_sha256=model_sha,
        freeze_sha256=seal['freeze_sha256'], model_refitted=False,
        native_execution_claimed=False, profiles=layouts,
        total_records=sum(p['records'] for p in layouts), mismatches=0,
        clean_marker_affine_intervals=intervals,
        interval_limit='Conditional on declared coordinate/jitter support, finite learned weights and ordinary IEEE F32 basic arithmetic. This affine-logit bound is not a verified libm sigmoid implementation or event authentication certificate.',
        elapsed_seconds=time.perf_counter()-started, numpy=np.__version__)
    with (BASE/'replay/EPISODE_LAYOUT.json').open('x') as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(records=report['total_records'], mismatches=0,
        elapsed_seconds=report['elapsed_seconds'], clean_marker_affine_intervals=intervals), indent=2))


if __name__ == '__main__':
    main()
