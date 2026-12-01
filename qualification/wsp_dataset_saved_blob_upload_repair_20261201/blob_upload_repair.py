"""One fixed child claim for the exact complete R2 pre-PUT stop.

Original R3 and R2 journal bytes are immutable. This is not a generic replay
or recovery route. It consumes Blob zero's original capability, then only the
five unstarted ordinals and one new-Dataset Create, within the original totals.
"""
from __future__ import annotations
import json
import os
import time

import private_dataset as P
import server_create_only as C
import blob_upload_transport as U
from kaggle_transport import AdapterError

METHOD = 'hepta.dataset.saved-blob-upload-repair.v1'
CHILD_SLOT = 'upload_url_repair_v1'
R2_SOURCE = '2f1a89584f5e2b2a2c212fd3c4525a48f89c67c736bb2943663db8edb252e322'
PRIOR_NAMES = frozenset(('CLAIM.json', 'REQUEST.json', 'STATE.json',
                         'BLOB_00.request.json', 'BLOB_00.response.json'))
TERMINAL_NAMES = frozenset(('PRIOR_TERMINAL.original.json', 'PRIOR_NATIVE_STATUS.original.json'))


def terminal_admission(raws, pins, prior_state):
    C.require(set(raws) == set(pins) == TERMINAL_NAMES, 'CLOSED_PREFIX_FILES',
              'The complete original observer and native terminal are required.')
    for name, raw in raws.items():
        C.require({'bytes':len(raw), 'sha256':P.digest(raw)} == pins[name],
                  'CLOSED_PREFIX_PIN', 'An independently frozen original terminal differs.')
    owner = json.loads(raws['PRIOR_TERMINAL.original.json'])
    native = json.loads(raws['PRIOR_NATIVE_STATUS.original.json'])
    C.require(owner.get('child_exit_code') == 4 and owner.get('reaped') is True
              and owner.get('automatic_retry') is False and owner.get('error') is None,
              'CLOSED_PREFIX_OWNER', 'The original account child must have a completed failed wait4 result.')
    observed = owner.get('entry_result', {}).get('result', {})
    for name in ('request_id', 'account', 'manifest_sha256', 'source_sha256',
                 'ref', 'status', 'events', 'create_attempted'):
        C.require(observed.get(name) == prior_state.get(name), 'CLOSED_PREFIX_RESULT',
                  'The completed observer result must bind the exact stopped journal.')
    C.require(native.get('state') == 'failed' and native.get('exit_code') == 4
              and native.get('output_complete') is True and native.get('output_durable') is True
              and native.get('terminal_publication_confirmed') is True
              and native.get('timed_out') is False and native.get('automatic_retry') is False,
              'CLOSED_PREFIX_NATIVE', 'The original native process must have an observed complete failed terminal.')
    for stream in ('stdout', 'stderr'):
        counts = native.get('log_bytes', {}).get(stream, {})
        C.require(type(counts.get('seen')) is int and type(counts.get('stored')) is int and counts['seen'] >= 0
                  and counts.get('stored') == counts['seen']
                  and native.get('log_truncated', {}).get(stream) is False
                  and native.get('log_synced', {}).get(stream) is True
                  and native.get('log_errors', {}).get(stream) is None,
                  'CLOSED_PREFIX_STREAMS', 'The original terminal must retain both complete streams.')


