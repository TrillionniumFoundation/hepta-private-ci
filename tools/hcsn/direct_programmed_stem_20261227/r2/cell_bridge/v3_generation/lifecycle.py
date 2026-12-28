"""Local exclusive-owner lifecycle; new canonical journals, never definition migration.

The lock coordinates callers of this host only. It is not remote authentication
or protection against another process bypassing this host and editing the DB.
"""

from contextlib import contextmanager
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
import uuid

from ... import provider as p

PREFIX = 'tools.hcsn.direct_programmed_stem_20261227.r2.'


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seal(value):
    return dict(body=value, digest=p.journal.digest(value))


def unseal(path):
    value = p.strict_json(Path(path).read_bytes())
    require(set(value) == {'body', 'digest'} and p.journal.digest(value['body']) == value['digest'],
            'host record integrity mismatch')
    return value['body']


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with temporary.open('xb') as stream:
        stream.write((p.journal.canonical(seal(value)) + '\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def protected_state(state):
    session = {k: state['session'][k] for k in
               ('schema', 'scope', 'revision', 'posterior', 'internal_time', 'log_evidence')}
    return dict(contract=state['contract'], protected_digest=state['skill']['protected_digest'],
                event_weights=state['skill']['event_weights'], prediction_weights=state['skill']['prediction_weights'],
                session=session, **{k: state[k] for k in
                    ('spent_utility_exact', 'last_cost', 'episode_budget', 'profile_mismatches')})


class LifecycleHost:
    def __init__(self, repo, executable, database, scope_name, directory):
        self.repo, self.executable, self.database = map(lambda x: Path(x).resolve(), (repo, executable, database))
        self.root = Path(directory).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.name = scope_name
        self.scope = dict(principal='local-provider', run=scope_name, cell='shared')
        self.manifest = self.root / 'lifecycle.json'

    @contextmanager
    def locked(self):
        with (self.root / 'host.lock').open('ab') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def snapshot(self):
        provider = p.Provider(self.database)
        try:
            result = provider.store.read(self.scope)
            p._restore(result['state'], self.scope)
            return result
        finally:
            provider.close()

    def load(self, allow_pending=False):
        m = unseal(self.manifest)
        require(m['scope'] == self.scope and m['database'] == str(self.database), 'host scope or DB changed')
        require(m['executable_sha256'] == sha(self.executable), 'native executable identity changed')
        require(m['host_source_sha256'] == sha(__file__), 'lifecycle source identity changed')
        require(m['provider_contract_digest'] == p.journal.digest(p.source_contract()), 'provider source identity changed')
        require(allow_pending or m['phase'] == 'active', 'handoff pending; read-only reconciliation required')
        for old in m['retired']:
            require(self.owner_files(old['configuration']) == old['files'], 'retired owner bytes changed')
        for record in m['handoffs']:
            require(sha(record['path']) == record['sha256'], 'handoff manifest bytes changed')
        return m

    def native(self, cfg, name, expected=0):
        directory = self.root / 'native_calls' / (name + '-' + uuid.uuid4().hex)
        directory.mkdir(parents=True)
        path = directory / 'configuration.json'
        path.write_text(p.journal.canonical(cfg) + '\n')
        env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run([str(self.executable), str(path)], cwd=self.repo, env=env,
                                text=True, capture_output=True, timeout=90)
        (directory / 'stdout.txt').write_text(result.stdout)
        (directory / 'stderr.txt').write_text(result.stderr)
        write(directory / 'exit.json', dict(exit_code=result.returncode, expected=expected))
        require(result.returncode == expected, f'native {name}: {result.returncode}: {result.stderr}')
        if expected == 1:
            return dict(rejected=True, error=result.stderr, physical_calls=0)
        return p.strict_json(result.stdout)

    @staticmethod
    def owner_files(cfg):
        root = Path(cfg['state_dir'])
        return {name: sha(root / name) for name in ('owner.bin', 'witness.bin')}

    def configuration(self, state, frontier, epoch):
        return dict(provider_scope=self.name, model_identity=state['model_identity'], generation=state['generation'],
                    source_frontier=frontier, writer_epoch=epoch,
                    state_dir=str(self.root / 'owners' / ('generation-' + str(state['generation']))),
                    provider_cwd=str(self.repo), provider_argv=['python3', '-m', PREFIX +
                    'cell_bridge.v2.measure_provider', '--db', str(self.database), '--scope', self.name, '--bridge'])

    def initialize(self, budget_q24):
        with self.locked():
            require(not self.manifest.exists(), 'host already initialized')
            provider = p.Provider(self.database)
            try:
                provider.initialize(self.scope, budget_q24=budget_q24)
            finally:
                provider.close()
            current = self.snapshot()
            state = current['state']
            frontier = p.journal.digest(dict(schema='hcsn.local-source-frontier.v3', scope=self.scope,
                contract=state['contract'], protected_digest=state['skill']['protected_digest']))
            cfg = self.configuration(state, frontier, 1)
            initialized = self.native(dict(cfg, mode='initialize'), 'initialize')
            manifest = dict(schema='hcsn.cell-owner-lifecycle.v3', phase='active', revision=1,
                scope=self.scope, database=str(self.database), executable_sha256=sha(self.executable),
                host_source_sha256=sha(__file__), provider_contract_digest=p.journal.digest(p.source_contract()),
                protected_digest=state['skill']['protected_digest'], source_frontier=frontier,
                active=cfg, retired=[], handoffs=[], cancelled_handoffs=[], owner_initialization=initialized)
            write(self.manifest, manifest)
            return manifest

    def replay(self, operation_id):
        with self.locked():
            self.load(allow_pending=True)
            original = unseal(self.root / 'operations' / (p.journal.digest(operation_id) + '.json'))
            require(original['configuration']['operation_id'] == operation_id and 'result' in original,
                    'operation has no committed result')
            cfg, committed = original['configuration'], original['result']
            files = self.owner_files(cfg)
            result = self.native(dict(cfg, mode='read-only-replay',
                semantic_request_digest=committed['receipt']['semantic_request_digest']), 'replay')
            require(result['receipt'] == committed['receipt'], 'canonical replay changed original receipt')
            require(result['generation'] == cfg['generation'] and self.owner_files(cfg) == files,
                    'read-only replay changed generation or bytes')
            return result

    def dispatch(self, operation_id, input_q24, expected_generation, fault=False):
        with self.locked():
            m = self.load()
            require(type(expected_generation) is int and expected_generation >= 1, 'generation requires a positive integer')
            require(expected_generation == m['active']['generation'], 'retired generation cannot dispatch')
            path = self.root / 'operations' / (p.journal.digest(operation_id) + '.json')
            require(not path.exists(), 'operation already recorded; use original-result replay')
            current = self.snapshot()
            cfg = copy.deepcopy(m['active'])
            require((current['generation'], current['state']['model_identity']) ==
                    (cfg['generation'], cfg['model_identity']), 'provider publication differs from active owner')
            now = time.monotonic_ns() // 1000
            cfg.update(operation_id=operation_id, input_q24=input_q24, allowed=[True, True, True],
                       monotonic_micros=now, deadline_micros=now+240_000_000,
                       expected_revision=current['revision'], mode='fault-after-record' if fault else 'run')
            write(path, dict(configuration=cfg))
            result = self.native(cfg, 'dispatch', 73 if fault else 0)
            write(path, dict(configuration=cfg, **({} if fault else {'result': result})))
            return result

    def propose_cost(self, coefficients, request_id):
        with self.locked():
            m = self.load()
            view = self.native(dict(m['active'], mode='inspect'), 'proposal-view')
            require(view['pending'] is None, 'pending admission prevents cost publication')
            current = self.snapshot()
            require((current['generation'], current['state']['model_identity']) ==
                    (m['active']['generation'], m['active']['model_identity']), 'stale active owner')
            request = dict(op='propose_cost', request_id=request_id, expected_revision=current['revision'],
                           expected_generation=current['generation'], payload=dict(coefficients=coefficients))
            provider = p.Provider(self.database)
            try:
                return provider.mutate(request, self.scope)
            finally:
                provider.close()

    def handoff(self, operation, payload, request_id, fault_after_publish=False, fault_after_initialize=False):
        require(operation in ('adopt', 'rollback'), 'handoff requires adopt or rollback')
        with self.locked():
            m = self.load(allow_pending=True)
            for reference in m['handoffs']:
                original = unseal(reference['path'])
                request = original['publication_request']
                if request['request_id'] == request_id:
                    require(p.journal.canonical([request['op'], request['payload']]) ==
                            p.journal.canonical([operation, payload]), 'handoff request identity conflict')
                    return original
            require(m['phase'] == 'active', 'handoff pending; read-only reconciliation required')
            view = self.native(dict(m['active'], mode='inspect'), 'handoff-view')
            require(view['pending'] is None, 'pending admission prevents owner retirement')
            current = self.snapshot()
            require((current['generation'], current['state']['model_identity']) ==
                    (m['active']['generation'], m['active']['model_identity']), 'stale active owner')
            require(current['state']['skill']['protected_digest'] == m['protected_digest'], 'protected state changed')
            request = dict(op=operation, request_id=request_id, expected_revision=current['revision'],
                           expected_generation=current['generation'], payload=payload)
            intent = dict(old_configuration=m['active'], old_owner_view=view,
                          old_files=self.owner_files(m['active']), before=current, request=request)
            m.update(phase='handoff_pending', intent=intent)
            write(self.manifest, m)
            provider = p.Provider(self.database)
            try:
                provider.mutate(request, self.scope)
            finally:
                provider.close()
            if fault_after_publish:
                os._exit(74)
            return self._finish(m, fault_after_initialize=fault_after_initialize)

    def _finish(self, m, fault_after_initialize=False):
        """Internal transition; the caller must hold this host's exclusive lock."""
        intent = m['intent']
        before, current = intent['before'], self.snapshot()
        require(current['generation'] == before['generation']+1 and
                current['revision'] == before['revision']+1, 'unexpected provider publication head')
        require(protected_state(current['state']) == protected_state(before['state']),
                'handoff changed protected physical state or historical cost')
        old = intent['old_configuration']
        require(self.owner_files(old) == intent['old_files'], 'old owner changed during handoff')
        view = self.native(dict(old, mode='inspect'), 'finish-view')
        require(view == intent['old_owner_view'] and view['pending'] is None, 'old owner is no longer quiescent')
        cfg = self.configuration(current['state'], m['source_frontier'], old['writer_epoch']+1)
        initialized = self.native(dict(cfg, mode='initialize'), 'successor-initialize')
        require(initialized['owner_revision'] == 0 and initialized['checkpoint_digest'] is None,
                'successor reused old sparse checkpoint')
        if fault_after_initialize:
            os._exit(75)
        handoff = dict(schema='hcsn.cell-owner-handoff.v3', publication_request=intent['request'],
            before_head=before['head_digest'], after_head=current['head_digest'],
            source_frontier=m['source_frontier'], protected_state_digest=p.journal.digest(protected_state(current['state'])),
            old_configuration=old, old_owner_view=view, old_files=intent['old_files'],
            new_configuration=cfg, new_owner_initialization=initialized,
            provider_state_preserved=True, historical_cost_preserved=True, sparse_checkpoint_transferred=False)
        path = self.root / 'handoffs' / ('generation-' + str(current['generation']) + '.json')
        write(path, handoff)
        m['retired'].append(dict(configuration=old, files=intent['old_files']))
        m['handoffs'].append(dict(path=str(path), sha256=sha(path)))
        m.update(phase='active', revision=m['revision']+1, active=cfg, owner_initialization=initialized)
        del m['intent']
        write(self.manifest, m)
        return handoff

    def reconcile(self):
        """Inspect the exact original publication; never execute an absent mutation."""
        with self.locked():
            m = self.load(allow_pending=True)
            require(m['phase'] == 'handoff_pending', 'no pending handoff')
            request = m['intent']['request']
            connection = sqlite3.connect(self.database.as_uri()+'?mode=ro', uri=True)
            try:
                row = connection.execute('SELECT request_digest,record_json,record_digest FROM events WHERE scope=? AND request_id=?',
                    (p.journal.scope_key(self.scope), request['request_id'])).fetchone()
            finally:
                connection.close()
            if row is None:
                intent = m['intent']
                require(self.snapshot() == intent['before'], 'absent publication but provider head changed')
                require(self.owner_files(intent['old_configuration']) == intent['old_files'], 'old owner changed during unpublished handoff')
                view = self.native(dict(intent['old_configuration'], mode='inspect'), 'cancel-unpublished-view')
                require(view == intent['old_owner_view'] and view['pending'] is None, 'old owner no longer quiescent')
                # Publication runs synchronously in this same host process, under
                # this host lock, with a local SQLite transaction. Once that
                # process has returned or exited, no remote request can commit
                # later. This cancellation rule is not for inference readback.
                m['cancelled_handoffs'].append(dict(request=intent['request'], before_head=intent['before']['head_digest']))
                m.update(phase='active', revision=m['revision']+1)
                del m['intent']
                write(self.manifest, m)
                return dict(found=False, executed=False, retained_handoff=False, active_generation=m['active']['generation'])
            record = p.strict_json(row[1])
            frozen_request = dict(payload=request, expected_revision=request['expected_revision'],
                                  expected_generation=request['expected_generation'])
            require(row[0] == p.journal.digest(frozen_request) and record['request'] == frozen_request and
                    p.journal.digest(record) == row[2], 'publication readback binding mismatch')
            current = self.snapshot()
            require(record['request_id'] == request['request_id'] and record['scope'] == self.scope and
                    record['revision'] == request['expected_revision']+1 and
                    current['revision'] == record['revision'] and current['head_digest'] == row[2] and
                    current['state'] == record['state'], 'original publication is not the current provider head')
            result = self._finish(m)
            return dict(found=True, executed=False, handoff=result)
