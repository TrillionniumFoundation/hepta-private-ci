# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Versioned native + one fresh scientific child + whole inverse cost owner.

The retained V10 cost source is unchanged. New schema, namespace and limits are
explicit; charges survive unknown child or parameter outcomes.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import math
import signal
import threading
import time
from owner_metadata_v2 import OwnerRejected, wire
from paged_owner import PagedF32Owner
from preflight_transaction_contract_v13 import FIXED_COST
from whole_f64_joint_owner_v1 import actual_need, after_dispatch

NS = 1000000
SCHEMA = FIXED_COST['schema']
FIELDS = set(FIXED_COST)

class BudgetExpired(BaseException):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def require(ok, code, message):
    if not ok:
        raise OwnerRejected(code, message)

def freeze(x):
    return json.loads(wire(x))

def validate_policy(policy):
    policy = freeze(policy)
    require(wire(policy) == wire(FIXED_COST), 'E_WSP_COST_POLICY',
            'new exact native/fresh-child/inverse cost contract required')
    return policy

class _CostRawOwner(PagedF32Owner):
    def _page(self, mode, lease, before, edits):
        return self.cost_owner._page(mode, lease, before, edits)

    def raw_page(self, mode, lease, before, edits):
        return super()._page(mode, lease, before, edits)

    def _finish(self, key, original, result, updated=None):
        self.cost_owner._checkpoint()
        return super()._finish(key, original, result, updated)

    def _unknown(self, key):
        # A late host signal must not overwrite an already committed complete result.
        self.db.execute("UPDATE operations SET phase='unknown' WHERE request_key=? AND phase!='complete'", (key,))