class UploadRepair(C.Continuation):
    def __init__(self, transport, state_dir, *, source_sha256, original_pins,
                 prior_pins, terminal_raws, terminal_pins):
        C.require(set(prior_pins) == PRIOR_NAMES, 'PRIOR_PREFIX_CLOSURE',
                  'Exactly the five immutable R2 prefix objects must be pinned.')
        super().__init__(transport, state_dir, source_sha256=source_sha256,
                         original_pins=original_pins)
        self.prior_pins = prior_pins
        self.terminal_raws = terminal_raws
        self.terminal_pins = terminal_pins

    def _prior(self, key):
        # Reuse the unchanged original account/source/manifest admission. It is
        # read-only here. The temporary identity authenticates that old claim;
        # it never writes a new R2 state or refreshes its spent slot.
        current_source = self.source_sha256
        self.source_sha256 = R2_SOURCE
        try:
            prior_request = C.Continuation._load(self, key)
        finally:
            self.source_sha256 = current_source
        prior_path, prior_state = self.path, self.r
        C.require(set(p.name for p in prior_path.iterdir()) in
                  (PRIOR_NAMES, PRIOR_NAMES | {CHILD_SLOT}),
                  'PRIOR_PREFIX_INVENTORY', 'Unexpected files or upload ordinals make the prior prefix inadmissible.')
        raws = {}
        for name, pin in self.prior_pins.items():
            raw = C.bounded_read(prior_path / name, P.MAX_SAVED_REQUEST)
            C.require({'bytes':len(raw), 'sha256':P.digest(raw)} == pin,
                      'PRIOR_PREFIX_PIN', 'An original acknowledged stop object changed.')
            raws[name] = raw
        C.require(json.loads(raws['REQUEST.json']) == prior_request
                  and json.loads(raws['STATE.json']) == prior_state,
                  'PRIOR_PREFIX_SNAPSHOT', 'The exact original journal snapshots must agree.')
        events = prior_state.get('events')
        C.require(isinstance(events, list) and len(events) == 4
                  and [e.get('stage') for e in events] ==
                  ['BLOB_00_DISPATCHED', 'BLOB_00_ACK', 'BLOB_00_PUT_DISPATCHED', 'UNKNOWN_NO_WRITE_REPLAY']
                  and events[0].get('mutation') is True
                  and events[-1].get('error', {}).get('code') == 'UNSAFE_DOWNLOAD_HOST'
                  and prior_state.get('status') == 'UNKNOWN_NO_WRITE_REPLAY'
                  and prior_state.get('create_attempted') is False,
                  'PRIOR_PREFIX_NO_PUT', 'Only the complete known local host-guard stop is eligible.')
        first = prior_request['manifest']['files'][0]
        C.require(json.loads(raws['BLOB_00.request.json']) == dict(type='DATASET',
                  name=first['name'], content_type='application/octet-stream', content_length=first['bytes'])
                  and events[1].get('response_bytes') == len(raws['BLOB_00.response.json'])
                  and events[1].get('response_sha256') == P.digest(raws['BLOB_00.response.json'])
                  and events[2].get('bytes') == first['bytes']
                  and events[2].get('sha256') == first['sha256'],
                  'PRIOR_BLOB_BINDING', 'The original allocation, complete ACK and first whole file must agree.')
        U.upload_response(raws['BLOB_00.response.json'])
        terminal_admission(self.terminal_raws, self.terminal_pins, prior_state)
        return prior_path, prior_request, prior_state, raws

    def _load(self, key):
        prior_path, prior_request, prior_state, _ = self._prior(key)
        self.path = prior_path / CHILD_SLOT
        C.private_directory(self.path)
        claim = json.loads(C.bounded_read(self.path / 'CLAIM.json', 64 << 10))
        raw = C.bounded_read(self.path / 'REQUEST.json', P.MAX_SAVED_REQUEST)
        request = json.loads(raw)
        self.r = json.loads(C.bounded_read(self.path / 'STATE.json', P.MAX_STATE))
        C.require(claim.get('method') == METHOD and claim.get('slot') == CHILD_SLOT
                  and claim.get('source_sha256') == self.source_sha256
                  and claim.get('request_sha256') == P.digest(raw)
                  and claim.get('original_pins') == self.original_pins
                  and claim.get('prior_pins') == self.prior_pins
                  and claim.get('terminal_pins') == self.terminal_pins
                  and request.get('source_sha256') == self.source_sha256
                  and request.get('method') == METHOD
                  and request.get('prior_request_sha256') == prior_state['request_sha256'],
                  'REPAIR_CLAIM_BINDING', 'The fixed upload repair claim cannot be refreshed by source changes.')
        for name in ('request_id', 'account', 'manifest', 'manifest_sha256'):
            C.require(request.get(name) == prior_request.get(name), 'REPAIR_ORIGINAL_INPUT',
                      'The repaired transfer must retain every original input and account field.')
        expected = dict(request_id=key, account=prior_request['account'],
            request_sha256=P.digest(raw), source_sha256=self.source_sha256,
            manifest_sha256=prior_request['manifest_sha256'], ref=prior_state['ref'],
            slug=prior_state['slug'], method=METHOD)
        C.require(all(self.r.get(k) == v for k, v in expected.items()),
                  'REPAIR_STATE_BINDING', 'The saved child state differs from its immutable claim.')
        return request

    def _retain_put(self, label):
        raw = self.transport.last_put_response_bytes
        observed = dict(observed=isinstance(raw, bytes), complete=self.transport.last_put_response_complete,
                        http_status=self.transport.last_put_status,
                        declared_length=self.transport.last_put_declared_length,
                        framing=self.transport.last_put_framing,
                        eof_observed=self.transport.last_put_eof_observed,
                        transfer_encoding_count=self.transport.last_put_transfer_encoding_count,
                        body_bytes_read=self.transport.last_put_source_bytes_read)
        if isinstance(raw, bytes):
            C.require(len(raw) <= U.MAX_PUT_RESPONSE + 1, 'PUT_PREFIX_LIMIT',
                      'The returned upload response prefix exceeded its bound.')
            observed.update(bytes=len(raw), sha256=P.digest(raw), path=label + '.put_response.bin')
            try:
                P.create_bytes(self.path / observed['path'], raw)
            except Exception:
                self.r['put_retention_failure'] = dict(label=label, observed=observed,
                                                       saved=False, original_response_available=True)
                raise
        return observed

    def _put(self, ordinal, raw, file):
        label = 'BLOB_%02d' % ordinal
        _, url = U.upload_response(raw)
        request = dict(method='PUT', original_blob_response_sha256=P.digest(raw),
            session_uri=url, whole_file={'bytes':file['bytes'], 'sha256':file['sha256']},
            content_type='application/octet-stream', content_length=file['bytes'],
            content_range='bytes 0-%d/%d' % (file['bytes'] - 1, file['bytes']),
            api_authorization=False, redirects=0, retries=0)
        P.create_bytes(self.path / (label + '.put_request.json'), P.canonical(request) + b'\n')
        self._stage(label + '_PUT_DISPATCHED', dict(bytes=file['bytes'], sha256=file['sha256'],
                    original_blob_response_sha256=P.digest(raw)))
        cpu, wall = time.process_time(), time.monotonic()
        try:
            ack = self.transport.put_next(raw, file)
        except Exception as exc:
            prefix = self._retain_put(label)
            error = exc.as_dict() if isinstance(exc, AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            self._stage(label + '_PUT_UNKNOWN', dict(error=error, response=prefix,
                        local_cpu_prefix_seconds=time.process_time()-cpu,
                        wall_prefix_seconds=time.monotonic()-wall))
            raise
        self._retain_put(label)  # Save actual returned bytes before any success promotion.
        P.create_bytes(self.path / (label + '.put.json'), P.canonical(ack) + b'\n')
        self._stage(label + '_PUT_ACK', dict(ack, local_cpu_prefix_seconds=time.process_time()-cpu,
                                            wall_prefix_seconds=time.monotonic()-wall))
        return {'token':U.upload_response(raw)[0]}

    def complete_once(self, key):
        prior_path, previous, previous_state, raws = self._prior(key)
        self.path = prior_path / CHILD_SLOT
        if self.path.exists() or self.path.is_symlink():
            self._load(key)  # Read-only result: no write or PUT replay, including incomplete slots.
            return self._public()
        manifest = previous['manifest']
        values = dict(owner_slug=previous['account']['username'], slug=previous_state['slug'],
            title=manifest['title'], license_name=manifest['license_name'], is_private=True,
            files=[{'token':'preflight-placeholder'} for _ in manifest['files']],
            description=manifest['description'])
        C.validate_create(values)
        stat = os.statvfs(self.root)
        required = sum(f['bytes'] for f in manifest['files']) + P.READBACK_JOURNAL_RESERVE
        C.require(stat.f_bavail * stat.f_frsize >= required, 'READBACK_SPACE',
                  'Complete private verification and the bounded journal must fit.')
        request = dict(previous, method=METHOD, source_sha256=self.source_sha256,
                       prior_request_sha256=previous_state['request_sha256'])
        raw = P.canonical(request) + b'\n'
        C.require(len(raw) <= P.MAX_SAVED_REQUEST, 'REPAIR_REQUEST_LIMIT', 'The complete repair request exceeds its bound.')
        self.path.mkdir(mode=0o700, exist_ok=False)
        P.sync_directory(prior_path)  # A failure still leaves this fixed claim spent.
        claim = dict(method=METHOD, slot=CHILD_SLOT, source_sha256=self.source_sha256,
            request_sha256=P.digest(raw), original_pins=self.original_pins,
            prior_pins=self.prior_pins, terminal_pins=self.terminal_pins,
            cumulative_limits={'blob_starts':6, 'whole_puts':6, 'dataset_creates':1},
            blob_zero_start_replayed=False, previous_journals_immutable=True)
        P.create_bytes(self.path / 'CLAIM.json', P.canonical(claim) + b'\n')
        P.create_bytes(self.path / 'REQUEST.json', raw)
        self.r = dict(schema='hepta-private-dataset-journal-v1', request_id=key,
            account=previous['account'], request_sha256=P.digest(raw),
            manifest_sha256=previous['manifest_sha256'], source_sha256=self.source_sha256,
            ref=previous_state['ref'], slug=previous_state['slug'], status='UPLOAD_REPAIR_CLAIMED',
            events=[], create_attempted=False, resource_profile=manifest['resource_profile'],
            readback_space_reserved_bytes=required, method=METHOD,
            prior_status=previous_state['status'], prior_blob_starts=1,
            original_403_means_absence=False)
        self._save()
        try:
            self.transport.arm_saved_upload(manifest['files'], raws['BLOB_00.response.json'])
            tokens = [self._put(0, raws['BLOB_00.response.json'], manifest['files'][0])]
            for i in range(1, 6):
                f = manifest['files'][i]
                label = 'BLOB_%02d' % i
                self._rpc(label, 'blob_start', dict(type='DATASET', name=f['name'],
                    content_type='application/octet-stream', content_length=f['bytes']), True)
                saved_raw = C.bounded_read(self.path / (label + '.response.json'), P.MAX_RESPONSE_PREFIX)
                tokens.append(self._put(i, saved_raw, f))
            values['files'] = tokens
            self.transport.arm_create(values)
            self.r['create_attempted'] = True
            self._save()
            response = self._rpc('CREATE', 'dataset_create', values, True)
            C.require(not response.get('error') and response.get('ref') == self.r['ref'],
                      'CREATE_ACK', 'Create must acknowledge the original target; no version fallback exists.')
            self._stage('CREATE_ACK_PENDING_READBACK')
            return self._public()
        except Exception as exc:
            error = exc.as_dict() if isinstance(exc, AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            self._stage('UNKNOWN_NO_WRITE_REPLAY', {'error':error})
            return self._public()

    def continue_once(self, *args, **kwargs):
        raise AdapterError('ORIGINAL_CONTINUATION_DISABLED', 'The original spent continuation cannot be rerun.')

    def _public(self):
        result = P.DatasetManager._public(self)
        result.update(method=METHOD, slot=CHILD_SLOT, parent_slot=C.SLOT,
                      original_403_means_absence=False, old_journals_rewritten=False,
                      original_blob_starts=1, blob_zero_start_replayed=False)
        return result
