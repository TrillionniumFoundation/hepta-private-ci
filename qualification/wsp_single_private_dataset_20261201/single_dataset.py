"""One new private Dataset containing one frozen complete input file.

This is a new transaction namespace. It does not load, alter, resume, or replay
any old six-file continuation. The original upload and download validators and
whole-body implementations are inherited byte-for-byte in separate classes.
"""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import time

import private_dataset as P
import dataset_transport as T
import server_create_only as C
import blob_upload_transport as U
import download_redirect as D
from kaggle_transport import AdapterError, scrub

METHOD = 'hepta.dataset.single-frozen-file-create.v1'
MAX_OBSERVATIONS = 8
MAX_SINGLE_INPUT = 4 << 20
AUTH_ROUTES = frozenset(('introspect', 'refresh'))
CREATE_FIELDS = C.CREATE_FIELDS


def validate_create_one(values):
    C.require(isinstance(values, dict) and set(values) == CREATE_FIELDS
              and values['is_private'] is True, 'CREATE_FIELDS',
              'Only the exact private create fields are admitted.')
    C.require(isinstance(values['files'], list) and len(values['files']) == 1
              and isinstance(values['files'][0], dict)
              and set(values['files'][0]) == {'token'}
              and isinstance(values['files'][0]['token'], str)
              and 1 <= len(values['files'][0]['token'].encode()) <= P.MAX_TOKEN,
              'CREATE_FILES', 'Exactly one completed whole-file token is required.')
    payload = T.sdk_payload('dataset_create', values)
    C.require(payload.get('isPrivate') is True, 'CREATE_PRIVATE',
              'The actual official SDK wire must explicitly require privacy.')
    for name in C.ID_FIELDS:
        C.require(name not in payload or (type(payload[name]) is int and payload[name] == 0),
                  'CREATE_EXISTING_ID', 'Existing Dataset or version IDs are forbidden.')
    C.require(payload.get('ownerSlug') == values['owner_slug']
              and payload.get('slug') == values['slug']
              and payload.get('files') == values['files']
              and payload.get('licenseName') == values['license_name']
              and payload.get('title') == values['title']
              and payload.get('description') == values['description'],
              'CREATE_WIRE_IDENTITY', 'The actual SDK target must equal the frozen new target.')
    raw = P.canonical(payload)
    C.require(len(raw) <= P.MAX_RPC_REQUEST, 'CREATE_REQUEST_LIMIT', 'Create exceeds its fixed byte cap.')
    return raw


class SingleUploadTransport(U.UploadTransport):
    """Only one Blob start, its one PUT, and one create-only Dataset RPC."""
    def arm_one(self, file):
        C.require(self._files is None and self._blob_intents is None,
                  'UPLOAD_ARM_ONCE', 'Only one immutable input may be armed once.')
        self._files = [dict(file)]
        self._blob_intents = [dict(type='DATASET', name=file['name'],
            content_type='application/octet-stream', content_length=file['bytes'])]

    def arm_saved_upload(self, *args, **kwargs):
        raise AdapterError('OLD_CONTINUATION_FORBIDDEN', 'This new request cannot load an old saved Blob.')

    def arm_uploads(self, *args, **kwargs):
        raise AdapterError('UNBOUND_INPUT_FORBIDDEN', 'Only arm_one is supported.')

    def _request(self, action, values, *, mutation=False):
        if action in AUTH_ROUTES:
            C.require(mutation is (action == 'refresh'), 'AUTH_ROUTE_CLASSIFICATION',
                      'Retain the original isolated OAuth route classification.')
            return T.DatasetTransport._request(self, action, values, mutation=mutation)
        C.require(action in ('blob_start', 'dataset_create') and mutation is True,
                  'FORBIDDEN_ROUTE', 'No Version, Update, Delete, kernel, or unrelated Dataset route exists.')
        if action == 'blob_start':
            C.require(self._files is not None and self._blob_index == 0
                      and self._put_completed == 0 and values == self._blob_intents[0],
                      'BLOB_ONCE_BINDING', 'Only the frozen input may allocate its single Blob.')
            self._blob_index = 1  # Unknown allocation spends this ordinal.
        else:
            C.require(not self._create_dispatched and self._create_values is not None
                      and P.canonical(values) == self._create_values
                      and validate_create_one(values) == self._create_wire,
                      'CREATE_ONCE_BINDING', 'Create is spent or its bound payload differs.')
            self._create_dispatched = True
        result = T.DatasetTransport._request(self, action, values, mutation=True)
        C.require(self.last_response_complete is True and isinstance(self.last_response_bytes, bytes)
                  and json.loads(self.last_response_bytes) == result,
                  'ORIGINAL_ACK_REQUIRED', 'Only the original complete bounded JSON ACK may be consumed.')
        if action == 'blob_start':
            U.upload_response(self.last_response_bytes)
            self._responses[0] = self.last_response_bytes
        return result

    def put_next(self, raw, frozen_file):
        C.require(self._put_completed == 0 and self._files == [frozen_file],
                  'SINGLE_PUT_SCOPE', 'Only one complete original Blob ACK may be consumed.')
        return U.UploadTransport.put_next(self, raw, frozen_file)

    def arm_create(self, values):
        C.require(self._create_values is None and self._blob_index == 1
                  and self._put_completed == 1 and values['files'] == self._tokens,
                  'CREATE_UPLOAD_BINDING', 'Create needs exactly the acknowledged whole-file token.')
        self._create_wire = validate_create_one(values)
        self._create_values = P.canonical(values)


