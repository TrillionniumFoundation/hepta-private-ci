# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One Q147 binary64 forward/inverse, one complete gzip object, one cost owner.

The preserved cost implementation is historically named CostedF32Owner. Its
numeric hooks are all overridden here; no F32 page, scalar or finite check is
called. This version has no adoption operation. It ends with an exact immutable
parent artifact and retains the original archived producer evidence separately.
"""
import json
import os
from pathlib import Path
import stat
import struct
import time

from owner_metadata_v2 import OwnerRejected, wire
from cost_owner import CostedF32Owner, _CostRawOwner, freeze
from word_patch import MAX_WORDS, MAX_EDITS, TARGET, finite, pack
from target012_binding_v1 import (SCHEMA, WORDS, PARENT, CANDIDATE, PARENT_THETA,
                                 CANDIDATE_THETA, PinnedTarget012, digest, require)

STAGE_ACTION = 'f64-joint-policy-complete-stage-v1'
INVERSE_ACTION = 'f64-joint-policy-unqualified-inverse-v1'
DECISION_SCHEMA = 'hepta.wsp.f64-joint-unqualified-decision.v1'


def stage_request(expected, lease, edits, wanted, mode):
    return {'action': STAGE_ACTION, 'expected': expected, 'lease': lease,
            'edits': edits, 'candidate_sha256': wanted, 'mode': mode}


def inverse_request(expected, decision_artifact):
    return {'action': INVERSE_ACTION, 'expected': expected, 'decision_artifact': decision_artifact}


def actual_need(ok, message):
    # Missing/malformed evidence after dispatch is unknown, not a proved native
    # rejection. RuntimeError follows the preserved _unknown/cost-owner path.
    if not ok:
        raise RuntimeError(message)


def after_dispatch(function, *args, **kwargs):
    # Once the cost owner has persisted the page intent, a backend/evidence
    # exception is not the kernel's confirmed returned status. Preserve unknown.
    try:
        return function(*args, **kwargs)
    except OwnerRejected as exc:
        raise RuntimeError('post-dispatch backend or evidence outcome is unconfirmed') from exc


def initial_binding(scope):
    return {'schema': SCHEMA, 'container_contract': scope,
            'container_contract_id': digest(wire(scope)), 'dtype': 'f64le',
            'shape': [3, 49], 'tensor_name': scope['tensor_name'],
            'initial_sha256': scope['parent_sha256'],
            'inference_representation': 'complete-joint-policy-gzip-with-exact-binary64-Q147',
            'inference_equivalence_attested': False,
            'storage_parameters': {'policy': scope['storage_policy'], 'word_count': WORDS,
                                   'norm_center_sha256': scope['norm_center_sha256']},
            'storage_factor': {'applicable': False, 'factor_product_evaluated': False},
            'effective_parent': {'scope': 'original-Q147-readout-radius', 'evaluated': False},
            'behavior': {'fresh_evaluation': False, 'quality_qualified': False},
            'producer_evidence_sha256': scope['producer_evidence_sha256']}


def unqualified_decision(scope):
    return {'schema': DECISION_SCHEMA, 'container_contract_id': digest(wire(scope)),
            'parent_sha256': scope['parent_sha256'], 'candidate_sha256': scope['candidate_sha256'],
            'write_set_sha256': scope['write_set_sha256'],
            'producer_evidence_sha256': scope['producer_evidence_sha256'],
            'accepted': False, 'evaluation_complete': False,
            'archived_producer_evidence_available': True, 'fresh_Actor_invocations': 0,
            'reason': 'MECHANISM_ONLY_NO_FRESH_PRODUCER_EVALUATION', 'production_applied': False}


class _JointRawOwner(_CostRawOwner):
    def __init__(self, database, backend, *, quality_validator, binder, scope):
        self.binder, self.scope = binder, scope
        super().__init__(database, backend, quality_validator=quality_validator)

    def initialize(self, artifact, tensor_binding):
        artifact, binding = freeze([artifact, tensor_binding])
        wanted = initial_binding(self.scope)
        wanted.update(transaction_cost_contract=self.cost_owner.policy,
                      transaction_cost_contract_id=self.cost_owner.contract_id)
        require(wire(binding) == wire(wanted), 'E_WSP_F64_SCOPE', 'owner-generated complete binding required')
        data = self.read(artifact)
        require(data == self.binder.inputs()[PARENT], 'E_WSP_F64_PARENT', 'original complete E6 model required')
        head = {'generation': 0, 'epoch': 0, 'artifact': artifact, 'byte_length': len(data),
                'tensor_binding': binding, 'state': 'ready', 'reservation': None,
                'pending_stage': None, 'candidate_artifact': None}
        self.db.execute('BEGIN IMMEDIATE')
        try:
            require(not self.db.execute('SELECT 1 FROM head').fetchone(), 'E_WSP_EXISTS', 'new isolated owner required')
            self.db.execute('INSERT INTO head VALUES(1,?)', (self._json(head),))
            self.db.execute('INSERT INTO versions VALUES(0,?)', (self._json(head),))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return head

    def _plan(self, edits, word_count):
        require(word_count == WORDS and type(edits) is list and len(edits) == WORDS
                and WORDS <= min(MAX_WORDS, MAX_EDITS),
                'E_WSP_F64_WRITE_SET', 'one complete147-item write set required')
        for i, item in enumerate(edits):
            require(type(item) is list and len(item) == 3
                    and all(type(x) is int and 0 <= x < 1 << 64 for x in item)
                    and item[0] == i and finite(item[1]) and finite(item[2]),
                    'E_WSP_F64_WRITE_SET', 'ordered complete finite64 old/new triples required')
        return [(0, edits)]

    def raw_page(self, mode, lease, before, edits):
        require(mode == 'buffer' and type(before) is bytes and len(before) == WORDS * 8,
                'E_WSP_F64_MODE', 'only one complete binary64 buffer page is supported')
        self._plan(edits, WORDS)
        values = list(struct.unpack('<147Q', before))
        raw = pack(values, values, edits)
        result = after_dispatch(self.backend.invoke, lease, TARGET, [
            {'bytes_hex': raw.hex()}, {'byte_length': len(before), 'fill_byte': 165}])
        actual_need(result.get('termination_confirmed') is True, 'native termination unconfirmed')
        actual_need(wire(result.get('artifact')) == wire(lease['artifact'])
                and wire(result.get('generation')) == wire(lease['generation']),
                'actual retained code lease changed')
        buffers = result.get('buffers')
        actual_need(type(buffers) is list and len(buffers) == 2
                and wire([x.get('argument') for x in buffers]) == wire([0, 1])
                and [x.get('kind') for x in buffers] == ['readbuf', 'mutbuf'],
                'actual complete input/output snapshots required')
        actual_input, output = [after_dispatch(self.read, x['artifact']) for x in buffers]
        actual_need(actual_input == raw and len(output) == len(before), 'captured input or output extent differs')
        status = result.get('values')
        actual_need(result.get('status') == 'returned' and type(status) is list and len(status) == 1
                    and type(status[0]) is int and 0 <= status[0] <= 7,
                    'native return is not a confirmed status in the retained kernel contract')
        success = status[0] == 0
        if not success:
            actual_need(output == b'\xa5' * len(before), 'rejected page changed private output')
            raise OwnerRejected('E_WSP_NATIVE_REJECTED', self._json({'status': result.get('status'),
                                                                  'values': status, 'output_unchanged': True}))
        expected = values[:]
        for index, old, new in edits:
            actual_need(values[index] == old and finite(new), 'successful native page accepted forbidden word')
            expected[index] = new
        actual_need(output == struct.pack('<147Q', *expected), 'native words escaped the complete write set')
        return output, result

    def _apply(self, mode, lease, before, edits):
        inverse = digest(before) == self.scope['candidate_sha256']
        expected_q, gate = self.binder.admit(before, edits, self.scope, inverse=inverse)
        pages = self._plan(edits, WORDS)
        require(mode == 'buffer' and len(pages) == 1 and pages[0][0] == 0,
                'E_WSP_F64_WRITE_SET', 'one full147 page; no pair, scalar or split transactions')
        inputs = self.binder.inputs()
        before_q = inputs[CANDIDATE_THETA if inverse else PARENT_THETA]
        output, receipt = self._page(mode, lease, before_q, pages[0][1])
        actual_need(output == expected_q, 'actual complete output differs from original scientific words')
        try:
            full = self.binder.assemble(before, output, self.scope, inverse=inverse)
        except OwnerRejected as exc:
            raise RuntimeError('post-dispatch complete model composition could not be confirmed') from exc
        return full, [{'page': 0, 'word_count': WORDS, 'word_bytes': 8, 'edit_count': WORDS,
                       'whole_word_items': True, 'invocation': receipt}], gate

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode):
        expected, lease, edits, wanted, mode = freeze([expected, lease, edits, candidate_sha256, mode])
        request = stage_request(expected, lease, edits, wanted, mode)
        require(key == self.scope['stage_request_key'] and wanted == self.scope['candidate_sha256'] and mode == 'buffer',
                'E_WSP_F64_SCOPE', 'original complete candidate and one buffer transaction required')
        replay = self._begin(key, request, expected, 'ready')
        if replay is not None:
            return replay
        try:
            before = self.read(expected['artifact'])
            candidate, pages, gate = self._apply(mode, lease, before, edits)
            artifact = after_dispatch(self.backend.put, candidate, 'wsp-f64-joint-complete-candidate', {
                'parent': expected['artifact'], 'code_lease': lease, 'request_key': key,
                'container_contract_id': digest(wire(self.scope)),
                'write_set_sha256': self.scope['write_set_sha256'], 'original_center_gate': gate,
                'producer_evidence_sha256': self.scope['producer_evidence_sha256']})
            actual_need(after_dispatch(self.read, artifact) == candidate, 'retained full candidate differs')
            head = {**expected, 'epoch': expected['epoch'] + 1, 'state': 'quality_pending',
                    'pending_stage': key, 'candidate_artifact': artifact}
            return after_dispatch(self._finish, key, expected, {'status': 'staged', 'parent': expected,
                'code_lease': lease, 'mode': mode, 'edits': edits, 'pages': pages,
                'candidate_artifact': artifact, 'original_center_gate': gate,
                'active_parent_unchanged': True, 'full_model_composition_verified': True,
                'fresh_Actor_invocations': 0, 'model_quality_admitted': False,
                'production_applied': False}, head)
        except OwnerRejected as exc:
            return self._finish(key, expected, {'status': 'rejected', 'code': exc.code, 'message': str(exc)})
        except BaseException:
            self._unknown(key)
            raise

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected('E_WSP_F64_NO_ACCEPT', 'only the explicit mechanism inverse is available')

    def reject_unqualified(self, key, expected, decision_artifact):
        expected, decision_artifact = freeze([expected, decision_artifact])
        require(key == self.scope['inverse_request_key'], 'E_WSP_F64_SCOPE', 'original full inverse key required')
        request = inverse_request(expected, decision_artifact)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        decision = freeze(self.quality_validator(self.read(decision_artifact)))
        require(wire(decision) == wire(unqualified_decision(self.scope)), 'E_WSP_F64_DECISION', 'no fresh quality or acceptance may be invented')
        row = self.db.execute('SELECT phase,reply FROM operations WHERE request_key=?', (expected.get('pending_stage'),)).fetchone()
        require(row is not None and row['phase'] == 'complete' and row['reply'] is not None,
                'E_WSP_STAGE', 'original complete stage provenance required')
        stage = json.loads(row['reply'])
        parent = stage['parent']
        require(stage['status'] == 'staged' and wire(stage['head']) == wire(expected)
                and wire(expected['artifact']) == wire(parent['artifact'])
                and wire(expected['candidate_artifact']) == wire(stage['candidate_artifact']),
                'E_WSP_F64_DECISION', 'inverse binds the whole original pending stage')
        replay = self._begin(key, request, expected, 'quality_pending')
        if replay is not None:
            return replay
        try:
            candidate = self.read(stage['candidate_artifact'])
            inverse = [[i, new, old] for i, old, new in stage['edits']]
            restored, pages, gate = self._apply(stage['mode'], stage['code_lease'], candidate, inverse)
            require(restored == self.read(parent['artifact']), 'E_WSP_F64_INVERSE', 'complete original gzip bytes required')
            artifact = self.backend.put(restored, 'wsp-f64-joint-complete-inverse', {
                'parent': parent['artifact'], 'candidate': stage['candidate_artifact'],
                'stage_key': expected['pending_stage'], 'request_key': key,
                'container_contract_id': digest(wire(self.scope)), 'full_inverse': True})
            require(self.read(artifact) == restored, 'E_WSP_F64_INVERSE', 'retained inverse differs')
            head = {**expected, 'epoch': expected['epoch'] + 1, 'state': 'ready',
                    'reservation': None, 'pending_stage': None, 'candidate_artifact': None}
            return self._finish(key, expected, {'status': 'unqualified_candidate_restored',
                'decision_artifact': decision_artifact, 'inverse_artifact': artifact, 'pages': pages,
                'original_center_gate': gate, 'complete_parent_restored': True,
                'generation_unchanged': True, 'active_parent_unchanged': True,
                'model_quality_admitted': False, 'production_applied': False,
                'fresh_Actor_invocations': 0, 'inference_equivalence_attested': False}, head)
        except BaseException:
            self._unknown(key)
            raise


class WholeJointF64CostOwner(CostedF32Owner):
    def __init__(self, database, backend, *, quality_validator, cost_contract, binder, container_scope):
        require(type(binder) is PinnedTarget012, 'E_WSP_F64_SCOPE', 'pinned complete original input binder required')
        self.binder, self.scope = binder, binder.validate_scope(container_scope)
        path = Path(database)
        require(path.is_absolute() and path.parent.is_dir() and not path.parent.is_symlink(),
                'E_WSP_F64_NAMESPACE', 'explicit existing isolated owner directory required')
        st = path.parent.stat()
        require(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700,
                'E_WSP_F64_NAMESPACE', 'owner directory must be owned mode0700')
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError as exc:
            raise OwnerRejected('E_WSP_F64_NAMESPACE', 'new owner required; retained unknowns are not replayed') from exc
        os.close(fd)
        super().__init__(path, backend, quality_validator=quality_validator, cost_contract=cost_contract)
        self.db.execute('CREATE TABLE container_meta(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)')
        self.db.execute('INSERT INTO container_meta VALUES(1,?)', (wire(self.scope).decode(),))

    def _make_raw_owner(self, database, backend, *, quality_validator):
        return _JointRawOwner(database, backend, quality_validator=quality_validator, binder=self.binder, scope=self.scope)

    def _planning_word_count(self, expected):
        require(wire(expected.get('tensor_binding', {}).get('container_contract')) == wire(self.scope),
                'E_WSP_F64_SCOPE', 'complete expected head binds another original-F64 scope')
        return WORDS

    def initialize(self, artifact):
        return super().initialize(artifact, initial_binding(self.scope))

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode='buffer'):
        self._entry_cpu_ns = time.process_time_ns()
        expected, lease, edits, wanted, mode = freeze([expected, lease, edits, candidate_sha256, mode])
        request = stage_request(expected, lease, edits, wanted, mode)
        require(key == self.scope['stage_request_key'], 'E_WSP_F64_SCOPE', 'new keys cannot reset the full write-set budget')
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        require(wanted == self.scope['candidate_sha256'] and mode == 'buffer',
                'E_WSP_F64_SCOPE', 'one fixed complete candidate required')
        self.binder.admit(self.read(expected['artifact']), edits, self.scope)
        plan = self._plan(expected, edits, mode)
        self._start(key, key, request, expected, kind='forward', plan=plan, lease=lease, mode=mode)
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.stage(key, expected, lease, edits, candidate_sha256=wanted, mode=mode)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected('E_WSP_F64_NO_ACCEPT', 'only reject_unqualified is available')

    def reject_unqualified(self, key, expected, decision_artifact):
        self._entry_cpu_ns = time.process_time_ns()
        expected, decision_artifact = freeze([expected, decision_artifact])
        require(key == self.scope['inverse_request_key'], 'E_WSP_F64_SCOPE', 'original inverse key required')
        request = inverse_request(expected, decision_artifact)
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        self._planning_word_count(expected)
        self._start(expected.get('pending_stage'), key, request, expected, kind='inverse_or_quality')
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.reject_unqualified(key, expected, decision_artifact)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)
