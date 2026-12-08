"""HCSN conditional compiler adapter for the existing PFT handoff wire format.

This qualification module creates no signed admission, publication, selection,
or activation. Its gate recomputes science before checking the retained wire
record; the Rust handoff itself checks identities, not scientific truth.
"""

import hashlib
import importlib.util
from pathlib import Path
import json
import math
import struct

import numpy as np
from metric_certificate import certificate, MetricRejected

MAGIC = b'hepta.pft.boundary-handoff.v1\0'
MODEL_MAGIC = b'HCSNQ001'
FORMAT_PATH = Path(__file__).resolve().parent.parent / 'hcsn_qvi_native/model_format.py'
_format_spec = importlib.util.spec_from_file_location('_pft_hcsnq001_format', FORMAT_PATH)
_model_format = importlib.util.module_from_spec(_format_spec)
_format_spec.loader.exec_module(_model_format)
SHAPES = {'input': (4, 5), 'bias': (8,), 'raw_gains': (8, 2), 'links': (24,),
          'initial_boundary': (8,), 'readout': (8, 10), 'offset': (10,)}
DIGESTS = ('operation_id_digest', 'request_digest', 'training_code_digest',
           'runtime_tuple_digest', 'graph_digest', 'variable_metric_digest',
           'residual_metric_digest', 'variable_layout_digest', 'batch_measure_digest',
           'base_checkpoint_digest', 'dataset_digest', 'boundary_digest',
           'candidate_digest', 'solver_trace_digest', 'linear_check_digest',
           'forward_check_digest', 'receipt_digest')
COUNTS = ('target_generation', 'outer_step_budget', 'logical_owners', 'trainable_parameters',
          'accepted_outer_steps', 'attempted_linear_solves', 'participating_owners',
          'accounted_parameters')
EVIDENCE = {'solver_trace_digest': 'solver_record', 'linear_check_digest': 'linear_check',
            'forward_check_digest': 'forward_check', 'receipt_digest': 'worker_receipt'}