class SingleReadTransport(D.RedirectTransport):
    """Exact version-one metadata and one HTTP302/anonymous whole-file read.

The original isolated OAuth loader may refresh that same account's credential;
there is no Dataset mutation route in this class.
"""
    def arm_one_readback(self, owner, slug, file):
        C.require(self._scope is None, 'READBACK_ARM_ONCE', 'Only one fixed readback scope is allowed.')
        self._scope = dict(owner=owner, slug=slug, files=[dict(file)])

    def arm_readback(self, *args, **kwargs):
        raise AdapterError('OLD_READBACK_FORBIDDEN', 'This class does not load old six-file readback claims.')

    def _request(self, action, values, *, mutation=False):
        if action in AUTH_ROUTES:
            C.require(mutation is (action == 'refresh'), 'AUTH_ROUTE_CLASSIFICATION',
                      'Retain the original isolated OAuth route classification.')
            return T.DatasetTransport._request(self, action, values, mutation=mutation)
        C.require(mutation is False and action in ('dataset_get', 'dataset_list', 'dataset_download'),
                  'READONLY_ROUTE', 'No Dataset mutation or kernel route exists.')
        C.require(self._scope is not None, 'READBACK_UNARMED', 'Freeze the exact target before reading.')
        s = self._scope
        if action == 'dataset_get':
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'])
        elif action == 'dataset_list':
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'],
                            dataset_version_number=1, page_size=100, page_token='')
        else:
            C.require(self._next_file == 0 and self._pending is None,
                      'DOWNLOAD_ORDER', 'Only the single versioned frozen file may be requested.')
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'],
                            file_name=s['files'][0]['name'], dataset_version_number=1, raw=True)
        C.require(values == expected and action not in self._seen,
                  'READBACK_ONCE_BINDING', 'One exact version-bound read per operation is allowed.')
        self._seen.add(action)
        if action == 'dataset_download':
            return D.RedirectTransport._redirect(self, values)
        return T.DatasetTransport._request(self, action, values, mutation=False)

    def download(self, url, path, *, expected_size, max_bytes, require_content_length=False):
        C.require(self._next_file == 0, 'SINGLE_GET_SCOPE', 'Only one whole original file may be fetched.')
        return D.RedirectTransport.download(self, url, path, expected_size=expected_size,
                    max_bytes=max_bytes, require_content_length=require_content_length)


