# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Complete pinned E6 -> target012 model binding for the F64 storage mechanism.

The HIA page produces 147 whole binary64 words. The host checks those words,
every protected network word and the complete canonical model body before it
retains the exact already-frozen gzip object. Gzip reserialization is not used
for either the candidate or inverse. No Actor or evaluator is imported here.
"""
import copy
import gzip
import hashlib
import io
import json
import math
import struct

from owner_metadata_v2 import OwnerRejected, wire
from f64_norm_v1 import WORDS, RADIUS_SQUARED_EXACT, admit_radius
from word_patch import finite
from target012_input_pins_v1 import INPUT_PINS

SCHEMA = 'hepta.wsp.target012-original-f64-snapshot.v1'
PARENT = 'retained/materials/confirmation_models/e6.json.gz'
CANDIDATE = 'inputs/TARGET012_ORIGINAL.json.gz'
PARENT_THETA = 'inputs/PARENT_THETA147.f64le'
CANDIDATE_THETA = 'inputs/TARGET012_THETA147.f64le'
CANDIDATE_NETWORK = 'inputs/TARGET012_NETWORK_ORIGINAL.f64le'
PATCH = 'inputs/PARAMETER_PATCH_AND_ROLLBACK.json'
QP = 'inputs/QP_PROTOCOL_V3.json'
LAYOUT = (('w1', (48, 85)), ('b1', (48,)), ('w2', (4, 48)), ('b2', (4,)))
TOP_FIELDS = {'bank_semantics', 'confusion', 'coordinates', 'core', 'family', 'fit',
              'head_dimensions', 'n_grid', 'network', 'nominal_raw', 'parameter_count',
              'public_dimensions', 'schema', 'target'}
SCOPE_FIELDS = {'schema', 'dtype', 'tensor_name', 'shape', 'network_words', 'edited_words',
                'parent_sha256', 'candidate_sha256', 'parent_theta_sha256', 'candidate_theta_sha256',
                'candidate_network_sha256', 'input_manifest_sha256', 'write_set_sha256',
                'producer_evidence_sha256', 'radius_squared_exact', 'norm_center_sha256',
                'storage_policy', 'stage_request_key', 'inverse_request_key'}


def require(ok, code, message):
    if not ok:
        raise OwnerRejected(code, message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON field')
        obj[key] = value
    return obj


def forbidden_constant(_value):
    raise ValueError('nonfinite JSON constant')


def decoded(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=forbidden_constant)


def canonical(body):
    return (json.dumps(body, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def model(raw):
    require(type(raw) is bytes and len(raw) <= 4 << 20, 'E_WSP_F64_MODEL', 'bounded original gzip bytes required')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as source:
        plain = source.read((4 << 20) + 1)
    require(len(plain) <= 4 << 20, 'E_WSP_F64_MODEL', 'uncompressed model exceeds bound')
    body = decoded(plain)
    require(type(body) is dict and set(body) == TOP_FIELDS and body['schema'] == 'joint-policy-v1'
            and body['parameter_count'] == 4332, 'E_WSP_F64_MODEL', 'fixed complete joint-policy schema required')
    network_bytes(body)
    return body


def number_word(value):
    require(type(value) in (int, float) and math.isfinite(value), 'E_WSP_F64_FINITE', 'finite binary64 model number required')
    raw = struct.pack('<d', value)
    require(finite(int.from_bytes(raw, 'little')), 'E_WSP_F64_FINITE', 'complete binary64 exponent required')
    return raw


def network_bytes(body):
    net = body.get('network')
    require(type(net) is dict and set(net) == {name for name, _ in LAYOUT}, 'E_WSP_F64_SHAPE', 'exact four network fields required')
    output = []
    for name, shape in LAYOUT:
        values = net[name]
        require(type(values) is list and len(values) == shape[0], 'E_WSP_F64_SHAPE', 'exact original field extent required')
        if len(shape) == 2:
            require(all(type(row) is list and len(row) == shape[1] for row in values), 'E_WSP_F64_SHAPE', 'exact original row extent required')
            values = [x for row in values for x in row]
        output.extend(number_word(x) for x in values)
    raw = b''.join(output)
    require(len(raw) == 4324 * 8, 'E_WSP_F64_SHAPE', 'complete original network extent required')
    return raw


def q_slots():
    # The scientific theta is row-major (3,49), with each row's bias last.
    return [(block, row, column) for row in range(3)
            for block, column in [('w2', column) for column in range(48)] + [('b2', None)]]


def q_bytes(body):
    net = body['network']
    return b''.join(number_word(net[block][row][column] if block == 'w2' else net[block][row])
                    for block, row, column in q_slots())


def replace_q(body, words):
    require(type(words) is bytes and len(words) == WORDS * 8, 'E_WSP_F64_SHAPE', 'whole147 binary64 output required')
    result = copy.deepcopy(body)
    for (block, row, column), (bits,) in zip(q_slots(), struct.iter_unpack('<Q', words)):
        require(finite(bits), 'E_WSP_F64_FINITE', 'finite whole output word required')
        value = struct.unpack('<d', bits.to_bytes(8, 'little'))[0]
        if block == 'w2':
            result['network'][block][row][column] = value
        else:
            result['network'][block][row] = value
    return result


def protected_bytes(body):
    result = copy.deepcopy(body)
    for index, (block, row, column) in enumerate(q_slots()):
        marker = {'frozen-q147-slot': index}
        if block == 'w2':
            result['network'][block][row][column] = marker
        else:
            result['network'][block][row] = marker
    return canonical(result)


class PinnedTarget012:
    """Same-process pinned-source binder; not a hostile-Python sandbox boundary."""
    def __init__(self, raw_inputs):
        require(type(raw_inputs) is dict and set(raw_inputs) == set(INPUT_PINS),
                'E_WSP_F64_INPUTS', 'complete fixed input/source/evidence closure required')
        for name, expected in INPUT_PINS.items():
            raw = raw_inputs[name]
            require(type(raw) is bytes and len(raw) == expected['bytes'] and digest(raw) == expected['sha256'],
                    'E_WSP_F64_INPUTS', 'original input bytes differ: ' + name)
        self._inputs = dict(raw_inputs)
        self.input_manifest_sha256 = digest(wire(INPUT_PINS))
        parent, candidate = model(self._inputs[PARENT]), model(self._inputs[CANDIDATE])
        require(q_bytes(parent) == self._inputs[PARENT_THETA]
                and q_bytes(candidate) == self._inputs[CANDIDATE_THETA]
                and network_bytes(candidate) == self._inputs[CANDIDATE_NETWORK],
                'E_WSP_F64_WORD_BINDING', 'actual full models and saved parameter words differ')
        require(protected_bytes(parent) == protected_bytes(candidate),
                'E_WSP_F64_PROTECTED', 'protected body, belief or analytic metadata differs')
        patch = decoded(self._inputs[PATCH])
        slots = q_slots()
        coordinates = patch['coordinates']
        records = {(x['block'], x['row'], x['column']): x for x in coordinates}
        require(len(records) == len(coordinates) == len(slots) == WORDS and set(records) == set(slots)
                and patch['parent_checkpoint_sha256'] == INPUT_PINS[PARENT]['sha256']
                and patch['selected_checkpoint_sha256'] == INPUT_PINS[CANDIDATE]['sha256'],
                'E_WSP_F64_PATCH', 'original complete coordinate patch is required')
        before = list(struct.unpack('<147Q', self._inputs[PARENT_THETA]))
        after = list(struct.unpack('<147Q', self._inputs[CANDIDATE_THETA]))
        self._edits = []
        for i, slot in enumerate(slots):
            record = records[slot]
            require(record['before_f64le'] == before[i].to_bytes(8, 'little').hex()
                    and record['after_f64le'] == after[i].to_bytes(8, 'little').hex()
                    and record['changed'] is True and before[i] != after[i],
                    'E_WSP_F64_PATCH', 'original whole-word patch differs')
            self._edits.append([i, before[i], after[i]])
        qp = decoded(self._inputs[QP])
        require(qp['radius_squared_exact'] == RADIUS_SQUARED_EXACT
                and qp['parent_theta']['sha256'] == INPUT_PINS[PARENT_THETA]['sha256']
                and qp['production_adoption'] is False,
                'E_WSP_F64_CENTER', 'original E6 center/radius and nonproduction scope required')
        precision = decoded(self._inputs['evidence/PRECISION_RESULT.json'])
        config = decoded(self._inputs['evidence/PRECISION_CONFIGURATION.json'])
        require(precision['completed'] is True and precision['baseline_replay_passed'] is True
                and precision['all_observed_input_versions_unchanged'] is True
                and precision['configuration_sha256'] == INPUT_PINS['evidence/PRECISION_CONFIGURATION.json']['sha256']
                and precision['checkpoints']['target012_original_f64']['model']['sha256'] == INPUT_PINS[CANDIDATE]['sha256']
                and config['source']['sha256'] == INPUT_PINS['evidence/precision_diagnostic_v1.py']['sha256']
                and config['protocol']['source_commit'] == '781e41f8f1dcfaf425004649ea9c114b1a8fdeca',
                'E_WSP_F64_PRODUCER', 'archived exact producer/result binding differs')
        self.producer_evidence = {
            'schema': 'hepta.wsp.target012-archived-producer-binding.v1',
            'input_manifest_sha256': self.input_manifest_sha256,
            'selected_model_sha256': INPUT_PINS[CANDIDATE]['sha256'],
            'selected_network_sha256': INPUT_PINS[CANDIDATE_NETWORK]['sha256'],
            'precision_result_sha256': INPUT_PINS['evidence/PRECISION_RESULT.json']['sha256'],
            'precision_source_sha256': INPUT_PINS['evidence/precision_diagnostic_v1.py']['sha256'],
            'original_source_identity_sha256': INPUT_PINS['retained/materials/source_closure/SOURCE_IDENTITY.json']['sha256'],
            'materials_manifest_sha256': INPUT_PINS['retained/materials/MATERIALS_MANIFEST.json']['sha256'],
            'runtime_version_observation': config['runtime'],
            'archived_Actor_replay_completed': True,
            'fresh_Actor_invocations': 0,
            'fresh_runtime_equivalence_attested': False,
            'model_quality_admitted': False,
            'production_applied': False,
        }

    def inputs(self):
        return dict(self._inputs)

    def edits(self, *, inverse=False):
        return [[i, new, old] if inverse else [i, old, new] for i, old, new in self._edits]

    def scope(self, stage_request_key, inverse_request_key):
        for key in (stage_request_key, inverse_request_key):
            require(type(key) is str and len(key) == 64 and all(x in '0123456789abcdef' for x in key),
                    'E_WSP_F64_SCOPE', 'frozen unique request identities required')
        require(stage_request_key != inverse_request_key, 'E_WSP_F64_SCOPE', 'forward and inverse keys differ')
        return {'schema': SCHEMA, 'dtype': 'f64le', 'tensor_name': 'joint-policy-v1.network.Q147',
                'shape': [3, 49], 'network_words': 4324, 'edited_words': WORDS,
                'parent_sha256': INPUT_PINS[PARENT]['sha256'],
                'candidate_sha256': INPUT_PINS[CANDIDATE]['sha256'],
                'parent_theta_sha256': INPUT_PINS[PARENT_THETA]['sha256'],
                'candidate_theta_sha256': INPUT_PINS[CANDIDATE_THETA]['sha256'],
                'candidate_network_sha256': INPUT_PINS[CANDIDATE_NETWORK]['sha256'],
                'input_manifest_sha256': self.input_manifest_sha256,
                'write_set_sha256': digest(wire(self._edits)),
                'producer_evidence_sha256': digest(wire(self.producer_evidence)),
                'radius_squared_exact': RADIUS_SQUARED_EXACT,
                'norm_center_sha256': INPUT_PINS[PARENT_THETA]['sha256'],
                'storage_policy': 'whole-binary64-words-original-E6-Q147-radius',
                'stage_request_key': stage_request_key, 'inverse_request_key': inverse_request_key}

    def validate_scope(self, scope):
        require(type(scope) is dict and set(scope) == SCOPE_FIELDS,
                'E_WSP_F64_SCOPE', 'exact typed original-F64 scope required')
        wanted = self.scope(scope['stage_request_key'], scope['inverse_request_key'])
        require(wire(scope) == wire(wanted), 'E_WSP_F64_SCOPE', 'caller cannot replace center, dtype, words or producer')
        return decoded(wire(wanted))

    def admit(self, before, edits, scope, *, inverse=False):
        self.validate_scope(scope)
        wanted_before = self._inputs[CANDIDATE if inverse else PARENT]
        require(before == wanted_before, 'E_WSP_F64_PARENT', 'whole retained model bytes differ')
        require(wire(edits) == wire(self.edits(inverse=inverse)),
                'E_WSP_F64_WRITE_SET', 'exact complete147 whole words required; partial/pair edits are refused')
        output_q = self._inputs[PARENT_THETA if inverse else CANDIDATE_THETA]
        gate = admit_radius(output_q, self._inputs[PARENT_THETA])
        require(gate['passed'] is True, 'E_WSP_F64_RADIUS', 'candidate exceeds original fixed E6 radius')
        return output_q, gate

    def assemble(self, before, native_q, scope, *, inverse=False):
        self.validate_scope(scope)
        expected_q = self._inputs[PARENT_THETA if inverse else CANDIDATE_THETA]
        require(type(native_q) is bytes and native_q == expected_q, 'E_WSP_F64_NATIVE', 'actual native complete words differ')
        expected_before = self._inputs[CANDIDATE if inverse else PARENT]
        expected_after = self._inputs[PARENT if inverse else CANDIDATE]
        require(before == expected_before, 'E_WSP_F64_PARENT', 'retained complete before object differs')
        original_body, expected_body = model(before), model(expected_after)
        assembled = replace_q(original_body, native_q)
        require(canonical(assembled) == canonical(expected_body)
                and protected_bytes(original_body) == protected_bytes(assembled)
                and q_bytes(assembled) == native_q,
                'E_WSP_F64_NATIVE', 'complete model composition or protected body differs')
        # Publish the exact immutable gzip bytes, only after its complete
        # decoded body has been proved equal to the native-word composition.
        return expected_after
