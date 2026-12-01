"""One fixed continuation slot after an authenticated, read-only 403 stop.

This is a new service-Create contract, not evidence that a 403 means absence.
The old journal is immutable.  A slot is spent even if its first fsync fails.
"""
from __future__ import annotations
import contextlib
import fcntl
import json
import os
from pathlib import Path
import stat

import dataset_transport as T
import private_dataset as P
from kaggle_transport import AdapterError, remember_secret

METHOD = 'hepta.dataset.server-create-only-continuation.v1'
SLOT = 'server_create_only_v1'
OLD_SOURCE = 'aede8bd03c148d0e96852191f6750327e9d7b80dc3ced8896bbe85bfc9719ebb'
ORIGINAL_NAMES = frozenset(('REQUEST.json', 'STATE.json',
    'INPUT_MANIFEST.original.json', 'ABSENCE.request.json', 'ABSENCE.error_response.bin'))
CREATE_FIELDS = frozenset(('owner_slug', 'slug', 'title', 'license_name',
    'is_private', 'files', 'description'))
ROUTES = frozenset(('introspect', 'blob_start', 'dataset_create',
    'dataset_get', 'dataset_list', 'dataset_download'))
ID_FIELDS = ('id', 'datasetId', 'dataset_id', 'datasetVersionNumber', 'versionNumber')


def require(ok, code, message):
    if not ok:
        raise AdapterError(code, message)


def private_directory(path):
    p = Path(path)
    st = p.lstat()
    require(p.is_absolute() and p.resolve(strict=True) == p
            and stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
            and st.st_uid == os.getuid() and not st.st_mode & 0o077,
            'PRIVATE_DIRECTORY', 'An existing owned private directory is required.')


def bounded_read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                and before.st_nlink == 1 and not before.st_mode & 0o077
                and 0 <= before.st_size <= cap, 'JOURNAL_FILE',
                'An owned, bounded, private, single-link regular file is required.')
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read(cap + 1)
        after = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(len(raw) == before.st_size and len(raw) <= cap
                and all(getattr(before, k) == getattr(after, k) for k in fields),
                'JOURNAL_CHANGED', 'Journal bytes changed during admission.')
        return raw
    finally:
        os.close(fd)


def validate_create(values):
    require(isinstance(values, dict) and set(values) == CREATE_FIELDS
            and values['is_private'] is True, 'CREATE_FIELDS',
            'Only a private new Dataset request with the exact fields is admitted.')
    require(isinstance(values['files'], list) and len(values['files']) == 6
            and all(isinstance(f, dict) and set(f) == {'token'}
                    and isinstance(f['token'], str)
                    and 1 <= len(f['token'].encode()) <= P.MAX_TOKEN
                    for f in values['files']), 'CREATE_FILES',
            'Exactly six completed whole-file blob tokens are required.')
    payload = T.sdk_payload('dataset_create', values)
    require(payload.get('isPrivate') is True, 'CREATE_PRIVATE',
            'The actual SDK wire request must explicitly require privacy.')
    for name in ID_FIELDS:
        require(name not in payload or (type(payload[name]) is int and payload[name] == 0),
                'CREATE_EXISTING_ID', 'Existing Dataset or version IDs are forbidden; only omitted or integer proto zero is allowed.')
    raw = P.canonical(payload)
    require(len(raw) <= P.MAX_RPC_REQUEST, 'CREATE_REQUEST_LIMIT',
            'The complete serialized request exceeds its fixed bound.')
    return raw


