# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Atomic full-object F32 ownership above retained, page-bounded native calls."""
from hashlib import sha256
import json
import math
import struct

from owner_metadata_v2 import SnapshotOwner, OwnerRejected, wire
from f32_page import PAGE_WORDS, MAX_WORDS, MAX_EDITS, TARGET, finite, pack


class PagedF32Owner(SnapshotOwner):
    def initialize(self, artifact, tensor_binding):
        artifact, binding = json.loads(wire([artifact, tensor_binding]))
        data = self.read(artifact)
        if not 4 <= len(data) <= MAX_WORDS * 4 or len(data) % 4:
            raise OwnerRejected('E_WSP_SHAPE', 'object must be bounded whole F32 words')
        if not all(finite(x[0]) for x in struct.iter_unpack('<I', data)):
            raise OwnerRejected('E_WSP_NONFINITE', 'parent has nonfinite words')
        if (type(binding) is not dict or len(wire(binding)) > 16384
                or binding.get('dtype') != 'f32le' or type(binding.get('shape')) is not list
                or not binding['shape'] or any(type(x) is not int or x <= 0 for x in binding['shape'])
                or math.prod(binding['shape']) != len(data)//4
                or binding.get('initial_sha256') != artifact['sha256']
                or type(binding.get('tensor_name')) is not str or not binding['tensor_name']
                or type(binding.get('inference_representation')) is not str
                or binding.get('inference_equivalence_attested') is not False):
            raise OwnerRejected('E_WSP_BINDING', 'tensor identity, extent and representation must be explicit')
        if binding['inference_representation'] == 'nested_factor':
            if binding.get('parent_effective_anchor_sha256') != artifact['sha256']:
                raise OwnerRejected('E_WSP_NUMERIC_ANCHOR', 'nested factors require the exact parent effective anchor')
            if 'numeric_contract_id' not in binding or 'numeric_contract_sha256' not in binding:
                raise OwnerRejected('E_WSP_NUMERIC_CONTRACT', 'numeric contract identity must be explicit, including unknown')
            contract, digest = binding['numeric_contract_id'], binding['numeric_contract_sha256']
            if (contract is None) != (digest is None):
                raise OwnerRejected('E_WSP_NUMERIC_CONTRACT', 'partial numeric contract identity is forbidden')
            if contract is not None and (type(contract) is not str or not 1 <= len(contract) <= 200
                    or type(digest) is not str or len(digest) != 64
                    or any(c not in '0123456789abcdef' for c in digest)):
                raise OwnerRejected('E_WSP_NUMERIC_CONTRACT', 'numeric contract identity is malformed')
        head = {'generation': 0, 'epoch': 0, 'artifact': artifact,
                'byte_length': len(data), 'tensor_binding': binding,
                'state': 'ready', 'reservation': None, 'pending_stage': None,
                'candidate_artifact': None}
        self.db.execute('BEGIN IMMEDIATE')
        try:
            if self.db.execute('SELECT 1 FROM head').fetchone():
                raise OwnerRejected('E_WSP_EXISTS', 'owner already has an object')
            self.db.execute('INSERT INTO head VALUES(1,?)', (self._json(head),))
            self.db.execute('INSERT INTO versions VALUES(0,?)', (self._json(head),))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return head

    def _plan(self, edits, word_count):
        if type(edits) is not list or not 1 <= len(edits) <= MAX_EDITS:
            raise OwnerRejected('E_WSP_EDITS', 'full write set requires 1..8192 changes')
        pages = {}
        previous = -1
        for edit in edits:
            if (type(edit) is not list or len(edit) != 3
                    or any(type(x) is not int for x in edit)):
                raise OwnerRejected('E_WSP_EDITS', 'edits require exact integer triples')
            index, old, new = edit
            if not previous < index < word_count or not 0 <= old < 1 << 32 or not 0 <= new < 1 << 32:
                raise OwnerRejected('E_WSP_EDITS', 'write set must be ordered, unique and in bounds')
            previous = index
            page, offset = divmod(index, PAGE_WORDS)
            pages.setdefault(page, []).append([offset, old, new])
        return list(pages.items())

    def _page(self, mode, lease, before, edits):
        words = list(struct.unpack('<%dI' % (len(before)//4), before))
        if mode == 'buffer':
            raw = pack(words, words, edits)
            result = self.backend.invoke(lease, TARGET, [
                {'bytes_hex': raw.hex()}, {'byte_length': len(before), 'fill_byte': 165}])
            if result.get('termination_confirmed') is not True:
                raise RuntimeError('page invocation has no confirmed termination')
            if wire(result.get('artifact')) != wire(lease['artifact']) or result.get('generation') != lease['generation']:
                raise RuntimeError('page invocation changed retained code identity')
            buffers = result.get('buffers', [])
            if len(buffers) != 2 or [b.get('argument') for b in buffers] != [0, 1]:
                raise RuntimeError('page invocation omitted exact buffer ownership')
            input_raw, output_raw = (self.read(b['artifact']) for b in buffers)
            if input_raw != raw or buffers[0].get('kind') != 'readbuf' or buffers[1].get('kind') != 'mutbuf':
                raise RuntimeError('page snapshot or buffer kind changed')
            if len(output_raw) != len(before):
                raise RuntimeError('page result extent changed')
            if result.get('status') != 'returned' or result.get('values') != [0]:
                if output_raw != b'\xa5' * len(before):
                    raise RuntimeError('rejected native page modified its output')
                raise OwnerRejected('E_WSP_NATIVE_REJECTED', self._json({
                    'status': result.get('status'), 'values': result.get('values'),
                    'output_unchanged': True}))
            receipt = result
        elif mode == 'scalar':
            args = [[old, words[i], new] for i, old, new in edits]
            result = self.backend.scalar_batch(lease, args)
            if (result.get('termination_confirmed') is not True
                    or wire(result.get('artifact')) != wire(lease['artifact'])
                    or result.get('generation') != lease['generation']):
                raise RuntimeError('scalar page changed retained identity or lacks termination')
            values = result['values']
            if len(values) != len(edits):
                raise RuntimeError('scalar page omitted words')
            if any(x >= 1 << 32 for x in values):
                raise OwnerRejected('E_WSP_NATIVE_REJECTED', 'scalar page rejected an exact word check')
            staged = words[:]
            for (index, _, _), value in zip(edits, values):
                staged[index] = value
            output_raw = struct.pack('<%dI' % len(words), *staged)
            receipt = result
        else:
            raise OwnerRejected('E_WSP_MODE', 'unknown native path')
        expected = words[:]
        for index, old, new in edits:
            if words[index] != old or not finite(new):
                raise RuntimeError('native success accepted a forbidden word')
            expected[index] = new
        if output_raw != struct.pack('<%dI' % len(words), *expected):
            raise RuntimeError('native result escaped the exact page write set')
        return output_raw, receipt

    def _apply(self, mode, lease, before, edits):
        pages = self._plan(edits, len(before)//4)
        candidate = bytearray(before)
        receipts = []
        for page, local in pages:
            start, end = page * PAGE_WORDS * 4, min((page+1)*PAGE_WORDS*4, len(before))
            output, receipt = self._page(mode, lease, before[start:end], local)
            candidate[start:end] = output
            receipts.append({'page': page, 'word_count': (end-start)//4,
                             'edit_count': len(local), 'invocation': receipt})
        return bytes(candidate), receipts

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode):
        expected, lease, edits, digest, mode = json.loads(wire([expected, lease, edits, candidate_sha256, mode]))
        if type(digest) is not str or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise OwnerRejected('E_WSP_CANDIDATE', 'candidate must name the entire SHA256')
        if mode not in ('scalar', 'buffer'):
            raise OwnerRejected('E_WSP_MODE', 'unknown native path')
        request = {'action': 'f32-paged-stage-v1', 'expected': expected, 'lease': lease,
                   'edits': edits, 'candidate_sha256': digest, 'mode': mode}
        replay = self._begin(key, request, expected, 'ready')
        if replay is not None:
            return replay
        try:
            before = self.read(expected['artifact'])
            if len(before) != expected['byte_length']:
                raise RuntimeError('retained full parent extent changed')
            candidate, receipts = self._apply(mode, lease, before, edits)
            if sha256(candidate).hexdigest() != digest:
                raise OwnerRejected('E_WSP_CANDIDATE', 'complete candidate differs from frozen plan')
            artifact = self.backend.put(candidate, 'wsp-f32-paged-candidate', {
                'parent': expected['artifact'], 'code_lease': lease,
                'request_key': key, 'mode': mode, 'tensor_binding': expected['tensor_binding'],
                'write_set_sha256': sha256(wire(edits)).hexdigest()})
            head = {**expected, 'epoch': expected['epoch']+1, 'state': 'quality_pending',
                    'pending_stage': key, 'candidate_artifact': artifact}
            return self._finish(key, expected, {'status': 'staged', 'parent': expected,
                'code_lease': lease, 'mode': mode, 'edits': edits, 'pages': receipts,
                'candidate_artifact': artifact, 'active_parent_unchanged': True,
                'model_quality_admitted': False, 'production_applied': False}, head)
        except OwnerRejected as exc:
            return self._finish(key, expected, {'status': 'rejected', 'code': exc.code, 'message': str(exc)})
        except BaseException:
            self._unknown(key)
            raise

    def decide(self, key, expected, decision_artifact):
        expected, decision_artifact = json.loads(wire([expected, decision_artifact]))
        request = {'action': 'f32-paged-decide-v1', 'expected': expected,
                   'decision_artifact': decision_artifact}
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        decision = json.loads(wire(self.quality_validator(self.read(decision_artifact))))
        row = self.db.execute('SELECT reply FROM operations WHERE request_key=?',
                              (expected.get('pending_stage'),)).fetchone()
        if row is None or row['reply'] is None:
            raise OwnerRejected('E_WSP_STAGE', 'missing complete stage provenance')
        stage = json.loads(row['reply'])
        parent = stage['parent']
        if (wire(expected.get('candidate_artifact')) != wire(stage['candidate_artifact'])
                or wire(expected['artifact']) != wire(parent['artifact'])
                or decision.get('candidate_sha256') != stage['candidate_artifact']['sha256']
                or decision.get('parent_sha256') != parent['artifact']['sha256']):
            raise OwnerRejected('E_WSP_QUALITY_BINDING', 'quality evidence binds another full object')
        if type(decision.get('accepted')) is not bool or decision.get('evaluation_complete') is not True:
            raise OwnerRejected('E_WSP_QUALITY_INCOMPLETE', 'quality evaluation is incomplete')
        binding = expected['tensor_binding']
        if decision['accepted'] and binding['inference_representation'] == 'nested_factor':
            # Exact effective weights do not prove stable nested B(Ax).
            if (binding.get('numeric_contract_id') is None
                    or binding.get('numeric_contract_sha256') is None
                    or decision.get('numeric_contract_id') != binding['numeric_contract_id']
                    or decision.get('numeric_contract_sha256') != binding['numeric_contract_sha256']
                    or decision.get('parent_effective_anchor_sha256') != binding['parent_effective_anchor_sha256']
                    or decision.get('numeric_contract_verified') is not True
                    or decision.get('nested_forward_qualified') is not True):
                raise OwnerRejected('E_WSP_NUMERIC_CONTRACT', 'nested-factor publication requires verified parent-bound numerical evidence')
        replay = self._begin(key, request, expected, 'quality_pending')
        if replay is not None:
            return replay
        try:
            receipts = []
            if decision['accepted']:
                # Read and recheck the whole candidate immediately before publication.
                self.read(stage['candidate_artifact'])
                head = {**expected, 'generation': expected['generation']+1,
                        'artifact': stage['candidate_artifact']}
                status = 'quality_accepted'
            else:
                candidate = self.read(stage['candidate_artifact'])
                inverse = [[i, new, old] for i, old, new in stage['edits']]
                restored, receipts = self._apply(stage['mode'], stage['code_lease'], candidate, inverse)
                if restored != self.read(parent['artifact']):
                    raise RuntimeError('inverse failed complete parent byte equality')
                head = dict(expected)
                status = 'quality_rejected_rolled_back'
            head.update(epoch=expected['epoch']+1, state='ready', reservation=None,
                        pending_stage=None, candidate_artifact=None)
            return self._finish(key, expected, {'status': status,
                'decision_artifact': decision_artifact, 'pages': receipts,
                'complete_parent_restored': not decision['accepted'],
                'production_applied': False, 'inference_equivalence_attested': False}, head)
        except BaseException:
            # Even a known inverse rejection cannot be labelled a successful rollback.
            self._unknown(key)
            raise