class Rejected(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    # Exact main Digest32::of_bytes: sha2::Sha256::digest, digest.rs at 494689d.
    return hashlib.sha256(value).hexdigest()


def pin(value):
    return digest(canonical(value))


def layout():
    offset = 0
    arrays = []
    for name, shape in SHAPES.items():
        count = math.prod(shape)
        arrays.append({'name': name, 'shape': list(shape), 'offset': offset, 'count': count})
        offset += count
    owners = []
    for cell in range(8):
        indices = [20 + cell, 28 + 2 * cell, 29 + 2 * cell, 44 + cell, 68 + cell]
        indices += list(range(5 * cell, 5 * cell + 5)) if cell < 4 else list(range(52 + 4 * (cell - 4), 56 + 4 * (cell - 4)))
        owners.append({'owner': cell, 'role': f'cell_{cell}_controller_and_initial_boundary',
                       'indices': sorted(indices)})
    owners.append({'owner': 8, 'role': 'readout', 'indices': list(range(76, 166))})
    assert sorted(i for row in owners for i in row['indices']) == list(range(166))
    return {'schema': 'hcsn.qvi.parameter-layout.v1', 'encoding': 'float64-little-endian',
            'arrays': arrays, 'owners': owners, 'parameters': offset,
            'fit_coordinates': {'raw_gains': 'strict-positive softplus; decode by inverse-softplus',
                                'initial_boundary': 'physical boundary; decode by inverse-sigmoid',
                                'other_arrays': 'identity'}}


def parameters(mapping):
    if set(mapping) != set(SHAPES):
        raise Rejected('parameter_names')
    result = {}
    for name, shape in SHAPES.items():
        array = np.asarray(mapping[name], dtype='<f8')
        if array.shape != shape or not np.isfinite(array).all():
            raise Rejected('parameter_shape_or_finite:' + name)
        result[name] = array.copy()
    if np.any(np.logaddexp(0., result['raw_gains']) <= 0):
        raise Rejected('nonpositive_represented_gain')
    return result


def encode_model(mapping):
    values = parameters(mapping)
    try:
        return _model_format.encode(values)
    except ValueError as error:
        raise Rejected('model_typed_format:' + str(error)) from error


def decode_model(payload):
    try:
        return parameters(_model_format.decode(payload))
    except ValueError as error:
        raise Rejected('model_length_or_magic') from error


def encode_handoff(record):
    if record['terminal'] not in (0, 1, 2):
        raise Rejected('terminal')
    try:
        hashes = [bytes.fromhex(record[name]) for name in DIGESTS]
        if any(len(value) != 32 for value in hashes):
            raise ValueError('digest length')
        return MAGIC + bytes([record['terminal']]) + b''.join(hashes) + struct.pack('>8Q', *(record[name] for name in COUNTS))
    except (ValueError, struct.error, KeyError) as error:
        raise Rejected('wire_fields') from error


def decode_handoff(payload):
    if not payload.startswith(MAGIC) or len(payload) != len(MAGIC) + 1 + 17 * 32 + 8 * 8:
        raise Rejected('handoff_length_or_magic')
    terminal = payload[len(MAGIC)]
    if terminal not in (0, 1, 2):
        raise Rejected('terminal')
    position = len(MAGIC) + 1
    record = {name: payload[position + 32 * i:position + 32 * (i + 1)].hex() for i, name in enumerate(DIGESTS)}
    record.update(zip(COUNTS, struct.unpack('>8Q', payload[-64:])))
    record['terminal'] = terminal
    if record['target_generation'] == 0 or record['logical_owners'] > 0xffffffff or record['participating_owners'] > 0xffffffff:
        raise Rejected('handoff_count_range')
    return record


def science_checks(compiler, candidate, train, retained, base, policy):
    """Compute residuals from candidate values, not compiler success flags."""
    if not retained:
        raise Rejected('missing_retention_contexts')
    for row in retained.values():
        inputs, boundaries, logits = row['inputs'], row['target_boundaries'], row['target_logits']
        if inputs.ndim != 3 or inputs.shape[-1] != 5 or min(inputs.shape[:2]) < 1 or boundaries.shape != (len(inputs), inputs.shape[1] + 1, 8) or logits.shape != (len(inputs), 10) or not all(np.isfinite(a).all() for a in (inputs, boundaries, logits)):
            raise Rejected('retention_shape_or_finite')
    values = parameters(candidate)
    reconstructed = compiler.reconstruct(train['inputs'], train['boundaries'], train['target_logits'])
    x, obs = reconstructed['inputs'], reconstructed['observations']
    normalized = reconstructed['normalized_boundaries'][:, :-1]
    gains = np.logaddexp(0., values['raw_gains'])
    checks = []
    initial = compiler.oracle.LOW + compiler.oracle.SPAN * compiler.oracle._sigmoid(values['initial_boundary'])
    ones = np.ones(x.shape[:2] + (1,))
    for cell in range(8):
        own = obs[:, :, cell]
        if cell < 4:
            design = np.concatenate((x, ones, -own[:, :, :1], own[:, :, 1:], normalized[:, :, cell:cell + 1]), -1)
            coefficients = np.r_[values['input'][cell], values['bias'][cell], gains[cell], values['links'][cell]]
        else:
            design = np.concatenate((ones, -own[:, :, :1], own[:, :, 1:], normalized[:, :, cell:cell + 1], normalized[:, :, :4]), -1)
            coefficients = np.r_[values['bias'][cell], gains[cell], values['links'][cell], values['links'][8 + 4 * (cell - 4):12 + 4 * (cell - 4)]]
        design = design.reshape(-1, design.shape[-1])
        target = reconstructed['drive'][:, :, cell].ravel()
        singular = np.linalg.svd(design, compute_uv=False)
        residual = float(abs(design @ coefficients - target).max())
        tolerance = policy['linear_absolute'] + policy['linear_relative'] * float(abs(target).max())
        rank = int(np.sum(singular > singular[0] * policy['rank_relative']))
        augmented = np.zeros((len(design) + 1, len(coefficients) + 1))
        augmented[:-1, :-1] = design
        augmented[-1, -1] = 1.
        try:
            metric = certificate(augmented, np.r_[target, train['boundaries'][0, 0, cell]],
                                 np.r_[coefficients, initial[cell]], policy)
        except MetricRejected as error:
            raise Rejected(str(error)) from error
        checks.append({'owner': cell, 'rows': len(design), 'columns': len(coefficients), 'rank': rank,
                       'residual': residual, 'tolerance': tolerance, 'minimum_gain': float(gains[cell].min()),
                       'includes_initial_boundary_parameter': True, 'metric_certificate': metric})
        if rank != design.shape[1] or residual > tolerance:
            raise Rejected('controller_linear_residual_or_rank')
    features = np.column_stack((reconstructed['features'], np.ones(len(x))))
    head = np.vstack((values['readout'], values['offset']))
    residual = float(abs(features @ head - train['target_logits']).max())
    singular = np.linalg.svd(features, compute_uv=False)
    rank = int(np.sum(singular > singular[0] * policy['rank_relative']))
    tolerance = policy['linear_absolute'] + policy['linear_relative'] * float(abs(train['target_logits']).max())
    if rank != 9 or residual > tolerance:
        raise Rejected('readout_linear_residual_or_rank')
    try:
        head_metric = certificate(features, train['target_logits'], head, policy)
    except MetricRejected as error:
        raise Rejected(str(error)) from error
    checks.append({'owner': 8, 'rows': len(features), 'columns': 9, 'outputs': 10,
                   'rank': rank, 'residual': residual, 'tolerance': tolerance, 'metric_certificate': head_metric})
    initial = compiler.oracle.LOW + compiler.oracle.SPAN * compiler.oracle._sigmoid(values['initial_boundary'])
    initial_error = float(abs(initial - train['boundaries'][:, 0]).max())
    if initial_error > policy['boundary']:
        raise Rejected('initial_boundary')
    forward = []
    contexts = [('training', train['inputs'], train['boundaries'], train['target_logits'])]
    contexts += [(name, row['inputs'], row['target_boundaries'], row['target_logits']) for name, row in retained.items()]
    for name, inputs, targets, logits in contexts:
        actual, boundaries, laws = compiler.trajectory_from_replay(values, inputs)
        row = {'context': name, 'sequences': len(inputs), 'steps': inputs.shape[1],
               'boundary_residual': float(abs(boundaries - targets).max()),
               'logit_residual': float(abs(actual['logits'] - logits).max()),
               'mass_residual': float(abs(laws.sum(-1) - 1).max()),
               'minimum_probability': float(laws.min())}
        if name != 'training':
            prior, prior_b, _ = compiler.trajectory_from_replay(base, inputs)
            row['base_logit_target_residual'] = float(abs(prior['logits'] - logits).max())
            row['candidate_base_logit_residual'] = float(abs(actual['logits'] - prior['logits']).max())
            row['candidate_base_boundary_residual'] = float(abs(boundaries - prior_b).max())
        if any(not math.isfinite(v) for k, v in row.items() if isinstance(v, float)):
            raise Rejected('nonfinite_forward')
        if row['boundary_residual'] > policy['boundary'] or row['logit_residual'] > policy['logits'] or row['mass_residual'] > policy['mass'] or row['minimum_probability'] < -2e-14:
            raise Rejected('forward_or_retention_residual')
        if name != 'training' and (row['base_logit_target_residual'] > policy['logits'] or row['candidate_base_logit_residual'] > policy['logits'] or row['candidate_base_boundary_residual'] > policy['boundary']):
            raise Rejected('base_retention_residual')
        forward.append(row)
    return {'systems': checks, 'initial_boundary_residual': initial_error}, {'contexts': forward}


def prepare_record(expected, payload, evidence):
    record = dict(expected, terminal=0, candidate_digest=digest(payload), accepted_outer_steps=1,
                  attempted_linear_solves=9, participating_owners=9, accounted_parameters=166)
    record.update({key: digest(evidence[name]) for key, name in EVIDENCE.items()})
    return record


def manifest_projection(expected, record, handoff, payload):
    lineage = [expected[key] for key in ('request_digest', 'graph_digest', 'variable_metric_digest',
               'residual_metric_digest', 'variable_layout_digest', 'batch_measure_digest',
               'base_checkpoint_digest', 'boundary_digest')]
    lineage += [record[key] for key in EVIDENCE] + [digest(handoff)]
    return {'kind': 'Model', 'provenance_mode': 'DatasetDerived', 'generation': expected['target_generation'],
            'bytes_digest': digest(payload), 'encoded_size_bytes': len(payload),
            'training_code_digest': expected['training_code_digest'], 'runtime_tuple_digest': expected['runtime_tuple_digest'],
            'source_dataset_digests': [expected['dataset_digest']], 'lineage_digests': lineage,
            **_model_format.profile_digests()}


def gate(expected, handoff, evidence, payload, manifest, recompute):
    """Identity checks mirror main's PFT gate; actual science is also replayed."""
    record = decode_handoff(handoff)
    if expected['runtime_tuple_digest'] != _model_format.profile_digests()['runtime_tuple_digest']:
        raise Rejected('model_runtime_profile')
    if any(record.get(key) != value for key, value in expected.items()):
        raise Rejected('expected_binding')
    if any(value == '0' * 64 for key, value in expected.items() if key.endswith('_digest')):
        raise Rejected('zero_binding_digest')
    if not 2 <= expected['logical_owners'] <= 16 or expected['trainable_parameters'] != 166 or expected['outer_step_budget'] <= 0 or expected['target_generation'] <= 0:
        raise Rejected('invalid_binding_counts')
    if record['terminal'] != 0 or not record['accepted_outer_steps'] <= record['attempted_linear_solves'] <= expected['outer_step_budget'] or record['participating_owners'] != expected['logical_owners'] or record['accounted_parameters'] != 166:
        raise Rejected('incomplete_solve')
    for key, name in EVIDENCE.items():
        data = evidence[name]
        if not 0 < len(data) <= 1024 * 1024 or digest(data) != record[key]:
            raise Rejected('evidence_identity')
    if not payload or len(payload) > 64 * 1024 * 1024 or digest(payload) != record['candidate_digest']:
        raise Rejected('candidate_identity')
    wanted = manifest_projection(expected, record, handoff, payload)
    if manifest != wanted:
        raise Rejected('manifest_projection')
    receipt = json.loads(evidence['worker_receipt'])
    required = {'source_read', 'compile', 'independent_scientific_checks', 'evidence_build'}
    costs = receipt.get('measured_seconds', {})
    if not required.issubset(costs) or not all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in costs.values()) or receipt.get('scope') != 'measured-current-worker-scientific-pipeline':
        raise Rejected('cost_evidence')
    linear, forward = recompute(decode_model(payload))
    if canonical(linear) != evidence['linear_check'] or canonical(forward) != evidence['forward_check']:
        raise Rejected('scientific_record_mismatch')
    return {'accepted': True, 'parameters': 166, 'logical_owners': 9,
            'scientific_recomputation': True, 'wire_bytes': len(handoff),
            'owner_publication_executed': False, 'activation_executed': False}