class ScopedTransport(T.DatasetTransport):
    """The formal entry cannot reach Version, Update, Delete, or a kernel RPC."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._blob_intents = None
        self._blob_index = 0
        self._create_values = None
        self._create_wire = None
        self._create_dispatched = False

    def arm_uploads(self, files):
        require(self._blob_intents is None and len(files) == 6,
                'UPLOAD_SCOPE', 'The six upload intents are admitted once, after the durable claim.')
        self._blob_intents = [dict(type='DATASET', name=f['name'],
            content_type='application/octet-stream', content_length=f['bytes']) for f in files]

    def arm_create(self, values):
        require(self._create_values is None and self._blob_index == 6,
                'CREATE_SCOPE', 'Create is armed once after the six upload starts.')
        self._create_wire = validate_create(values)
        self._create_values = P.canonical(values)

    def _request(self, action, values, *, mutation=False):
        require(action in ROUTES, 'FORBIDDEN_ROUTE',
                'This continuation has no Version, Update, Delete, or kernel route.')
        require(mutation is (action in ('blob_start', 'dataset_create')),
                'RPC_MUTATION_SCOPE', 'RPC mutation classification must match the fixed route.')
        if action == 'blob_start':
            require(self._blob_intents is not None and self._blob_index < 6
                    and values == self._blob_intents[self._blob_index],
                    'UPLOAD_SCOPE', 'Only the next frozen whole-file upload may be started.')
            self._blob_index += 1  # Any unknown response spends this ordinal.
        if action == 'dataset_create':
            require(not self._create_dispatched and self._create_values is not None
                    and P.canonical(values) == self._create_values
                    and validate_create(values) == self._create_wire,
                    'CREATE_ONCE', 'Create has already been spent or its frozen payload differs.')
            self._create_dispatched = True
        return super()._request(action, values, mutation=mutation)


class Continuation(P.DatasetManager):
    def __init__(self, transport, state_dir, *, source_sha256, original_pins):
        require(set(original_pins) == ORIGINAL_NAMES, 'ORIGINAL_CLOSURE',
                'All five original journal objects must be independently pinned.')
        super().__init__(transport, state_dir, source_sha256=source_sha256)
        self.original_pins = original_pins
        self._locked = False

    @contextlib.contextmanager
    def locked(self):
        fd = os.open(self.root / '.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            st = os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
                    and st.st_nlink == 1 and not st.st_mode & 0o077,
                    'PRIVATE_LOCK', 'The original account lock must remain private and owned.')
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise AdapterError('DATASET_BUSY', 'The original account journal is locked.') from None
            self._locked = True
            yield
        finally:
            self._locked = False
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def create(self, *args, **kwargs):
        raise AdapterError('LEGACY_CREATE_DISABLED', 'This entry cannot replay the original R3 create path.')

    def _original(self, key):
        require(self._locked and isinstance(key, str) and P.KEY.fullmatch(key),
                'REQUEST_LOCK', 'A valid original key under the account lock is required.')
        old_path = self.root / key
        private_directory(old_path)
        require(set(p.name for p in old_path.iterdir()) in
                (ORIGINAL_NAMES, ORIGINAL_NAMES | {SLOT}),
                'ORIGINAL_INVENTORY', 'The original transaction has an unexpected journal object.')
        raws = {}
        for name, pin in self.original_pins.items():
            raw = bounded_read(old_path / name, P.MAX_SAVED_REQUEST)
            require({'bytes': len(raw), 'sha256': P.digest(raw)} == pin,
                    'ORIGINAL_PIN', 'An original stopped journal object differs.')
            raws[name] = raw
        request = json.loads(raws['REQUEST.json'])
        state = json.loads(raws['STATE.json'])
        error_envelope = json.loads(raws['ABSENCE.error_response.bin'])
        require(isinstance(error_envelope, dict) and set(error_envelope) == {'error'}
                and isinstance(error_envelope['error'], dict)
                and set(error_envelope['error']) == {'code', 'message', 'status'},
                'ORIGINAL_ERROR_SCHEMA', 'The complete original HTTP error must have its exact nested envelope.')
        error = error_envelope['error']
        manifest = P.validate_manifest(raws['INPUT_MANIFEST.original.json'])
        require(request['source_sha256'] == OLD_SOURCE and request['request_id'] == key
                and request['manifest'] == manifest and len(manifest['files']) == 6
                and request['manifest_sha256'] == P.digest(raws['INPUT_MANIFEST.original.json']),
                'ORIGINAL_REQUEST', 'The exact old source, request and six whole inputs must agree.')
        account = request['account']
        require(account.get('authenticated') is True and account.get('method') == 'oauth'
                and account.get('verification') == 'official_token_introspection'
                and type(account.get('user_id')) is int and account['user_id'] > 0,
                'ORIGINAL_ACCOUNT', 'The original official OAuth account identity is required.')
        owner = account['username']
        slug = 'hepta-input-' + P.digest(P.canonical([
            owner.casefold(), key, request['manifest_sha256'], OLD_SOURCE]))[:32]
        for field, value in dict(request_id=key, request_sha256=P.digest(raws['REQUEST.json']),
                account=account, source_sha256=OLD_SOURCE,
                manifest_sha256=request['manifest_sha256'], slug=slug, ref=owner + '/' + slug,
                status='UNKNOWN_NO_WRITE_REPLAY', create_attempted=False).items():
            require(state.get(field) == value and (field != 'create_attempted' or state[field] is False),
                    'ORIGINAL_STATE', 'The stopped state does not match the immutable request.')
        events = state.get('events')
        require(isinstance(events, list) and len(events) == 3
                and [e.get('stage') for e in events] ==
                    ['ABSENCE_DISPATCHED', 'ABSENCE_UNKNOWN', 'UNKNOWN_NO_WRITE_REPLAY']
                and events[0].get('mutation') is False,
                'ORIGINAL_NO_WRITE', 'Only the exact three-event, no-write prefix is admitted.')
        for e in events[1:]:
            d = e.get('error', {}).get('details', {})
            require(e.get('error', {}).get('code') == 'HTTP_ERROR'
                    and d.get('http_status') == 403 and d.get('api_error_code') == 403
                    and d.get('api_error_status') == 'PERMISSION_DENIED'
                    and d.get('denied_permission') == 'datasets.get'
                    and d.get('rpc_action') == 'dataset_get'
                    and d.get('remote_effect_unknown') is False,
                    'ORIGINAL_403', 'The original error must be the retained read-only datasets.get denial.')
        observed = events[1].get('response', {})
        require(observed.get('observed') is True and observed.get('complete') is True
                and observed.get('path') == 'ABSENCE.error_response.bin'
                and observed.get('bytes') == len(raws['ABSENCE.error_response.bin'])
                and observed.get('sha256') == P.digest(raws['ABSENCE.error_response.bin'])
                and error.get('code') == 403 and error.get('status') == 'PERMISSION_DENIED'
                and "'datasets.get'" in error.get('message', '')
                and json.loads(raws['ABSENCE.request.json']) ==
                    dict(owner_slug=owner, dataset_slug=slug),
                'ORIGINAL_RESPONSE', 'The complete old denial and its requested target must match.')
        current = self.transport.account()
        require(current.get('authenticated') is True and current.get('method') == 'oauth'
                and current.get('verification') == 'official_token_introspection'
                and all(current.get(k) == account.get(k) for k in ('username', 'user_id', 'scope')),
                'AUTH_ACCOUNT_MISMATCH', 'Fresh official authentication must bind the same account and scope.')
        return old_path, request, state

    def _load(self, key):
        old_path, old, state = self._original(key)
        self.path = old_path / SLOT
        private_directory(self.path)
        claim = json.loads(bounded_read(self.path / 'CLAIM.json', 64 << 10))
        raw = bounded_read(self.path / 'REQUEST.json', P.MAX_SAVED_REQUEST)
        request = json.loads(raw)
        self.r = json.loads(bounded_read(self.path / 'STATE.json', P.MAX_STATE))
        require(claim.get('method') == METHOD and claim.get('slot') == SLOT
                and claim.get('original_pins') == self.original_pins
                and claim.get('request_sha256') == P.digest(raw)
                and claim.get('source_sha256') == self.source_sha256
                and request.get('source_sha256') == self.source_sha256
                and request.get('method') == METHOD and request.get('original_request_sha256') == state['request_sha256'],
                'CONTINUATION_BINDING', 'The fixed continuation claim cannot be refreshed by a new source or request.')
        for field in ('request_id', 'account', 'manifest', 'manifest_sha256'):
            require(request.get(field) == old.get(field), 'CONTINUATION_INPUT',
                    'The continuation changes an original account or input field.')
        for field, value in dict(request_id=key, account=old['account'],
                request_sha256=P.digest(raw), source_sha256=self.source_sha256,
                manifest_sha256=old['manifest_sha256'], ref=state['ref'], slug=state['slug']).items():
            require(self.r.get(field) == value, 'CONTINUATION_STATE',
                    'Continuation state differs from its immutable request.')
        return request

    def continue_once(self, key):
        old_path, old, state = self._original(key)
        self.path = old_path / SLOT
        if self.path.exists() or self.path.is_symlink():
            self._load(key)  # Incomplete slots fail closed; this branch never uploads.
            return self._public()
        m = old['manifest']
        values = dict(owner_slug=old['account']['username'], slug=state['slug'],
            title=m['title'], license_name=m['license_name'], is_private=True,
            files=[{'token': 'preflight-placeholder'} for _ in m['files']],
            description=m['description'])
        validate_create(values)  # Authenticated SDK defaults, before any upload or claim.
        free = os.statvfs(self.root)
        required = sum(f['bytes'] for f in m['files']) + P.READBACK_JOURNAL_RESERVE
        require(free.f_bavail * free.f_frsize >= required, 'READBACK_SPACE',
                'Complete private readback and the bounded journal must fit.')
        request = dict(old, source_sha256=self.source_sha256, method=METHOD,
                       original_request_sha256=state['request_sha256'])
        raw = P.canonical(request) + b'\n'
        require(len(raw) <= P.MAX_SAVED_REQUEST, 'REQUEST_LIMIT', 'Continuation request exceeds its bound.')
        # This directory is the once slot, independent of source version. Never remove it.
        self.path.mkdir(mode=0o700, exist_ok=False)
        P.sync_directory(old_path)
        claim = dict(method=METHOD, slot=SLOT, source_sha256=self.source_sha256,
                     request_sha256=P.digest(raw), original_pins=self.original_pins,
                     original_403_means_absence=False, original_history_immutable=True)
        P.create_bytes(self.path / 'CLAIM.json', P.canonical(claim) + b'\n')
        P.create_bytes(self.path / 'REQUEST.json', raw)
        self.r = dict(schema='hepta-private-dataset-journal-v1', request_id=key,
            account=old['account'], request_sha256=P.digest(raw),
            manifest_sha256=old['manifest_sha256'], source_sha256=self.source_sha256,
            ref=state['ref'], slug=state['slug'], status='CONTINUATION_CLAIMED',
            events=[], create_attempted=False, resource_profile=m['resource_profile'],
            readback_space_reserved_bytes=required, method=METHOD,
            original_status='UNKNOWN_NO_WRITE_REPLAY', original_403_means_absence=False)
        self._save()
        try:
            self.transport.arm_uploads(m['files'])
            tokens = []
            for i, f in enumerate(m['files']):
                label = 'BLOB_%02d' % i
                response = self._rpc(label, 'blob_start', dict(type='DATASET', name=f['name'],
                    content_type='application/octet-stream', content_length=f['bytes']), True)
                token, url = response.get('token'), response.get('createUrl')
                require(isinstance(token, str) and 1 <= len(token.encode()) <= P.MAX_TOKEN
                        and isinstance(url, str) and 1 <= len(url.encode()) <= P.MAX_URL,
                        'BLOB_RESPONSE', 'The original bounded upload token and URL are required.')
                remember_secret(token); remember_secret(url)
                self._stage(label + '_PUT_DISPATCHED', {'bytes': f['bytes'], 'sha256': f['sha256']})
                ack = self.transport.put_blob(url, f['path'], expected_size=f['bytes'], expected_sha256=f['sha256'])
                P.create_bytes(self.path / (label + '.put.json'), P.canonical(ack) + b'\n')
                self._stage(label + '_PUT_ACK', ack)
                tokens.append({'token': token})
            values['files'] = tokens
            self.transport.arm_create(values)
            self.r['create_attempted'] = True
            self._save()
            response = self._rpc('CREATE', 'dataset_create', values, True)
            require(not response.get('error') and response.get('ref') == self.r['ref'],
                    'CREATE_ACK', 'Create did not acknowledge the exact target; no version fallback is permitted.')
            self._stage('CREATE_ACK_PENDING_READBACK')
            return self._public()
        except Exception as exc:
            error = exc.as_dict() if isinstance(exc, AdapterError) else {'code': 'LOCAL_EXCEPTION', 'type': type(exc).__name__}
            self._stage('UNKNOWN_NO_WRITE_REPLAY', {'error': error})
            return self._public()

    def _public(self):
        result = super()._public()
        result.update(method=METHOD, slot=SLOT, original_403_means_absence=False,
                      old_journal_rewritten=False, live_server_atomicity_tested=False)
        return result
