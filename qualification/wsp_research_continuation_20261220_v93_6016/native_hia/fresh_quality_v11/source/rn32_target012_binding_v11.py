# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Two explicit frozen RN32 endpoints, each read as its exact binary64 words.

Reuse only V10's parsing/layout/norm functions, not its old candidate identity
or archived quality result.  No Actor, solver, hidden-feature, or PMF call.
"""
import struct
from owner_metadata_v2 import wire
from f64_norm_v1 import admit_radius
from target012_binding_v1 import (model, q_bytes, network_bytes, replace_q,
    protected_bytes, canonical, decoded, digest, require)
from quality_contract_v11 import SCHEMA, PARENT, PARENT_Q, RADIUS_SQUARED, pin, endpoint

SCOPE_FIELDS = {'endpoint', 'schema', 'dtype', 'tensor_name', 'shape', 'network_words', 'edited_words',
    'parent_sha256', 'candidate_sha256', 'parent_theta_sha256', 'candidate_theta_sha256',
    'input_manifest_sha256', 'write_set_sha256', 'producer_evidence_sha256',
    'radius_squared_exact', 'norm_center_sha256', 'storage_policy',
    'stage_request_key', 'quality_request_key', 'inverse_request_key', 'quality_contract_sha256'}


class PinnedRN32Endpoint:
    def __init__(self, endpoint_name, inputs):
        self.endpoint_name, self.selected = endpoint_name, endpoint(endpoint_name)
        self.pins = {'E6.original.json.gz': PARENT, 'CANDIDATE.json.gz': self.selected['candidate'],
            'PARENT_Q147.f64le': PARENT_Q, 'CANDIDATE_Q147.f64le': self.selected['candidate_Q147'],
            'ORIGIN_WORDS.data': self.selected['word_source'], 'ORIGIN_RESULT.json': self.selected['origin_result']}
        require(type(inputs) is dict and set(inputs) == set(self.pins), 'E_V11_INPUTS', 'exact six roles')
        for name, identity in self.pins.items():
            require(type(inputs[name]) is bytes and pin(inputs[name]) == identity,
                    'E_V11_INPUTS', 'actual frozen source bytes differ: ' + name)
        self._inputs = dict(inputs)
        self.parent, self.candidate = inputs['E6.original.json.gz'], inputs['CANDIDATE.json.gz']
        self.parent_q, self.candidate_q = inputs['PARENT_Q147.f64le'], inputs['CANDIDATE_Q147.f64le']
        parent, candidate = model(self.parent), model(self.candidate)
        require(q_bytes(parent) == self.parent_q and q_bytes(candidate) == self.candidate_q,
                'E_V11_WORDS', 'actual complete models and Q147 words')
        require(protected_bytes(parent) == protected_bytes(candidate), 'E_V11_PROTECTED', 'non-Q fields changed')
        origin = decoded(inputs['ORIGIN_RESULT.json'])
        if endpoint_name == 'guard_rn32_v92':
            words = decoded(inputs['ORIGIN_WORDS.data'])
            require(type(words) is list and len(words) == 147
                    and [x['coordinate'] for x in words] == list(range(147)), 'E_V11_WORDS', 'original records')
            require(b''.join(bytes.fromhex(x['parent_f64_le']) for x in words) == self.parent_q
                    and b''.join(bytes.fromhex(x['lifted_f64_le']) for x in words) == self.candidate_q,
                    'E_V11_WORDS', 'saved exact words; no new rounding')
            record = origin['endpoint']
            require(origin['completed'] is True and origin['eligible'] is True
                    and origin['classification'] == 'PENDING_ACTUAL_ACTOR_PMF'
                    and {k: record['RN32_read_F64_model'][k] for k in PARENT} == self.selected['candidate']
                    and {k: record['Q147_lifted_F64'][k] for k in PARENT_Q} == self.selected['candidate_Q147']
                    and record['radius_squared_exact'] == RADIUS_SQUARED,
                    'E_V11_PROVENANCE', 'exact original V92 endpoint provenance')
        else:
            saved = inputs['ORIGIN_WORDS.data']
            require(saved == network_bytes(candidate), 'E_V11_WORDS', 'V91 complete original network bytes')
            projected = b''.join(saved[(4128+48*i)*8:(4128+48*(i+1))*8]
                                 + saved[(4320+i)*8:(4321+i)*8] for i in range(3))
            require(projected == self.candidate_q, 'E_V11_WORDS', 'saved Q slots; no float conversion')
            record = origin['checkpoints']['target012_q147_RN32_read_f64']
            require(origin['completed'] is True and origin['baseline_replay_passed'] is True
                    and {k: record['model'][k] for k in PARENT} == self.selected['candidate']
                    and {k: record['network_f64'][k] for k in PARENT} == self.selected['word_source'],
                    'E_V11_PROVENANCE', 'exact V91 storage endpoint provenance')
        self._edits = [[i, old, new] for i, (old, new) in enumerate(zip(
            struct.unpack('<147Q', self.parent_q), struct.unpack('<147Q', self.candidate_q)))]
        require(all(old != new for _, old, new in self._edits), 'E_V11_WORDS', 'full147 original changed words')
        self.provenance = {'schema': 'hepta.wsp.fixed-endpoint-provenance-only.v11',
            'endpoint': endpoint_name, 'origin_result': self.selected['origin_result'],
            'word_source': self.selected['word_source'], 'candidate': self.selected['candidate'],
            'candidate_Q147': self.selected['candidate_Q147'], 'parent': PARENT, 'original_center': PARENT_Q,
            'archived_quality_used': False, 'fresh_quality_completed': False}

    def inputs(self):
        return dict(self._inputs)

    def edits(self, *, inverse=False):
        return [[i, new, old] if inverse else [i, old, new] for i, old, new in self._edits]

    def scope(self, stage, quality, inverse, quality_contract_sha256):
        keys = (stage, quality, inverse, quality_contract_sha256)
        require(all(type(x) is str and len(x) == 64 and set(x) <= set('0123456789abcdef') for x in keys)
                and len(set(keys[:3])) == 3, 'E_V11_SCOPE', 'three fixed operation identities and one contract')
        return {'schema': SCHEMA, 'endpoint': self.endpoint_name, 'dtype': 'f64le', 'tensor_name': 'joint-policy-v1.network.Q147',
            'shape': [3, 49], 'network_words': 4324, 'edited_words': 147,
            'parent_sha256': PARENT['sha256'], 'candidate_sha256': self.selected['candidate']['sha256'],
            'parent_theta_sha256': PARENT_Q['sha256'], 'candidate_theta_sha256': self.selected['candidate_Q147']['sha256'],
            'input_manifest_sha256': digest(wire(self.pins)), 'write_set_sha256': digest(wire(self._edits)),
            'producer_evidence_sha256': digest(wire(self.provenance)), 'radius_squared_exact': RADIUS_SQUARED,
            'norm_center_sha256': PARENT_Q['sha256'], 'storage_policy': 'whole-binary64-original-E6-Q147-radius',
            'stage_request_key': stage, 'quality_request_key': quality, 'inverse_request_key': inverse,
            'quality_contract_sha256': quality_contract_sha256}

    def validate_scope(self, scope):
        require(type(scope) is dict and set(scope) == SCOPE_FIELDS, 'E_V11_SCOPE', 'exact versioned quality scope')
        expected = self.scope(*(scope[x] for x in ('stage_request_key', 'quality_request_key',
                                                 'inverse_request_key', 'quality_contract_sha256')))
        require(wire(scope) == wire(expected), 'E_V11_SCOPE', 'fixed dtype/center/endpoint/keys')
        return decoded(wire(expected))

    def admit(self, before, edits, scope, *, inverse=False):
        self.validate_scope(scope)
        require(before == (self.candidate if inverse else self.parent), 'E_V11_PARENT', 'complete before bytes')
        require(wire(edits) == wire(self.edits(inverse=inverse)), 'E_V11_WRITE_SET', 'one whole147 write set')
        output = self.parent_q if inverse else self.candidate_q
        gate = admit_radius(output, self.parent_q)
        require(gate['passed'] is True, 'E_V11_RADIUS', 'original E6 radius')
        return output, gate

    def assemble(self, before, native_q, scope, *, inverse=False):
        self.validate_scope(scope)
        require(before == (self.candidate if inverse else self.parent)
                and native_q == (self.parent_q if inverse else self.candidate_q),
                'E_V11_NATIVE', 'actual full native output and original before object')
        expected = self.parent if inverse else self.candidate
        old, new = model(before), model(expected)
        composed = replace_q(old, native_q)
        require(canonical(composed) == canonical(new)
                and protected_bytes(old) == protected_bytes(composed)
                and q_bytes(composed) == native_q, 'E_V11_COMPOSITION', 'complete body/header/protected data')
        network_bytes(composed)
        return expected
