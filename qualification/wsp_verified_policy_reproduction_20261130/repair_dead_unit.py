"""One prespecified bias repair, verified from stored F32 words and rolled back.

This public-case experiment is separate from the unchanged author replay.
It invokes no gradient, external LLM, author Python, Torch, or private model.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np
import reproduce as R


SHAPES = ((32, 10), (32, 32), (6, 32))
WORDS = 1606
TARGET = 1402
OFFSET = 4 * TARGET
OLD = struct.pack('<f', -2.0)
NEW = struct.pack('<f', -1.0)


def exact_row(layer, index, sparse, bias):
    row = layer['W'][index]
    if {i: float(x) for i, x in enumerate(row) if x != 0} != sparse or layer['b'][index] != bias:
        raise ValueError('the complete diagnosed coefficient row changed')


def prove_dead_unit(obj):
    """Check complete relevant rows, then the 550-point legal subcircuit domain."""
    first = obj['layers'][0]
    for row, feature, bias, coefficient in (
            (0, 8, 0, 1), (1, 8, -1, 1), (2, 8, -2, 1),
            (7, 9, -1, 1), (8, 9, -2, 1), (15, 1, -8, 1),
            (17, 1, -7, 1), (20, 3, 1, -1)):
        exact_row(first, row, {feature: coefficient}, bias)
    exact_row(obj['layers'][1], 26,
              {0: 1, 1: -2, 2: 1, 7: -1, 8: 1, 15: 1, 17: -1, 20: 1}, -2)
    if [row[26] for row in obj['layers'][2]['W']] != [0, 0, 10, 0, 0, 0]:
        raise ValueError('the complete outgoing column changed')
    counts = dict(subcircuit_cases=0, original_nonzero=0,
                  repaired_nonzero=0, negative_bias_control_nonzero=0)
    for x in range(5):
        for y in range(5):
            for fuel in range(11):
                for passenger in range(2):
                    triangle = max(x, 0) - 2*max(x-1, 0) + max(x-2, 0)
                    z = (triangle - max(y-1, 0) + max(y-2, 0)
                         + max(fuel-8, 0) - max(fuel-7, 0)
                         + max(1-passenger, 0) - 2)
                    expression = int(x == 1) - int(y >= 2) - int(fuel >= 8) - passenger - 1
                    predicate = int(x == 1 and y <= 1 and fuel <= 7 and passenger == 0)
                    if z != expression or max(z, 0) != 0 or max(z+1, 0) != predicate or max(z-1, 0) != 0:
                        raise ValueError('exact integer subcircuit proof failed')
                    counts['subcircuit_cases'] += 1
                    counts['original_nonzero'] += int(max(z, 0) != 0)
                    counts['repaired_nonzero'] += int(max(z+1, 0) != 0)
                    counts['negative_bias_control_nonzero'] += int(max(z-1, 0) != 0)
    return dict(**counts, original_unit_identically_zero=True,
                repaired_unit_exact_boolean=True, proof_only_negative_control_same_policy=True,
                negative_control_network_calls=0, irrelevant_features_excluded_by_zero_coefficients=True,
                gradient_observation='With upstream features fixed and zero ReLU derivative at zero, this dead unit has zero incoming data-loss gradients; no claim about all full-network optimizers.')


def flatten(obj):
    parts = []
    if len(obj['layers']) != len(SHAPES):
        raise ValueError('three layers')
    for layer, shape in zip(obj['layers'], SHAPES):
        w, b = np.asarray(layer['W'], dtype='<f4'), np.asarray(layer['b'], dtype='<f4')
        if w.shape != shape or b.shape != (shape[0],) or not np.isfinite(w).all() or not np.isfinite(b).all():
            raise ValueError('complete finite F32 weights')
        parts.extend((w.tobytes(), b.tobytes()))
    raw = b''.join(parts)
    if len(raw) != 4*WORDS:
        raise ValueError('whole F32 word count')
    return raw


def unflatten(raw):
    if len(raw) != 4*WORDS:
        raise ValueError('whole stored candidate length')
    values = np.frombuffer(raw, dtype='<f4')
    if not np.isfinite(values).all():
        raise ValueError('stored candidate is finite')
    cursor, layers = 0, []
    for rows, cols in SHAPES:
        w = values[cursor:cursor+rows*cols].reshape(rows, cols).tolist()
        cursor += rows*cols
        b = values[cursor:cursor+rows].tolist()
        cursor += rows
        layers.append(dict(W=w, b=b))
    if cursor != WORDS:
        raise ValueError('entire stored candidate consumed')
    return dict(layers=layers)


def edit(raw):
    if len(raw) != 4*WORDS or raw[OFFSET:OFFSET+4] != OLD:
        raise ValueError('fixed old word precondition')
    candidate = raw[:OFFSET] + NEW + raw[OFFSET+4:]
    changed = [i for i in range(WORDS) if raw[4*i:4*i+4] != candidate[4*i:4*i+4]]
    if changed != [TARGET]:
        raise ValueError('exactly one prespecified changed word')
    return candidate


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(raw); stream.flush(); os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise ValueError('whole committed file readback')


def restore_clone(path, original, candidate):
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW)
    try:
        with os.fdopen(fd, 'r+b', closefd=False) as stream:
            if stream.read() != candidate:
                raise ValueError('unknown active bytes cannot be overwritten')
            stream.seek(OFFSET); stream.write(OLD); stream.flush(); os.fsync(fd)
            stream.seek(0)
            if stream.read() != original:
                raise ValueError('entire 1606-word inverse verification')
    finally:
        os.close(fd)
    return dict(original_pin=R.pin(original), restored_pin=R.pin(path.read_bytes()),
                all_1606_words_identical=True, changed_word_indices=[TARGET])


def check_critical_baseline(graph):
    rows = [row for row in graph['graph'] if row['state'][0:4] == [0, 6, 1, 0]
            and row['state'][8:] == [1, 0]]
    if len(rows) != 16 or graph['probability'] != dict(numerator='0', denominator='1'):
        raise ValueError('complete frozen baseline critical states')
    for row in rows:
        if (row['selected'], row['executed'], row['denominator_power'], row['logits']) != ('WEST', 'WEST', 0, [0, 0, 0, 0, 0, 10]):
            raise ValueError('fixed baseline counterexample circuit')
    return dict(retained_baseline_critical_states=len(rows), baseline_network_calls_repeated=0,
                minimum_positive_bias_delta_for_this_critical_action_in_real_arithmetic=1,
                tie_break='NORTH index 2 wins the exact tie with WEST index 5',
                global_parameter_minimality_claimed=False)


def execute(root, protocol_path, output):
    work, error, rollback_error = R.Work(), None, None
    proof, critical, verified, inverse, original, candidate = None, None, None, None, None, None
    output.mkdir(parents=True, exist_ok=False)
    active = output/'active.f32le'
    try:
        protocol = json.loads(protocol_path.read_bytes())
        if protocol['status'] != 'FROZEN_SINGLE_BIAS_REPAIR' or protocol['edit'] != dict(layer=1, bias=26, old=-2, new=-1, flat_word=TARGET):
            raise ValueError('one frozen repair with no candidate search')
        if sys.version.split()[0] != '3.12.14' or np.__version__ != '2.3.5':
            raise ValueError('fixed numerical profile')
        if R.pin(Path(__file__).read_bytes()) != protocol['repair_source']:
            raise ValueError('complete frozen repair source')
        raws = {}
        for name, expected in protocol['inputs'].items():
            if Path(name).is_absolute() or '..' in Path(name).parts:
                raise ValueError('bounded relative input')
            raw = (root/name).read_bytes()
            if len(raw) > 1 << 20 or R.pin(raw) != expected:
                raise ValueError('complete pinned input '+name)
            raws[name] = raw
        obj = json.loads(raws[protocol['original_weights']])
        original = flatten(obj)
        proof = prove_dead_unit(obj)
        critical = check_critical_baseline(json.loads(raws[protocol['baseline_graph']]))
        candidate = edit(original)
        write_new(output/'candidate.f32le', candidate)
        write_new(output/'inverse.json', R.canonical(dict(flat_word=TARGET, byte_offset=OFFSET,
                  original_word_hex=OLD.hex(), edited_word_hex=NEW.hex(),
                  original_pin=R.pin(original), candidate_pin=R.pin(candidate)))+b'\n')
        write_new(active, candidate)
        # Reconstruct solely from all actual stored words. No in-memory edit is trusted.
        stored = active.read_bytes()
        if stored != candidate:
            raise ValueError('complete stored candidate')
        model = R.Model(raws['vendor/prism_files/transporter.prism'])
        if {n:model.domains[n] for n in ('x','y','fuel','passenger')} != dict(x=(0,4), y=(0,4), fuel=(0,10), passenger=(0,1)):
            raise ValueError('legal domain of the analytic subcircuit')
        network = R.Network(R.canonical(unflatten(stored)), model.domains)
        verified = R.check_policy(model, network, work)
        verified['network_immutable_during_verification'] = verified.pop('stored_network_unchanged')
        verified['stored_candidate_pin'] = R.pin(stored)
        write_new(output/'VERIFIED_GRAPH.json', R.canonical(verified)+b'\n')
        if verified['probability'] != dict(numerator='1', denominator='1'):
            raise ValueError('fixed single edit failed the complete original property')
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc))
    finally:
        if active.exists() and original is not None and candidate is not None:
            try:
                inverse = restore_clone(active, original, candidate)
                write_new(output/'ROLLBACK.json', R.canonical(inverse)+b'\n')
            except BaseException as exc:
                rollback_error = dict(type=type(exc).__name__, message=str(exc))
    report = dict(schema='hepta-public-one-bias-policy-repair-v1',
        status='COMPLETE' if error is None and rollback_error is None and inverse is not None else 'FAILED',
        error=error, rollback_error=rollback_error, analytic_proof=proof, critical_state_certificate=critical,
        verification=None if verified is None else {k:v for k,v in verified.items() if k!='graph'},
        rollback=inverse, work=work.counts, body_cpu_seconds=time.process_time()-work.cpu,
        body_wall_seconds=time.monotonic()-work.wall, protocol_pin=R.pin(protocol_path.read_bytes()),
        parameter_candidates=1 if candidate is not None else 0,
        parameter_words_changed=1 if candidate is not None else 0,
        inverse_even_after_success=True, original_author_file_modified=False,
        gradient_calls=0, external_LLM_calls=0, torch_invoked=False, storm_invoked=False,
        diagnosis='GPT assistant derived the single edit from the author weights and the retained complete counterexample graph before execution.',
        author_accuracy_reproduced=False, training_comparison_performed=False,
        hepta_model_gain_claimed=False, production_adoption=False)
    write_new(output/'RESULT.json', R.canonical(report)+b'\n')
    print(json.dumps(report, sort_keys=True))
    return int(report['status'] != 'COMPLETE')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('repair_dead_unit.py ROOT PROTOCOL OUTPUT')
    raise SystemExit(execute(*(Path(x) for x in sys.argv[1:])))
