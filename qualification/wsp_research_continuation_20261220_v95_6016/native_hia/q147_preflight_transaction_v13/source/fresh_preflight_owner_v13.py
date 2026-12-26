# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Native whole checkpoint -> actual fresh quality -> original native inverse.

Each of the two frozen trials has one cost owner, one child and one full inverse.
A failed fresh quality gate automatically restores the parent. A passing trial
retains its qualified immutable candidate and explicitly restores the parent for
research cleanup. These reasons are distinct; a successful cleanup is not a
test of failure rollback. No production adoption or old-owner reopening exists.
"""
import os
from pathlib import Path
import stat
import time
from owner_metadata_v2 import OwnerRejected, wire
from cost_owner import freeze
from fresh_preflight_cost_v13 import NativeFreshCostOwner
from preflight_transaction_contract_v13 import FIXED_COST as PREFLIGHT_COST, OWNER_SCHEMA
from native_q147_preflight_v13 import NativeQ147Preflight
from whole_f64_joint_owner_v1 import _JointRawOwner, actual_need, after_dispatch, stage_request
from rn32_target012_binding_v11 import PinnedRN32Endpoint
from target012_binding_v1 import digest, require, decoded
from fresh_producer_v11 import FixedFreshProducer
import quality_contract_v11 as q

QUALITY = 'f64-fresh-actor-pmf-internal-producer-v11'
INVERSE = 'f64-fresh-actor-pmf-whole-trial-inverse-v11'


def initial_binding(scope, preflight_binding):
    return {'schema': OWNER_SCHEMA, 'container_contract': scope,
        'native_preflight_binding': preflight_binding,
        'container_contract_id': digest(wire(scope)), 'dtype': 'f64le', 'shape': [3, 49],
        'tensor_name': scope['tensor_name'], 'initial_sha256': q.PARENT['sha256'],
        'storage_parameters': {'word_count': 147, 'norm_center_sha256': q.PARENT_Q['sha256']},
        'storage_factor': {'applicable': False, 'evaluated': False},
        'effective_parent': {'scope': 'original-E6-Q147-radius', 'evaluated': False},
        'behavior': {'fresh_evaluation': False, 'quality_qualified': False},
        'production_applied': False}


def request(action, expected, **fields):
    return {'action': action, 'expected': expected, **fields}


class _FreshRawOwner(_JointRawOwner):
    # Reuse V10 stage, _plan and raw_page unchanged: full input/output capture,
    # whole-U64 finite/CAS checks, and post-dispatch unknown semantics. _apply
    # below binds the selected endpoint and complete gzip composition instead.
    def initialize(self, artifact, tensor_binding):
        artifact, binding = freeze([artifact, tensor_binding])
        wanted = initial_binding(self.scope, self.cost_owner.native_preflight.binding)
        wanted.update(transaction_cost_contract=self.cost_owner.policy,
                      transaction_cost_contract_id=self.cost_owner.contract_id)
        require(wire(binding) == wire(wanted) and self.read(artifact) == self.binder.parent,
                'E_V11_PARENT', 'owner-built scope and full E6 artifact')
        head = {'generation': 0, 'epoch': 0, 'artifact': artifact, 'byte_length': len(self.binder.parent),
                'tensor_binding': binding, 'state': 'ready', 'reservation': None,
                'pending_stage': None, 'candidate_artifact': None, 'quality_artifact': None}
        self.db.execute('BEGIN IMMEDIATE')
        try:
            require(not self.db.execute('SELECT 1 FROM head').fetchone(), 'E_V11_EXISTS', 'new owner only')
            self.db.execute('INSERT INTO head VALUES(1,?)', (self._json(head),))
            self.db.execute('INSERT INTO versions VALUES(0,?)', (self._json(head),))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return head

    def _apply(self, mode, lease, before, edits):
        inverse = before == self.binder.candidate
        wanted, gate = self.binder.admit(before, edits, self.scope, inverse=inverse)
        native = None if inverse else self.cost_owner._preflight(before, edits, self.scope)
        if native is not None:
            gate = {**gate, 'actual_native_preflight': native}
        pages = self._plan(edits, 147)
        require(mode == 'buffer' and len(pages) == 1, 'E_V11_WHOLE', 'one full147 page')
        output, receipt = self._page(mode, lease,
            self.binder.candidate_q if inverse else self.binder.parent_q, pages[0][1])
        actual_need(output == wanted, 'actual native whole words differ')
        full = after_dispatch(self.binder.assemble, before, output, self.scope, inverse=inverse)
        return full, [{'page': 0, 'word_count': 147, 'word_bytes': 8, 'edit_count': 147,
                       'whole_word_items': True, 'invocation': receipt}], gate

    def _original_stage(self, expected):
        row = self.db.execute('SELECT phase,reply FROM operations WHERE request_key=?',
                              (self.scope['stage_request_key'],)).fetchone()
        require(row is not None and row['phase'] == 'complete' and row['reply'] is not None,
                'E_V11_STAGE', 'original completed native stage')
        stage = decoded(row['reply'])
        require(stage['status'] == 'staged' and expected['pending_stage'] == self.scope['stage_request_key']
                and wire(stage['candidate_artifact']) == wire(expected['candidate_artifact'])
                and wire(stage['parent']['artifact']) == wire(expected['artifact'])
                and expected['generation'] == stage['parent']['generation'],
                'E_V11_STAGE', 'same full parent and actual native candidate')
        return stage

    def evaluate_pending(self, key, expected):
        expected = freeze(expected)
        require(key == self.scope['quality_request_key'] and expected['quality_artifact'] is None,
                'E_V11_QUALITY', 'sole internal fresh producer')
        original = request(QUALITY, expected, producer=self.cost_owner.producer.identity)
        stage = self._original_stage(expected)
        replay = self._begin(key, original, expected, 'quality_pending')
        if replay is not None:
            return replay
        try:
            transaction = {'scope_sha256': digest(wire(self.scope)),
                'stage_key': self.scope['stage_request_key'], 'quality_key': key,
                'inverse_key': self.scope['inverse_request_key'],
                'stage_reply_sha256': digest(wire(stage)), 'expected_head_sha256': digest(wire(expected)),
                'parent_artifact': stage['parent']['artifact'], 'candidate_artifact': stage['candidate_artifact'],
                'code_lease_sha256': digest(wire(stage['code_lease'])),
                'cost_contract_id': self.cost_owner.contract_id}
            context = self.cost_owner.producer.prepare(transaction, self.read(stage['parent']['artifact']),
                                                       self.read(stage['candidate_artifact']))
            self.cost_owner._quality_intent(context, self.cost_owner.producer.identity)
            receipt = self.cost_owner.producer.run()
            actual_need(receipt.get('termination_confirmed') is True
                        and receipt.get('context_sha256') == digest(wire(context)),
                        'producer termination or original context unconfirmed')
            self.cost_owner._quality_receipt(context, receipt)
            record = {'schema': q.SCHEMA, 'transaction': transaction,
                'producer_identity': self.cost_owner.producer.identity, 'process_receipt': receipt,
                'qualified': receipt.get('qualified') is True, 'production_applied': False}
            raw = wire(record)
            artifact = after_dispatch(self.backend.put, raw, 'wsp-v11-owner-authenticated-fresh-quality', transaction)
            actual_need(after_dispatch(self.read, artifact) == raw, 'retained internal producer receipt')
            self.db.execute('INSERT INTO fresh_quality VALUES(?,?,?,?)',
                            (key, self.scope['stage_request_key'], wire(artifact).decode(), raw.decode()))
            head = {**expected, 'epoch': expected['epoch'] + 1, 'quality_artifact': artifact}
            return self._finish(key, expected, {'status': 'quality_complete', 'quality_artifact': artifact,
                'producer_termination_confirmed': True, 'quality_qualified': record['qualified'],
                'active_parent_unchanged': True, 'production_applied': False}, head)
        except BaseException:
            self._unknown(key)
            raise

    def restore_trial(self, key, expected):
        expected = freeze(expected)
        require(key == self.scope['inverse_request_key'], 'E_V11_INVERSE', 'sole full inverse')
        stage = self._original_stage(expected)
        row = self.db.execute('SELECT * FROM fresh_quality WHERE quality_key=?',
                              (self.scope['quality_request_key'],)).fetchone()
        require(row is not None and row['stage_key'] == self.scope['stage_request_key']
                and row['artifact'].encode() == wire(expected['quality_artifact']),
                'E_V11_ORIGIN', 'only internal retained quality may decide this trial')
        quality = decoded(self.read(expected['quality_artifact']))
        require(wire(quality) == row['body'].encode()
                and quality['process_receipt']['termination_confirmed'] is True,
                'E_V11_ORIGIN', 'original internal receipt and confirmed termination')
        original = request(INVERSE, expected, internal_quality=expected['quality_artifact'])
        replay = self._begin(key, original, expected, 'quality_pending')
        if replay is not None:
            return replay
        try:
            full, pages, gate = self._apply('buffer', stage['code_lease'], self.read(stage['candidate_artifact']),
                                           self.binder.edits(inverse=True))
            actual_need(full == self.read(stage['parent']['artifact']), 'complete original parent')
            artifact = after_dispatch(self.backend.put, full, 'wsp-v11-fresh-quality-whole-inverse', {
                'stage_key': self.scope['stage_request_key'], 'request_key': key,
                'parent': stage['parent']['artifact'], 'candidate': stage['candidate_artifact'],
                'internal_quality': expected['quality_artifact'], 'full_inverse': True})
            actual_need(after_dispatch(self.read, artifact) == full, 'retained full inverse')
            head = {**expected, 'epoch': expected['epoch'] + 1, 'state': 'ready', 'reservation': None,
                    'pending_stage': None, 'candidate_artifact': None, 'quality_artifact': None}
            return self._finish(key, expected, {'status': 'fresh_quality_trial_restored',
                'reason': 'QUALITY_PASSED_ISOLATED_TRIAL_RESTORED' if quality['qualified'] else 'QUALITY_FAILED_AUTOMATIC_INVERSE',
                'quality_qualified': quality['qualified'], 'quality_artifact': expected['quality_artifact'],
                'inverse_artifact': artifact, 'pages': pages, 'original_center_gate': gate,
                'complete_parent_restored': True, 'active_parent_unchanged': True,
                'generation_unchanged': True, 'production_applied': False}, head)
        except BaseException:
            self._unknown(key)
            raise

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected('E_V11_CALLER_QUALITY', 'no caller-selected quality')

    def reject_unqualified(self, *_args, **_kwargs):
        raise OwnerRejected('E_V11_CALLER_QUALITY', 'archived-only V10 decision is not this fresh trial')


class PreflightFreshQualityOwner(NativeFreshCostOwner):
    def __init__(self, database, backend, *, binder, container_scope, producer, native_preflight):
        require(type(binder) is PinnedRN32Endpoint and type(producer) is FixedFreshProducer,
                'E_V11_TYPES', 'fixed full-checkpoint binder and internal producer')
        self.binder, self.scope, self.producer = binder, binder.validate_scope(container_scope), producer
        require(type(native_preflight) is NativeQ147Preflight
                and native_preflight.backend is backend and native_preflight.binder is binder
                and wire(native_preflight.scope) == wire(self.scope),
                'E_V13_ORIGIN', 'same original source binder, service and native preflight')
        self.native_preflight = native_preflight
        require(producer.configuration_sha256 == self.scope['quality_contract_sha256']
                and producer.cfg['endpoint'] == binder.endpoint_name,
                'E_V11_SCOPE', 'same exact endpoint and producer configuration')
        path = Path(database)
        parent = path.parent.lstat()
        require(path.is_absolute() and stat.S_ISDIR(parent.st_mode) and not path.parent.is_symlink()
                and stat.S_IMODE(parent.st_mode) == 0o700 and parent.st_uid == os.getuid(),
                'E_V11_NAMESPACE', 'new owned0700 namespace')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        super().__init__(path, backend, quality_validator=None, cost_contract=PREFLIGHT_COST)
        self.db.execute('CREATE TABLE container_meta(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL)')
        self.db.execute('INSERT INTO container_meta VALUES(1,?)', (wire(self.scope).decode(),))
        self.db.execute('CREATE TABLE fresh_quality(quality_key TEXT PRIMARY KEY,stage_key TEXT UNIQUE NOT NULL,artifact TEXT NOT NULL,body TEXT NOT NULL)')

    def _make_raw_owner(self, database, backend, *, quality_validator):
        return _FreshRawOwner(database, backend, quality_validator=None, binder=self.binder, scope=self.scope)

    def _planning_word_count(self, expected):
        require(wire(expected['tensor_binding']['container_contract']) == wire(self.scope),
                'E_V11_SCOPE', 'exact original full scope')
        return 147

    def initialize(self, artifact):
        return super().initialize(artifact, initial_binding(self.scope, self.native_preflight.binding))

    def _phase_run(self, key, expected, original, kind, call, *, plan=None, lease=None):
        self._cost_replay(key, original)
        self._planning_word_count(expected)
        stage = key if kind == 'forward' else self.scope['stage_request_key']
        self._start(stage, key, original, expected, kind=kind, plan=plan, lease=lease,
                    mode='buffer' if kind == 'forward' else None)
        result, error = None, None
        try:
            with self._watchdog():
                result = call()
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)

    def run_trial(self, expected, lease):
        expected, lease = freeze([expected, lease])
        self._entry_cpu_ns = time.process_time_ns()
        edits = self.binder.edits()
        self.binder.admit(self.read(expected['artifact']), edits, self.scope)
        wanted = self.scope['candidate_sha256']
        original = stage_request(expected, lease, edits, wanted, 'buffer')
        stage = self._phase_run(self.scope['stage_request_key'], expected, original, 'forward',
            lambda: self.raw.stage(self.scope['stage_request_key'], expected, lease, edits,
                                  candidate_sha256=wanted, mode='buffer'),
            plan=self._plan(expected, edits, 'buffer'), lease=lease)
        if stage['status'] != 'staged':
            return {'stage': stage, 'quality': None, 'inverse': None}
        self._entry_cpu_ns = time.process_time_ns()
        expected = stage['head']
        original = request(QUALITY, expected, producer=self.producer.identity)
        quality = self._phase_run(self.scope['quality_request_key'], expected, original, 'quality',
            lambda: self.raw.evaluate_pending(self.scope['quality_request_key'], expected))
        self._entry_cpu_ns = time.process_time_ns()
        expected = quality['head']
        original = request(INVERSE, expected, internal_quality=expected['quality_artifact'])
        inverse = self._phase_run(self.scope['inverse_request_key'], expected, original, 'inverse',
            lambda: self.raw.restore_trial(self.scope['inverse_request_key'], expected))
        return {'stage': stage, 'quality': quality, 'inverse': inverse}

    def stage(self, *_args, **_kwargs):
        raise OwnerRejected('E_V11_ATOMIC_TRIAL', 'use one fixed automatic run_trial')

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected('E_V11_CALLER_QUALITY', 'no caller quality or production adoption')