class SingleDatasetManager(P.DatasetManager):
    def __init__(self, transport, state_dir, *, source_sha256, protocol):
        super().__init__(transport, state_dir, source_sha256=source_sha256)
        C.private_directory(self.root)
        self.protocol = protocol
        self._locked = False

    @contextlib.contextmanager
    def locked(self):
        fd = os.open(self.root / '.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            st = os.fstat(fd)
            C.require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
                      and st.st_nlink == 1 and not st.st_mode & 0o077,
                      'PRIVATE_LOCK', 'Use one owned private account lock.')
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise AdapterError('DATASET_BUSY', 'Another operation owns this account Dataset journal.') from None
            self._locked = True
            yield
        finally:
            self._locked = False
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _key(self, key):
        C.require(self._locked and isinstance(key, str) and P.KEY.fullmatch(key)
                  and key == self.protocol['request_id'],
                  'REQUEST_IDENTITY', 'Use only this protocol-bound new request under the account lock.')

    def _manifest(self, raw, *, read_file=True):
        if read_file:
            m = P.validate_manifest(raw)
        else:
            m = json.loads(raw)
        C.require(m.get('schema') == 'hepta-private-dataset-input-v1'
                  and m.get('license_name') == 'other'
                  and m.get('resource_profile') == 'renewal-whole-input-128m-256m-v1'
                  and isinstance(m.get('files'), list) and len(m['files']) == 1,
                  'FROZEN_SINGLE_INPUT', 'Exactly one private rights-preserving frozen file is required.')
        f = m['files'][0]
        C.require({k:f[k] for k in ('name', 'logical_name', 'bytes', 'sha256')} == self.protocol['input']
                  and type(f['bytes']) is int and 1 <= f['bytes'] <= MAX_SINGLE_INPUT,
                  'INPUT_PROTOCOL_PIN', 'The original complete file bytes and SHA cannot change.')
        return m

    def _load(self, key):
        self._key(key)
        self.path = self.root / key
        C.private_directory(self.path)
        raw = C.bounded_read(self.path / 'REQUEST.json', P.MAX_SAVED_REQUEST)
        req = json.loads(raw)
        original = C.bounded_read(self.path / 'INPUT_MANIFEST.original.json', P.MAX_RECORD)
        m = self._manifest(original, read_file=False)
        C.require(req.get('method') == METHOD and req.get('request_id') == key
                  and req.get('source_sha256') == self.source_sha256
                  and req.get('manifest_sha256') == P.digest(original) and req.get('manifest') == m,
                  'REQUEST_BINDING', 'The original durable input and protocol identity must agree.')
        nonce = req.get('nonce')
        C.require(isinstance(nonce, str) and len(nonce) == 32
                  and all(c in '0123456789abcdef' for c in nonce)
                  and req.get('slug') == 'hepta-input-' + nonce,
                  'NEW_RESOURCE_NONCE', 'The one original private resource nonce cannot change.')
        account = self.transport.account()
        C.require(account['username'] == req['account']['username'],
                  'AUTH_ACCOUNT_MISMATCH', 'The isolated account differs from the immutable request.')
        self.r = json.loads(C.bounded_read(self.path / 'STATE.json', P.MAX_STATE))
        expected = dict(request_id=key, request_sha256=P.digest(raw), source_sha256=self.source_sha256,
                        manifest_sha256=P.digest(original), slug=req['slug'],
                        ref=req['account']['username'] + '/' + req['slug'], method=METHOD)
        C.require(all(self.r.get(k) == v for k,v in expected.items()),
                  'STATE_BINDING', 'The state differs from the original private resource claim.')
        return req

    def _public(self):
        verified = self.r.get('whole_inputs_verified') is True and self.r['status'] == 'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED'
        return dict(schema='hepta-single-private-dataset-result-v1', method=METHOD,
            request_id=self.r['request_id'], status=self.r['status'], ref=self.r['ref'],
            source_sha256=self.source_sha256, manifest_sha256=self.r['manifest_sha256'],
            private_required=True, automatic_write_replay=False,
            dataset_create_attempted=self.r.get('create_attempted', False),
            create_ack_retained=self.r.get('create_ack_retained', False),
            version=self.r.get('version'), dataset_id=self.r.get('dataset_id'),
            whole_inputs_verified=verified, verified_files=self.r.get('verified_files', []),
            observation_count=self.r.get('observation_count', 0), event_count=len(self.r.get('events', [])),
            dataset_source=self.r['ref'] + '/1' if verified else None,
            remote_effect_unknown=not verified and self.r.get('mutation_dispatched', False),
            failure=self.r.get('last_failure'))

    def _fail(self, exc, stage):
        self.r['last_failure'] = {'code':getattr(exc, 'code', 'LOCAL_EXCEPTION'), 'type':type(exc).__name__}
        self._stage(stage, {'error':self.r['last_failure']})

    def create(self, key, manifest_raw):
        self._key(key)
        m = self._manifest(manifest_raw)
        account = self.transport.account()
        self.path = self.root / key
        if self.path.exists() or self.path.is_symlink():
            prior = self._load(key)  # Read-only return, including UNKNOWN. No write continuation exists.
            C.require(prior['manifest_sha256'] == P.digest(manifest_raw),
                      'REQUEST_CONFLICT', 'This request already binds a different original manifest.')
            return self._public()
        f = m['files'][0]
        free = os.statvfs(self.root)
        C.require(free.f_bavail * free.f_frsize >= f['bytes'] + P.READBACK_JOURNAL_RESERVE,
                  'READBACK_SPACE', 'Whole verification plus the bounded private journal must fit.')
        nonce = secrets.token_hex(16)
        slug = 'hepta-input-' + nonce
        values = dict(owner_slug=account['username'], slug=slug, title=m['title'],
                      license_name=m['license_name'], is_private=True,
                      files=[{'token':'preflight-placeholder'}], description=m['description'])
        validate_create_one(values)  # SDK contract admission before any side effect.
        req = dict(method=METHOD, request_id=key, source_sha256=self.source_sha256,
                   manifest_sha256=P.digest(manifest_raw), manifest=m, account=account,
                   nonce=nonce, slug=slug)
        raw = P.canonical(req) + b'\n'
        self.path.mkdir(mode=0o700, exist_ok=False)
        P.sync_directory(self.root)  # A failed partial claim still cannot be reused for writes.
        P.create_bytes(self.path / 'REQUEST.json', raw)
        P.create_bytes(self.path / 'INPUT_MANIFEST.original.json', manifest_raw)
        self.r = dict(schema='hepta-private-dataset-journal-v1', method=METHOD, request_id=key,
            account=account, request_sha256=P.digest(raw), source_sha256=self.source_sha256,
            manifest_sha256=P.digest(manifest_raw), ref=account['username'] + '/' + slug,
            slug=slug, status='CLAIMED', events=[], create_attempted=False,
            create_ack_retained=False, mutation_dispatched=False, whole_inputs_verified=False,
            observation_count=0, resource_profile=m['resource_profile'])
        self._save()
        try:
            self.transport.arm_one(f)
            self.r['mutation_dispatched'] = True
            self._save()
            self._rpc('BLOB_00', 'blob_start', dict(type='DATASET', name=f['name'],
                      content_type='application/octet-stream', content_length=f['bytes']), True)
            blob_raw = C.bounded_read(self.path / 'BLOB_00.response.json', P.MAX_RESPONSE_PREFIX)
            token, url = U.upload_response(blob_raw)
            P.create_bytes(self.path / 'BLOB_00.put_request.json', P.canonical(dict(
                method='PUT', session_uri=url, original_blob_response_sha256=P.digest(blob_raw),
                bytes=f['bytes'], sha256=f['sha256'], api_authorization=False,
                content_range='bytes 0-%d/%d' % (f['bytes']-1, f['bytes']),
                redirects=0, retries=0)) + b'\n')
            self._stage('BLOB_00_PUT_DISPATCHED')
            wall, cpu = time.monotonic(), time.process_time()
            try:
                ack = self.transport.put_next(blob_raw, f)
            finally:
                body = self.transport.last_put_response_bytes
                if isinstance(body, bytes):
                    P.create_bytes(self.path / 'BLOB_00.put_response.bin', body)
                P.create_bytes(self.path / 'BLOB_00.put_observation.json', P.canonical(dict(
                    response_observed=isinstance(body, bytes),
                    response_complete=self.transport.last_put_response_complete,
                    response_bytes=len(body) if isinstance(body, bytes) else None,
                    response_sha256=P.digest(body) if isinstance(body, bytes) else None,
                    source_bytes_read=self.transport.last_put_source_bytes_read,
                    cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)) + b'\n')
            P.create_bytes(self.path / 'BLOB_00.put.json', P.canonical(ack) + b'\n')
            self._stage('BLOB_00_PUT_ACK', ack)
            values['files'] = [{'token':token}]
            self.transport.arm_create(values)
            P.create_bytes(self.path / 'CREATE.wire.json', validate_create_one(values) + b'\n')
            self.r['create_attempted'] = True
            self._save()
            result = self._rpc('CREATE', 'dataset_create', values, True)
            C.require(not result.get('error') and result.get('ref') == self.r['ref'],
                      'CREATE_ACK_IDENTITY', 'Create must acknowledge the exact original new resource.')
            self.r['create_ack_retained'] = True
            self._stage('CREATE_ACK_PENDING_READBACK')
        except Exception as exc:
            self._fail(exc, 'UNKNOWN_NO_WRITE_REPLAY')
        return self._public()

    def observe(self, key):
        req = self._load(key)
        if not self.r.get('create_attempted'):
            return self._public()
        f = req['manifest']['files'][0]
        if self.r.get('whole_inputs_verified') and self.r['status'] == 'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED':
            P.read_input(Path(self.r['verified_local_path']), f['bytes'], f['sha256'])
            return self._public()
        ordinal = self.r.get('observation_count', 0)
        C.require(type(ordinal) is int and 0 <= ordinal < MAX_OBSERVATIONS,
                  'OBSERVATION_LIMIT', 'The fixed read-only observation budget is spent.')
        obs = self.path / ('observation_%02d' % ordinal)
        obs.mkdir(mode=0o700, exist_ok=False)
        P.sync_directory(self.path)
        self.r['observation_count'] = ordinal + 1
        self.r['whole_inputs_verified'] = False
        self._stage('READBACK_CLAIMED', {'ordinal':ordinal})
        t = self.transport
        C.require(isinstance(t, SingleReadTransport), 'READONLY_TRANSPORT_REQUIRED',
                  'Readback requires a transport with no Dataset mutation route.')
        owner, slug = req['account']['username'], req['slug']
        t.arm_one_readback(owner, slug, f)
        prefix = 'OBS_%02d' % ordinal
        try:
            meta = self._rpc(prefix + '_META', 'dataset_get', dict(owner_slug=owner, dataset_slug=slug))
            C.require(type(meta.get('id')) is int and meta['id'] > 0
                      and meta.get('ref') == self.r['ref'] and meta.get('ownerRef') == owner
                      and meta.get('isPrivate') is True and type(meta.get('currentVersionNumber')) is int
                      and meta['currentVersionNumber'] == 1,
                      'DATASET_IDENTITY', 'Require exact owner/ref/id/privacy/version-one provider metadata.')
            C.require(self.r.get('dataset_id') in (None, meta['id']),
                      'DATASET_ID_CHANGED', 'The previously observed immutable resource id changed.')
            self.r.update(dataset_id=meta['id'], version=1)
            self._save()
            rows = self._rpc(prefix + '_FILES', 'dataset_list', dict(owner_slug=owner, dataset_slug=slug,
                             dataset_version_number=1, page_size=100, page_token=''))
            C.require(not rows.get('errorMessage') and rows.get('nextPageToken') in (None, '')
                      and isinstance(rows.get('datasetFiles'), list) and len(rows['datasetFiles']) == 1
                      and isinstance(rows['datasetFiles'][0], dict)
                      and rows['datasetFiles'][0].get('name') == f['name'],
                      'FILE_LIST_COVERAGE', 'Exactly the original frozen filename must be in version one.')
            values = dict(owner_slug=owner, dataset_slug=slug, file_name=f['name'], dataset_version_number=1, raw=True)
            P.create_bytes(obs / 'DOWNLOAD.request.json', P.canonical(values) + b'\n')
            self._stage('READBACK_REDIRECT_DISPATCHED', {'ordinal':ordinal})
            try:
                derived = t.call('dataset_download', values, mutation=False)
            finally:
                if t.last_redirect_wire is not None:
                    P.create_bytes(obs / 'DOWNLOAD.wire.json', t.last_redirect_wire)
                if t.last_redirect_body is not None:
                    P.create_bytes(obs / 'DOWNLOAD.response_body.bin', t.last_redirect_body)
                if t.last_redirect is not None:
                    P.create_bytes(obs / 'DOWNLOAD.parsed_headers_and_receipt.json', P.canonical(t.last_redirect) + b'\n')
            C.require(derived.get('derived_from_original_http302') is True,
                      'ORIGINAL_REDIRECT_REQUIRED', 'This capability must come from the actual original HTTP302.')
            t.download_receipt_sink = lambda record: P.create_bytes(obs / 'GET.receipt.json', P.canonical(record) + b'\n')
            got = t.download(derived['request']['url'], obs / f['name'],
                            expected_size=f['bytes'], max_bytes=f['bytes'], require_content_length=True)
            P.sync_directory(obs)
            P.sync_directory(self.path)
            C.require(got['sha256'] == f['sha256'] and got['bytes'] == f['bytes'],
                      'WHOLE_FILE_IDENTITY', 'Every original input byte must match its frozen SHA.')
            self.r['verified_files'] = [dict(name=f['name'], **got)]
            self.r['verified_local_path'] = str(obs / f['name'])
            self.r['whole_inputs_verified'] = True
            self.r['last_failure'] = None
            self._stage('PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED')
        except Exception as exc:
            self._fail(exc, 'READBACK_UNKNOWN_OR_REJECTED')
        return self._public()