class NativeFreshCostOwner:
    """Main-thread synchronous consumer with one persistent whole-object cost owner.

    Page native caps are conservatively charged before dispatch. Measured native
    CPU is separately retained and never inferred from absence. A process death
    leaves the entire remaining host phase reservation unknown, not refunded.
    Old v4 source, HIA profiles, ABI checks and code lease authority are unchanged.
    """
    def __init__(self, database, backend, *, quality_validator, cost_contract):
        self.policy = validate_policy(cost_contract)
        self.contract_id = sha256(wire(self.policy)).hexdigest()
        self.backend = backend
        self.raw = self._make_raw_owner(database, backend, quality_validator=quality_validator)
        self.raw.cost_owner = self
        self.db = self.raw.db
        if (self.db.execute('SELECT 1 FROM head').fetchone()
                and not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cost_meta'").fetchone()):
            self.raw.close()
            raise OwnerRejected('E_WSP_COST_POLICY', 'legacy owner needs a separate versioned namespace')
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS cost_meta(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS cost_transactions(stage_key TEXT PRIMARY KEY,
              status TEXT NOT NULL, body TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS cost_phase_operations(request_key TEXT PRIMARY KEY,
              request_sha256 TEXT NOT NULL, stage_key TEXT NOT NULL, phase TEXT NOT NULL,
              error_code TEXT, error_message TEXT);
          CREATE UNIQUE INDEX IF NOT EXISTS cost_one_active
              ON cost_transactions((1)) WHERE status!='complete';
        """)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row = self.db.execute('SELECT body FROM cost_meta WHERE id=1').fetchone()
            if row is None:
                require(not self.db.execute('SELECT 1 FROM head').fetchone(),
                        'E_WSP_COST_POLICY', 'legacy owner needs a separate versioned namespace')
                self.db.execute('INSERT INTO cost_meta VALUES(1,?)', (wire(self.policy).decode(),))
            else:
                require(row['body'].encode() == wire(self.policy),
                        'E_WSP_COST_POLICY', 'reopen cannot replace the persisted cost contract')
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        self._phase = None

    def _make_raw_owner(self, database, backend, *, quality_validator):
        return _CostRawOwner(database, backend, quality_validator=quality_validator)

    def _planning_word_count(self, expected):
        return expected['byte_length']//4

    def close(self):
        self.raw.close()

    def inspect(self):
        return self.raw.inspect()

    def read(self, ref):
        return self.raw.read(ref)

    def initialize(self, artifact, tensor_binding):
        binding = freeze(tensor_binding)
        require('transaction_cost_contract' not in binding and 'transaction_cost_contract_id' not in binding,
                'E_WSP_COST_POLICY', 'cost contract comes from the pinned owner configuration')
        binding['transaction_cost_contract'] = self.policy
        binding['transaction_cost_contract_id'] = self.contract_id
        return self.raw.initialize(artifact, binding)

    def _boot(self):
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()

    def _now(self):
        return time.monotonic_ns()

    def _body(self, stage):
        row = self.db.execute('SELECT body FROM cost_transactions WHERE stage_key=?', (stage,)).fetchone()
        require(row is not None, 'E_WSP_COST_MISSING', 'original transaction cost owner is absent')
        return json.loads(row['body'])

    def budget_status(self, stage):
        result = self._body(stage)
        if result['phase'] == 'running':
            result['execution_observation'] = 'reserved_or_unknown; no resume authority'
        return result

    def _save(self, body):
        self.db.execute('UPDATE cost_transactions SET status=?,body=? WHERE stage_key=?',
                        (body['status'], wire(body).decode(), body['stage_key']))

    def _cost_replay(self, key, request):
        row = self.db.execute('SELECT * FROM cost_phase_operations WHERE request_key=?', (key,)).fetchone()
        if row is None:
            return
        require(row['request_sha256'] == sha256(wire(request)).hexdigest(),
                'E_WSP_REQUEST_CONFLICT', 'phase key binds different request bytes')
        if row['phase'] == 'complete_error':
            raise OwnerRejected(row['error_code'], row['error_message'])
        raise OwnerRejected('E_WSP_COST_UNKNOWN', 'original cost phase is retained; no effect replay')

    def _plan(self, expected, edits, mode):
        pages = self.raw._plan(edits, self._planning_word_count(expected))
        count = len(pages)
        calls = len(edits) if mode == 'scalar' else count
        # Reserve both forward and complete inverse before the first effect.
        native_cpu_ns = (2*count*math.ceil(self.policy['per_page_wall_ms']/1000)
                         + math.ceil(self.policy['preflight_wall_cap_ms']/1000))*1000000000
        require(2*count <= self.policy['max_pages'] and 2*calls+1 <= self.policy['max_native_calls'],
                'E_WSP_COST_PREFLIGHT', 'complete write set plus inverse exceeds page/call contract')
        require(native_cpu_ns+(self.policy['max_host_cpu_ms']+self.policy['quality_cpu_cap_ms'])*NS <= self.policy['max_total_cpu_ms']*NS,
                'E_WSP_COST_PREFLIGHT', 'native plus fresh-child hard CPU caps and host budget exceed total CPU contract')
        require(2*count*self.policy['per_page_wall_ms']+self.policy['preflight_wall_cap_ms']
                +self.policy['quality_wall_cap_ms']
                +self.policy['quality_kill_grace_ms']+self.policy['quality_tail_reserve_ms']
                <= self.policy['max_total_wall_ms'],
                'E_WSP_COST_PREFLIGHT', 'complete native/quality/termination/tail reservation exceeds total wall contract')
        return count, calls, native_cpu_ns

    def _start(self, stage, key, request, expected, *, kind, plan=None, lease=None, mode=None):
        require(threading.current_thread() is threading.main_thread(),
                'E_WSP_COST_THREAD', 'host CPU/wall watchdog requires a dedicated main-thread consumer')
        require(self._phase is None, 'E_WSP_COST_BUSY', 'one synchronous cost phase per owner')
        require(not signal.getitimer(signal.ITIMER_REAL)[0] and not signal.getitimer(signal.ITIMER_PROF)[0],
                'E_WSP_COST_TIMER', 'existing process timers cannot be overwritten')
        self.db.execute('BEGIN IMMEDIATE')
        error = None
        try:
            self._cost_replay(key, request)
            head = self.inspect()
            require(wire(head) == wire(expected), 'E_WSP_STALE', 'full parameter head differs')
            require(head['reservation'] is None, 'E_WSP_BUSY', 'parameter owner is reserved')
            binding = head['tensor_binding']
            require(binding.get('transaction_cost_contract_id') == self.contract_id
                    and wire(binding.get('transaction_cost_contract')) == wire(self.policy),
                    'E_WSP_COST_POLICY', 'head and persisted cost policy differ')
            now, boot = self._now(), self._boot()
            if kind == 'forward':
                require(head['state'] == 'ready', 'E_WSP_BUSY', 'quality is pending')
                require(not self.db.execute("SELECT 1 FROM cost_transactions WHERE status!='complete'").fetchone(),
                        'E_WSP_COST_UNKNOWN', 'original cost reservation remains active or unknown')
                require(not self.db.execute('SELECT 1 FROM cost_transactions WHERE stage_key=?', (stage,)).fetchone(),
                        'E_WSP_REQUEST_CONFLICT', 'cost key is already retained')
                body = {'schema': 'hepta.wsp.native-preflight-transaction-cost-owner.v13', 'stage_key': stage,
                    'contract_id': self.contract_id, 'request_sha256': sha256(wire(request)).hexdigest(),
                    'parent_head_sha256': sha256(wire(expected)).hexdigest(), 'parent_artifact': expected['artifact'],
                    'lease_sha256': sha256(wire(lease)).hexdigest(), 'mode': mode,
                    'planned_forward_pages': plan[0], 'planned_forward_calls': plan[1],
                    'planned_native_cpu_cap_ns': plan[2],
                    'preflight_binding': self.native_preflight.binding,
                    'preflight_calls_charged': 0, 'preflight_passed': None,
                    'preflight_result_artifact': None,
                    'planned_quality_cpu_cap_ns': self.policy['quality_cpu_cap_ms']*NS,
                    'quality_cpu_charged_ns': 0, 'quality_calls': [], 'boot_id': boot,
                    'started_monotonic_ns': now, 'deadline_monotonic_ns': now+self.policy['max_total_wall_ms']*NS,
                    'host_spent_ns': 0, 'host_reserved_ns': 0, 'native_cpu_charged_ns': 0,
                    'pages_charged': 0, 'native_calls_charged': 0,
                    'status': 'active', 'phase': 'idle', 'current_operation': None, 'calls': [], 'phases': []}
                self.db.execute('INSERT INTO cost_transactions VALUES(?,?,?)', (stage, 'active', wire(body).decode()))
            else:
                require(head['state'] == 'quality_pending' and head['pending_stage'] == stage,
                        'E_WSP_STAGE', 'decision does not bind the original pending stage')
                body = self._body(stage)
                require(body['status'] == 'active' and body['phase'] == 'idle',
                        'E_WSP_COST_UNKNOWN', 'original cost phase is reserved or unknown')
                require(wire(body['parent_artifact']) == wire(head['artifact']),
                        'E_WSP_COST_BINDING', 'cost owner binds another complete parent')
            if body['boot_id'] != boot:
                error = 'E_WSP_COST_CLOCK_EPOCH'
            elif now >= body['deadline_monotonic_ns']:
                error = 'E_WSP_COST_WALL'
            elif body['host_spent_ns']+self.policy['host_cleanup_cpu_ms']*NS >= self.policy['max_host_cpu_ms']*NS:
                error = 'E_WSP_COST_HOST_CPU'
            if error:
                body.update(status='unknown', phase='blocked', blocked_code=error)
                self._save(body)
            else:
                remaining = self.policy['max_host_cpu_ms']*NS-body['host_spent_ns']
                require(kind in ('forward', 'quality', 'inverse'), 'E_WSP_COST_PHASE', 'fixed three-phase trial')
                work_limit = min(remaining-self.policy['host_cleanup_cpu_ms']*NS,
                                 self.policy[kind+'_host_cpu_ms']*NS)
                body.update(phase='running', phase_kind=kind, current_operation=key,
                            phase_started_ns=now, host_reserved_ns=remaining,
                            host_work_limit_ns=work_limit, phase_pages=0, phase_calls=0)
                self._save(body)
                self.db.execute('INSERT INTO cost_phase_operations VALUES(?,?,?,\'intent\',NULL,NULL)',
                    (key, sha256(wire(request)).hexdigest(), stage))
            self.db.execute('COMMIT')
        except BaseException:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise
        if error:
            raise OwnerRejected(error, 'original cost epoch expired; no fresh execution authority')
        self._phase = {'stage': stage, 'key': key, 'cpu_start_ns': self._entry_cpu_ns,
                       'host_limit_ns': work_limit, 'deadline_ns': body['deadline_monotonic_ns'], 'boot': boot}

    def _checkpoint(self):
        require(self._phase is not None, 'E_WSP_COST_UNBOUND', 'operation has no cost owner')
        if self._boot() != self._phase['boot']:
            raise BudgetExpired('E_WSP_COST_CLOCK_EPOCH')
        if self._now() >= self._phase['deadline_ns']:
            raise BudgetExpired('E_WSP_COST_WALL')
        if time.process_time_ns()-self._phase['cpu_start_ns'] >= self._phase['host_limit_ns']:
            raise BudgetExpired('E_WSP_COST_HOST_CPU')

    @contextmanager
    def _watchdog(self):
        self._checkpoint()
        owned = {signal.SIGALRM, signal.SIGPROF}
        original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        require(not (owned & original_mask) and not (owned & signal.sigpending()),
                'E_WSP_COST_TIMER', 'watchdog signals must be available')
        old = {sig: signal.getsignal(sig) for sig in owned}
        def stop(sig, _frame):
            raise BudgetExpired('E_WSP_COST_WALL' if sig == signal.SIGALRM else 'E_WSP_COST_HOST_CPU')
        signal.pthread_sigmask(signal.SIG_BLOCK, owned)
        try:
            signal.signal(signal.SIGALRM, stop)
            signal.signal(signal.SIGPROF, stop)
            wall = self._phase['deadline_ns']-self._now()
            cpu = self._phase['host_limit_ns']-(time.process_time_ns()-self._phase['cpu_start_ns'])
            if wall <= 0 or cpu <= 0:
                raise BudgetExpired('E_WSP_COST_WALL' if wall <= 0 else 'E_WSP_COST_HOST_CPU')
            signal.setitimer(signal.ITIMER_REAL, wall/1e9)
            signal.setitimer(signal.ITIMER_PROF, cpu/1e9)
            signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
            yield
        finally:
            signal.pthread_sigmask(signal.SIG_BLOCK, owned)
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.setitimer(signal.ITIMER_PROF, 0)
            while owned & signal.sigpending():
                signal.sigtimedwait(owned, 0)
            for sig, handler in old.items():
                signal.signal(sig, handler)
            signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)


    def _preflight(self, before, edits, scope):
        """One actual norm call, charged in the original whole transaction."""
        self._checkpoint()
        bound = self.native_preflight.bind_request(before, edits, scope)
        stage = self._phase['stage']
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(stage)
            require(body['phase'] == 'running' and body['phase_kind'] == 'forward'
                    and body['current_operation'] == self._phase['key']
                    and body['pages_charged'] == body['native_calls_charged'] == 0
                    and body['preflight_calls_charged'] == 0 and not body['calls']
                    and not body['quality_calls']
                    and wire(bound['binding']) == wire(body['preflight_binding']),
                    'E_V13_PREFLIGHT_REPLAY', 'one preflight under the original whole reservation')
            cap = self.policy['preflight_wall_cap_ms']
            required = (cap + 2*body['planned_forward_pages']*self.policy['per_page_wall_ms']
                        + self.policy['quality_wall_cap_ms'] + self.policy['quality_kill_grace_ms']
                        + self.policy['quality_tail_reserve_ms'])
            require(body['deadline_monotonic_ns']-self._now() >= required*NS,
                    'E_V13_PREFLIGHT_RESERVE', 'full preflight/forward/fresh/inverse wall still reserved')
            cpu_cap = math.ceil(cap/1000)*1000000000
            require(self.policy['max_preflight_calls'] == 1
                    and cpu_cap <= body['planned_native_cpu_cap_ns'],
                    'E_V13_PREFLIGHT_RESERVE', 'fixed separate native cap')
            body['preflight_calls_charged'] = 1
            body['native_calls_charged'] = 1
            body['native_cpu_charged_ns'] += cpu_cap
            body['calls'].append({
                'sequence': 0, 'phase': 'preflight', 'operation': self._phase['key'],
                'planned_native_calls': 1, 'parameter_pages': 0,
                'timeout_ms_upper_bound': cap, 'native_cpu_cap_charged_ns': cpu_cap,
                'input': bound['input'], 'binding_sha256': sha256(wire(bound['binding'])).hexdigest(),
                'outcome': 'intent', 'actual_cpu_ns': None, 'actual_native_calls': None})
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        log_before = len(self.backend.log)
        with self.backend.limited(cap):
            result = self.native_preflight.invoke_once()
        self._checkpoint()
        actual_need(len(self.backend.log) == log_before+1, 'one actual native preflight receipt')
        native = self.backend.log[-1]
        actual_need(native.get('native_calls') == 1 and native.get('termination_confirmed') is True
                    and native.get('status') == 'returned'
                    and wire(result['binding']) == wire(bound['binding'])
                    and result['complete_image'] == bound['input']
                    and type(result['gate']['passed']) is bool,
                    'same owner complete preflight result')
        raw = wire(result)
        artifact = after_dispatch(self.backend.put, raw, 'wsp-v13-actual-native-preflight',
            {'stage_key': stage, 'binding_sha256': sha256(wire(bound['binding'])).hexdigest()})
        actual_need(after_dispatch(self.backend.read, artifact) == raw, 'full retained native preflight record')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(stage)
            call = body['calls'][0]
            require(call['outcome'] == 'intent' and call['phase'] == 'preflight'
                    and body['current_operation'] == self._phase['key'],
                    'E_V13_PREFLIGHT_RECEIPT', 'original preflight intent retained once')
            call.update(outcome='complete', actual_cpu_ns=native.get('child_cpu_ns'),
                        actual_native_calls=1, native_receipt=native, preflight_artifact=artifact)
            body['preflight_passed'] = result['gate']['passed']
            body['preflight_result_artifact'] = artifact
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        if result['gate']['passed'] is not True:
            raise OwnerRejected('E_V13_NATIVE_PREFLIGHT_REJECTED',
                                'actual preflight rejected before parameter or quality dispatch')
        return {'artifact': artifact, 'gate': result['gate'],
                'complete_input': bound['input'], 'center_binding': 'host-original-E6',
                'native_call_charged_in_same_owner': True}

    def _page(self, mode, lease, before, edits):
        self._checkpoint()
        stage = self._phase['stage']
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(stage)
            require(body['phase'] == 'running' and body['current_operation'] == self._phase['key']
                    and body['mode'] == mode and body['lease_sha256'] == sha256(wire(lease)).hexdigest(),
                    'E_WSP_COST_BINDING', 'native invocation changed cost phase or code lease')
            require(body['preflight_calls_charged'] == 1 and body['preflight_passed'] is True
                    and body['calls'][0]['phase'] == 'preflight'
                    and body['calls'][0]['outcome'] == 'complete'
                    and body['preflight_result_artifact'] is not None,
                    'E_V13_PREFLIGHT_REQUIRED', 'same transaction actual native preflight before any parameter page')
            calls = len(edits) if mode == 'scalar' else 1
            remaining_ms = (body['deadline_monotonic_ns']-self._now())//NS
            cap = min(self.policy['per_page_wall_ms'], remaining_ms-self.policy['cleanup_reserve_ms'])
            if cap < 1:
                raise BudgetExpired('E_WSP_COST_WALL')
            cpu_cap = math.ceil(cap/1000)*1000000000
            require(body['phase_pages'] < body['planned_forward_pages']
                    and body['phase_calls']+calls <= body['planned_forward_calls']
                    and body['pages_charged']+1 <= self.policy['max_pages']
                    and body['native_calls_charged']+calls <= self.policy['max_native_calls']
                    and body['native_cpu_charged_ns']+cpu_cap <= body['planned_native_cpu_cap_ns'],
                    'E_WSP_COST_EXHAUSTED', 'native reservation cannot be renewed')
            sequence = len(body['calls'])
            body['calls'].append({'sequence': sequence, 'phase': body['phase_kind'],
                'operation': self._phase['key'], 'planned_native_calls': calls,
                'timeout_ms_upper_bound': cap, 'native_cpu_cap_charged_ns': cpu_cap,
                'outcome': 'intent', 'actual_cpu_ns': None, 'actual_native_calls': None})
            body['pages_charged'] += 1
            body['native_calls_charged'] += calls
            body['phase_pages'] += 1
            body['phase_calls'] += calls
            body['native_cpu_charged_ns'] += cpu_cap
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        log_before = len(self.backend.log)
        with self.backend.limited(cap):
            output = self.raw.raw_page(mode, lease, before, edits)
        self._checkpoint()
        require(len(self.backend.log) == log_before+1, 'E_WSP_COST_RECEIPT', 'one native page receipt required')
        native = self.backend.log[-1]
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(stage)
            call = body['calls'][sequence]
            require(call['outcome'] == 'intent', 'E_WSP_COST_RECEIPT', 'call receipt already completed')
            call.update(outcome='complete', actual_cpu_ns=native.get('child_cpu_ns'),
                        actual_native_calls=native.get('native_calls'), native_receipt=native)
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return output

    def _finish_phase(self, reply, error):
        phase = self._phase
        if phase is None:
            return
        elapsed_cpu = max(0, time.process_time_ns()-phase['cpu_start_ns'])
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(phase['stage'])
            require(body['phase'] == 'running' and body['current_operation'] == phase['key'],
                    'E_WSP_COST_BINDING', 'cost phase publication conflict')
            operation = self.db.execute('SELECT phase FROM operations WHERE request_key=?', (phase['key'],)).fetchone()
            unresolved_effect = operation is not None and operation['phase'] != 'complete'
            known = error is None or (isinstance(error, OwnerRejected) and not unresolved_effect)
            body['phases'].append({'operation': phase['key'], 'kind': body['phase_kind'],
                'host_cpu_ns': elapsed_cpu, 'ended_monotonic_ns': self._now(),
                'error': None if error is None else getattr(error, 'code', type(error).__name__),
                'remaining_host_reservation_released': known})
            body['host_spent_ns'] += elapsed_cpu
            body['observed_host_cpu_overrun_ns'] = max(0, body['host_spent_ns']-self.policy['max_host_cpu_ms']*NS)
            body['observed_wall_overrun_ns'] = max(0, self._now()-body['deadline_monotonic_ns'])
            if known:
                body['host_reserved_ns'] = 0
                body['phase'] = 'idle'
                body['current_operation'] = None
                if (reply is not None and reply.get('status') not in ('staged', 'quality_complete')) or (reply is None and body['phase_kind'] == 'forward' and operation is None):
                    body['status'] = 'complete'
            else:
                body['status'] = 'unknown'
                body['phase'] = 'unknown'
                body['host_reserved_ns'] = max(0, body['host_reserved_ns']-elapsed_cpu)
            self._save(body)
            phase_status = ('complete_success' if error is None else 'complete_error') if known else 'unknown'
            self.db.execute('UPDATE cost_phase_operations SET phase=?,error_code=?,error_message=? WHERE request_key=?',
                (phase_status, None if error is None else getattr(error, 'code', type(error).__name__),
                 None if error is None else str(error), phase['key']))
            self.db.execute('COMMIT')
        except BaseException:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise
        finally:
            self._phase = None


    def _quality_intent(self, context, producer_identity):
        """Persist the entire child cap before Popen; never reserve it twice."""
        self._checkpoint()
        require(self._phase is not None, 'E_WSP_COST_UNBOUND', 'one original quality phase')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(self._phase['stage'])
            require(body['phase'] == 'running' and body['phase_kind'] == 'quality'
                    and body['current_operation'] == self._phase['key']
                    and not body['quality_calls'] and body['quality_cpu_charged_ns'] == 0,
                    'E_WSP_QUALITY_REPLAY', 'one fresh child in the original transaction only')
            required_ms = self.policy['quality_wall_cap_ms']+self.policy['quality_kill_grace_ms']+self.policy['quality_tail_reserve_ms']
            require(body['deadline_monotonic_ns']-self._now() >= required_ms*NS,
                    'E_WSP_QUALITY_RESERVE', 'child plus original inverse/cleanup wall must remain')
            cap = self.policy['quality_cpu_cap_ms']*NS
            require(body['planned_native_cpu_cap_ns']+cap+self.policy['max_host_cpu_ms']*NS
                    <= self.policy['max_total_cpu_ms']*NS,
                    'E_WSP_QUALITY_RESERVE', 'whole transaction hard CPU caps')
            body['quality_cpu_charged_ns'] = cap
            body['quality_calls'].append({'sequence': 0, 'outcome': 'intent',
                'context_sha256': sha256(wire(context)).hexdigest(),
                'producer_identity': freeze(producer_identity), 'hard_cpu_cap_charged_ns': cap,
                'wall_cap_ms': self.policy['quality_wall_cap_ms'],
                'termination_grace_ms': self.policy['quality_kill_grace_ms'],
                'original_operation': self._phase['key'], 'actual': None})
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def _quality_receipt(self, context, receipt):
        self._checkpoint()
        require(receipt.get('termination_confirmed') is True,
                'E_WSP_QUALITY_UNKNOWN', 'unconfirmed child cannot authorize an inverse')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            body = self._body(self._phase['stage'])
            require(len(body['quality_calls']) == 1
                    and body['quality_calls'][0]['outcome'] == 'intent'
                    and body['quality_calls'][0]['context_sha256'] == sha256(wire(context)).hexdigest(),
                    'E_WSP_QUALITY_RECEIPT', 'receipt binds the sole retained quality intent')
            body['quality_calls'][0].update(outcome='complete', actual=freeze(receipt))
            self._save(body)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode):
        self._entry_cpu_ns = time.process_time_ns()
        expected, lease, edits, digest, mode = freeze([expected, lease, edits, candidate_sha256, mode])
        request = {'action': 'f32-paged-stage-v1', 'expected': expected, 'lease': lease,
                   'edits': edits, 'candidate_sha256': digest, 'mode': mode}
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        require(mode in ('scalar', 'buffer'), 'E_WSP_MODE', 'unknown native mode')
        plan = self._plan(expected, edits, mode)
        self._start(key, key, request, expected, kind='forward', plan=plan, lease=lease, mode=mode)
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.stage(key, expected, lease, edits, candidate_sha256=digest, mode=mode)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)

    def decide(self, key, expected, decision_artifact):
        self._entry_cpu_ns = time.process_time_ns()
        expected, decision_artifact = freeze([expected, decision_artifact])
        request = {'action': 'f32-paged-decide-v1', 'expected': expected, 'decision_artifact': decision_artifact}
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        stage = expected.get('pending_stage')
        self._start(stage, key, request, expected, kind='inverse_or_quality')
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.decide(key, expected, decision_artifact)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)
