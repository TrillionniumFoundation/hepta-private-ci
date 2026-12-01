"""One independently claimed read-only projection after the original HTTP302 stop."""
from __future__ import annotations
import copy
import json
import os
import time

import blob_upload_repair as R
import private_dataset as P
import server_create_only as C
from kaggle_transport import AdapterError

METHOD = 'hepta.dataset.original-http302-readback.v1'
SLOT = 'redirect_readback_v1'


class RedirectReadback(R.UploadRepair):
    def __init__(self, *args, readback_sha256, closed_pins, closed_owner_raw,
                 closed_native_raw, closed_terminal_pins, **kwargs):
        super().__init__(*args, **kwargs)
        self.readback_sha256 = readback_sha256
        self.closed_pins = closed_pins
        self.closed_owner_raw = closed_owner_raw
        self.closed_native_raw = closed_native_raw
        self.closed_terminal_pins = closed_terminal_pins
        self._admitted_key = None
        self._original_request = None
        self._original_state_sha256 = None
        self._original_dataset_id = None
        self._observe_started = False

    def _load(self, key):
        if self._admitted_key is not None:
            C.require(key == self._admitted_key, 'READBACK_KEY', 'Only the admitted original key is available.')
            return self._original_request
        original = R.UploadRepair._load(self, key)
        parent = self.path
        raws = {}
        for name, pin in self.closed_pins.items():
            C.require('/' not in name and name not in ('.', '..'),
                      'CLOSED_NAME', 'Closed journal leaves must be flat fixed names.')
            raw = C.bounded_read(parent / name, P.MAX_SAVED_REQUEST)
            C.require({'bytes':len(raw), 'sha256':P.digest(raw)} == pin,
                      'CLOSED_READBACK_PIN', 'An original complete upload/readback object changed.')
            raws[name] = raw
        state = json.loads(raws['STATE.json'])
        C.require(state == self.r and json.loads(raws['REQUEST.json']) == original,
                  'CLOSED_READBACK_SNAPSHOT', 'The original loaded request/state must match the closed prefix.')
        R.terminal_admission(
            {'PRIOR_TERMINAL.original.json':self.closed_owner_raw,
             'PRIOR_NATIVE_STATUS.original.json':self.closed_native_raw},
            {'PRIOR_TERMINAL.original.json':self.closed_terminal_pins['owner'],
             'PRIOR_NATIVE_STATUS.original.json':self.closed_terminal_pins['native']}, state)
        C.require(state['status'] == 'READBACK_UNKNOWN_OR_REJECTED'
                  and state['create_attempted'] is True
                  and state['whole_inputs_verified'] is False
                  and state.get('version') == 1 and len(state['events']) == 32,
                  'CLOSED_READBACK_STATE', 'Only the exact complete failed 302 observation is eligible.')
        create = json.loads(raws['CREATE.response.json'])
        C.require(set(create) == {'ref','url','status'} and create['status'] == 'Ok'
                  and create['ref'] == '/datasets/' + state['ref']
                  and create['url'] == 'https://www.kaggle.com/datasets/' + state['ref'],
                  'ORIGINAL_CREATE_ACK', 'The exact original Create ACK must bind the one fixed target.')
        meta = json.loads(raws['VERIFY_00.response.json'])
        C.require(type(meta.get('id')) is int and meta['id'] == state['dataset_id'] and meta['id'] > 0
                  and meta.get('ref') == state['ref'] and meta.get('ownerRef') == original['account']['username']
                  and meta.get('isPrivate') is True
                  and type(meta.get('currentVersionNumber')) is int and meta['currentVersionNumber'] == 1,
                  'ORIGINAL_PRIVATE_VERSION', 'The original provider metadata must bind private version one.')
        expected = [f['name'] for f in original['manifest']['files']]
        listed = json.loads(raws['VERIFY_00_FILES.response.json'])
        rows = listed.get('datasetFiles')
        C.require(isinstance(rows, list) and len(rows) == 6
                  and sorted(x['name'] for x in rows) == sorted(expected)
                  and listed.get('nextPageToken') in (None,'')
                  and raws['VERIFY_00_DOWNLOAD_00.error_response.bin'] == b'',
                  'ORIGINAL_LIST_AND_REDIRECT', 'The complete six-file list and actual empty 302 body must be preserved.')
        last = state['events'][-2]
        C.require(last['stage'] == 'VERIFY_00_DOWNLOAD_00_UNKNOWN'
                  and last['error']['code'] == 'HTTP_ERROR'
                  and last['error']['details']['http_status'] == 302,
                  'ORIGINAL_HTTP302', 'The original failed route must be the actual observed HTTP302.')
        sidecar = parent / SLOT
        C.require(not sidecar.exists() and not sidecar.is_symlink(),
                  'READBACK_SLOT_SPENT', 'This read-only slot is not refreshed by a new source or request.')
        space = os.statvfs(parent)
        needed = sum(f['bytes'] for f in original['manifest']['files']) + P.READBACK_JOURNAL_RESERVE
        C.require(space.f_bavail * space.f_frsize >= needed, 'READBACK_SPACE',
                  'All six whole files and the original journal reserve must fit before a read.')
        sidecar.mkdir(mode=0o700, exist_ok=False)
        P.sync_directory(parent)  # Even a failure here leaves this fixed sidecar spent.
        self.path = sidecar
        self.r = copy.deepcopy(state)
        self.r['readback_method'] = METHOD
        self.r['readback_source_sha256'] = self.readback_sha256
        self.r['original_state_sha256'] = P.digest(raws['STATE.json'])
        self._original_state_sha256 = self.r['original_state_sha256']
        self._original_dataset_id = meta['id']
        P.create_bytes(sidecar / 'PRIOR_STATE.original.json', raws['STATE.json'])
        P.create_bytes(sidecar / 'REQUEST.original.json', raws['REQUEST.json'])
        P.create_bytes(sidecar / 'CLAIM.json', P.canonical(dict(
            schema='hepta-readonly-redirect-claim-v1', method=METHOD, slot=SLOT,
            readback_source_sha256=self.readback_sha256,
            original_write_source_sha256=self.source_sha256, original_request_id=key,
            closed_journal_pins=self.closed_pins, closed_terminal_pins=self.closed_terminal_pins,
            provider_write_routes=[], automatic_retry=False)) + b'\n')
        self._save()
        self._admitted_key = key
        self._original_request = original
        self.transport.arm_readback(original['account']['username'], state['slug'],
                                    original['manifest']['files'], meta['id'])
        self.transport.download_receipt_sink = self._save_download_receipt
        self._stage('READONLY_REDIRECT_CLAIMED', {'prior_events':32,'provider_write_calls':0})
        return original

    def _save_download_receipt(self, record):
        label = 'ANONYMOUS_GET_%02d' % record['ordinal']
        raw = P.canonical(record) + b'\n'
        C.require(len(raw) <= P.MAX_STATE, 'GET_RECEIPT_LIMIT', 'The bounded parsed response receipt exceeded its cap.')
        P.create_bytes(self.path / (label + '.receipt.json'), raw)
        self._stage(label + ('_ACK' if record['complete'] else '_UNKNOWN'), {
            'receipt_bytes':len(raw), 'receipt_sha256':P.digest(raw),
            'saved_prefix_bytes':record['saved_bytes'],
            'saved_prefix_sha256':record['saved_prefix_sha256'],
            'local_cpu_prefix_seconds':record['local_cpu_prefix_seconds'],
            'wall_prefix_seconds':record['wall_prefix_seconds']})

    def _retain_redirect(self, label):
        result = {}
        self._last_redirect_retention = result
        for suffix, raw in (
                ('.sdk_wire_request.json', self.transport.last_redirect_wire),
                ('.http_body.bin', self.transport.last_redirect_body)):
            if isinstance(raw, bytes):
                C.require(len(raw) <= P.MAX_RESPONSE_PREFIX, 'REDIRECT_PREFIX_LIMIT',
                          'The actual bounded request/response prefix exceeded its cap.')
                P.create_bytes(self.path / (label + suffix), raw)
                result[suffix] = {'bytes':len(raw),'sha256':P.digest(raw)}
        observed = self.transport.last_redirect
        if observed is not None:
            raw = P.canonical(observed) + b'\n'
            C.require(len(raw) <= P.MAX_STATE, 'REDIRECT_METADATA_LIMIT',
                      'The parsed original header receipt exceeded its fixed cap.')
            P.create_bytes(self.path / (label + '.http_metadata.json'), raw)
            result['.http_metadata.json'] = {'bytes':len(raw),'sha256':P.digest(raw)}
        return result

    def _rpc(self, label, action, values, mutation=False):
        C.require(mutation is False and action in ('dataset_get','dataset_list','dataset_download'),
                  'READONLY_ROUTE', 'This observation exposes only Get/List/Download.')
        if action != 'dataset_download':
            result = P.DatasetManager._rpc(self, label, action, values, mutation=False)
            if action == 'dataset_get':
                C.require(result.get('id') == self._original_dataset_id,
                          'DATASET_ID_CHANGED', 'The newly read canonical ID differs from the exact original metadata.')
            return result
        count = sum(e['stage'].startswith('VERIFY_') and e['stage'].endswith('_DISPATCHED')
                    for e in self.r['events'])
        C.require(count < 32, 'OBSERVATION_LIMIT', 'The original read-only RPC budget remains bounded.')
        request = P.canonical(values) + b'\n'
        C.require(len(request) <= P.MAX_RPC_REQUEST, 'RPC_REQUEST_LIMIT', 'Versioned raw request exceeds its cap.')
        P.create_bytes(self.path / (label + '.request.json'), request)
        self._stage(label + '_DISPATCHED', {'mutation':False,'response_contract':'HTTP302'})
        started, cpu = time.monotonic(), time.process_time()
        retained = False
        self._last_redirect_retention = {}
        try:
            result = self.transport.call(action, values, mutation=False)
            retained = True
            evidence = self._retain_redirect(label)
            C.require(result.get('derived_from_original_http302') is True,
                      'DERIVED_CAPABILITY_REQUIRED', 'The capability must derive only from the retained original response.')
            raw = P.canonical(dict(schema='hepta-derived-download-capability-v1',
                original_response_files=evidence, value=result)) + b'\n'
            P.create_bytes(self.path / (label + '.capability.derived.json'), raw)
            self._stage(label + '_ACK', {'http_status':302,'capability_derived_not_provider_json':True,
                'capability_bytes':len(raw),'capability_sha256':P.digest(raw),
                'original_response_files':evidence,
                'local_cpu_prefix_seconds':time.process_time()-cpu,
                'wall_prefix_seconds':time.monotonic()-started})
            return result
        except Exception as exc:
            evidence = self._last_redirect_retention if retained else self._retain_redirect(label)
            error = exc.as_dict() if isinstance(exc, AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            self._stage(label + '_UNKNOWN', {'error':error,'original_response_files':evidence,
                'local_cpu_prefix_seconds':time.process_time()-cpu,
                'wall_prefix_seconds':time.monotonic()-started})
            raise

    def _public(self):
        result = P.DatasetManager._public(self)
        result.update(method=METHOD, slot=SLOT, source_sha256=self.readback_sha256,
            original_write_source_sha256=self.source_sha256,
            original_state_sha256=self._original_state_sha256, previous_journal_rewritten=False,
            provider_write_calls=0, original_write_terminal_preserved=True,
            original_readback_terminal_preserved=True)
        return result

    def observe(self, key):
        C.require(not self._observe_started, 'READBACK_ALREADY_ATTEMPTED',
                  'This process cannot repeat an observation after success, failure or uncertainty.')
        self._observe_started = True
        return P.DatasetManager.observe(self, key)

    def complete_once(self, *args, **kwargs):
        raise AdapterError('READONLY_ROUTE', 'No provider write operation exists in this entry.')

    def continue_once(self, *args, **kwargs):
        raise AdapterError('READONLY_ROUTE', 'No provider write operation exists in this entry.')

    def create(self, *args, **kwargs):
        raise AdapterError('READONLY_ROUTE', 'No provider write operation exists in this entry.')
