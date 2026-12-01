"""Exactly two offline real-ledger controls; provider and SDK wire are mocked."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import server_create_only as C
import private_dataset as P
import dataset_transport as T
from kaggle_transport import AdapterError, RemoteError

COUNTS = dict(real_provider_calls=0, model_calls=0, scientific_entropy=0,
              mock_blob_starts=0, mock_whole_puts=0, mock_creates=0,
              mock_readback_rpcs=0, real_whole_input_reads=0,
              original_journals_byte_unchanged=0)


def wire(action, values):
    if action != 'dataset_create':
        raise AssertionError('Only the Create SDK serialization seam is expected.')
    return dict(ownerSlug=values['owner_slug'], slug=values['slug'], title=values['title'],
        licenseName=values['license_name'], isPrivate=values['is_private'],
        files=values['files'], description=values['description'], id=0)


class Fixture:
    def __init__(self, root):
        self.root = Path(root)
        self.state_root = self.root / 'state'
        self.state_root.mkdir(mode=0o700)
        self.inputs = self.root / 'inputs'
        self.inputs.mkdir(mode=0o700)
        self.key = 'public-original-dataset-request'
        self.account = dict(authenticated=True, username='tester', user_id=123,
            scope='resources.admin:*', method='oauth', verification='official_token_introspection',
            expires_unix=2000000000)
        files = []
        self.file_bytes = {}
        for i in range(6):
            name = 'input_%d.bin' % i
            raw = ('public-whole-file-%d\n' % i).encode()
            path = self.inputs / name
            P.create_bytes(path, raw)
            files.append(dict(name=name, logical_name=name, path=str(path),
                              bytes=len(raw), sha256=P.digest(raw)))
            self.file_bytes[name] = raw
        self.manifest = dict(schema='hepta-private-dataset-input-v1',
            resource_profile='renewal-whole-input-128m-256m-v1', title='Public manufactured inputs',
            license_name='other', description='Six manufactured public files; no private inputs.', files=files)
        self.manifest_raw = P.canonical(self.manifest) + b'\n'
        self.request = dict(request_id=self.key, account=self.account, manifest=self.manifest,
            manifest_sha256=P.digest(self.manifest_raw), source_sha256=C.OLD_SOURCE)
        self.request_raw = P.canonical(self.request) + b'\n'
        self.slug = 'hepta-input-' + P.digest(P.canonical([
            'tester', self.key, self.request['manifest_sha256'], C.OLD_SOURCE]))[:32]
        self.ref = 'tester/' + self.slug
        self.error_raw = P.canonical(dict(code=403, status='PERMISSION_DENIED',
            message="Permission 'datasets.get' was denied"))
        error = dict(code='HTTP_ERROR', message='Dataset HTTP request failed.', details=dict(
            api_error_code=403, api_error_status='PERMISSION_DENIED', denied_permission='datasets.get',
            rpc_action='dataset_get', http_status=403, remote_effect_unknown=False))
        self.state = dict(schema='hepta-private-dataset-journal-v1', request_id=self.key,
            account=self.account, request_sha256=P.digest(self.request_raw),
            manifest_sha256=self.request['manifest_sha256'], source_sha256=C.OLD_SOURCE,
            ref=self.ref, slug=self.slug, status='UNKNOWN_NO_WRITE_REPLAY', create_attempted=False,
            resource_profile=self.manifest['resource_profile'], events=[
                dict(stage='ABSENCE_DISPATCHED', mutation=False, unix_time=1),
                dict(stage='ABSENCE_UNKNOWN', error=copy.deepcopy(error), unix_time=2,
                     response=dict(observed=True, complete=True, bytes=len(self.error_raw),
                                   sha256=P.digest(self.error_raw), path='ABSENCE.error_response.bin')),
                dict(stage='UNKNOWN_NO_WRITE_REPLAY', error=copy.deepcopy(error), unix_time=3)])
        self.path = self.state_root / self.key
        self.path.mkdir(mode=0o700)
        self.refresh()

    def refresh(self):
        self.raws = {'REQUEST.json': self.request_raw, 'STATE.json': P.canonical(self.state) + b'\n',
                    'INPUT_MANIFEST.original.json': self.manifest_raw,
                    'ABSENCE.error_response.bin': self.error_raw,
                    'ABSENCE.request.json': P.canonical(dict(owner_slug='tester', dataset_slug=self.slug)) + b'\n'}
        for name, raw in self.raws.items():
            p = self.path / name
            if p.exists():
                # Manufacturing a distinct original fixture, never altering an admitted transaction.
                with p.open('wb') as f:
                    f.write(raw); f.flush(); os.fsync(f.fileno())
            else:
                P.create_bytes(p, raw)
        self.pins = {n: dict(bytes=len(b), sha256=P.digest(b)) for n, b in self.raws.items()}

    def unchanged(self, test):
        test.assertEqual({n: (self.path / n).read_bytes() for n in self.raws}, self.raws)
        COUNTS['original_journals_byte_unchanged'] += 1


class MockTransport(C.ScopedTransport):
    def __init__(self, fixture, outcome='ok'):
        super().__init__(timeout=45, credentials_file=None, expected_username='tester')
        self.fixture = fixture
        self.outcome = outcome
        self.calls = []
        self.puts = []
        self.downloads = []
        self.before_first_mutation = None

    def account(self):
        return copy.deepcopy(self.fixture.account)

    def backend(self, action, values, *, mutation=False):
        if mutation and not self.calls and self.before_first_mutation:
            self.before_first_mutation()
        self.calls.append((action, copy.deepcopy(values), mutation))
        if action == 'blob_start':
            COUNTS['mock_blob_starts'] += 1
            answer = dict(token='public-token-' + values['name'],
                          createUrl='https://storage.googleapis.com/public/' + values['name'])
        elif action == 'dataset_create':
            COUNTS['mock_creates'] += 1
            if self.outcome == 'collision':
                answer = dict(error='Already exists')
            elif self.outcome == 'http409':
                self.last_response_bytes = b'{"code":409,"message":"Already exists"}'
                self.last_response_complete = True
                raise RemoteError('HTTP_ERROR', 'Manufactured conflict', status=409, ambiguous=True)
            elif self.outcome == 'unknown':
                self.last_response_bytes = b'{"response_prefix":'
                self.last_response_complete = False
                raise RemoteError('TRANSPORT_ERROR', 'Manufactured incomplete response', ambiguous=True)
            else:
                answer = dict(ref=self.fixture.ref)
        elif action == 'dataset_get':
            COUNTS['mock_readback_rpcs'] += 1
            answer = dict(id=123456, ref=self.fixture.ref, ownerRef='tester',
                          isPrivate=True, currentVersionNumber=1)
        elif action == 'dataset_list':
            COUNTS['mock_readback_rpcs'] += 1
            assert values['dataset_version_number'] == 1
            answer = dict(datasetFiles=[{'name': n} for n in self.fixture.file_bytes])
        elif action == 'dataset_download':
            COUNTS['mock_readback_rpcs'] += 1
            assert values['dataset_version_number'] == 1 and values['raw'] is True
            answer = dict(request=dict(url='https://storage.googleapis.com/public/' + values['file_name']))
        else:
            raise AssertionError('Unexpected mock route: ' + action)
        self.last_response_bytes = P.canonical(answer)
        self.last_response_complete = True
        return answer

    def put_blob(self, url, path, *, expected_size, expected_sha256):
        P.read_input(path, expected_size, expected_sha256)
        COUNTS['real_whole_input_reads'] += 1
        COUNTS['mock_whole_puts'] += 1
        self.puts.append(Path(path).read_bytes())
        return dict(http_status=200, response_bytes=0, response_sha256=P.digest(b''),
                    bytes_sent_expected=expected_size, api_authorization_sent=False,
                    redirects=0, automatic_retries=0)

    def download(self, url, target, *, expected_size, max_bytes, require_content_length):
        assert expected_size == max_bytes and require_content_length is True
        name = url.rsplit('/', 1)[1]
        raw = self.fixture.file_bytes[name]
        assert len(raw) == expected_size
        P.create_bytes(target, raw)
        self.downloads.append(name)
        return dict(bytes=len(raw), sha256=P.digest(raw))


def manager(fixture, transport, source='1' * 64):
    return C.Continuation(transport, fixture.state_root, source_sha256=source,
                          original_pins=fixture.pins)


class ContinuationControls(unittest.TestCase):
    def test_original_no_write_admission_and_single_private_create_readback(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(T, 'sdk_payload', wire), \
                mock.patch.object(T.DatasetTransport, '_request', MockTransport.backend):
            f = Fixture(td); t = MockTransport(f); m = manager(f, t)
            completed_syncs = []
            original_sync = P.sync_directory
            def sync(path):
                original_sync(path); completed_syncs.append(str(path))
            def at_first_mutation():
                self.assertIn(str(f.path), completed_syncs)
                for name in ('CLAIM.json', 'REQUEST.json', 'STATE.json'):
                    self.assertTrue((f.path / C.SLOT / name).is_file())
                self.assertEqual(json.loads((f.path / C.SLOT / 'STATE.json').read_bytes())['create_attempted'], False)
            t.before_first_mutation = at_first_mutation
            with m.locked(), mock.patch.object(P, 'sync_directory', sync):
                another = manager(f, MockTransport(f))
                with self.assertRaisesRegex(AdapterError, 'locked'):
                    with another.locked():
                        self.fail('Concurrent account lock admitted.')
                result = m.continue_once(f.key)
                self.assertEqual(result['status'], 'CREATE_ACK_PENDING_READBACK')
                self.assertIsNone(result['dataset_source'])
                self.assertEqual([a for a, _, _ in t.calls], ['blob_start'] * 6 + ['dataset_create'])
                sent = t.calls[-1][1]
                self.assertEqual(set(sent), C.CREATE_FIELDS)
                self.assertTrue(sent['is_private'])
                self.assertEqual((sent['owner_slug'], sent['slug']), ('tester', f.slug))
                self.assertEqual(len(t.puts), 6)
                before = len(t.calls)
                self.assertEqual(m.continue_once(f.key)['status'], result['status'])
                self.assertEqual(len(t.calls), before)
                result = m.observe(f.key)
                self.assertEqual(result['status'], 'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED')
                self.assertEqual(result['dataset_source'], f.ref + '/1')
                self.assertEqual(len(result['verified_files']), 6)
                for name, raw in f.file_bytes.items():
                    self.assertEqual((f.path / C.SLOT / 'download' / name).read_bytes(), raw)
            f.unchanged(self)
            t2 = MockTransport(f)
            changed = manager(f, t2, '2' * 64)
            with changed.locked():
                with self.assertRaisesRegex(AdapterError, 'cannot be refreshed'):
                    changed.continue_once(f.key)
            self.assertEqual(t2.calls, [])
        for bad in ('write_attempt', 'extra_blob', 'partial_error', 'changed_target'):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as td:
                f = Fixture(td)
                if bad == 'write_attempt': f.state['create_attempted'] = True
                if bad == 'extra_blob': f.state['events'].append(dict(stage='BLOB_00_DISPATCHED', mutation=True))
                if bad == 'partial_error': f.state['events'][1]['response']['complete'] = False
                if bad == 'changed_target': f.state['slug'] += '-different'
                f.refresh(); t = MockTransport(f); m = manager(f, t)
                with m.locked(), self.assertRaises(AdapterError):
                    m.continue_once(f.key)
                self.assertEqual(t.calls, [])
                self.assertFalse((f.path / C.SLOT).exists())
                f.unchanged(self)

    def test_collision_unknown_prefix_and_fixed_slot_never_replayed(self):
        for outcome in ('collision', 'http409', 'unknown'):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as td, \
                    mock.patch.object(T, 'sdk_payload', wire), \
                    mock.patch.object(T.DatasetTransport, '_request', MockTransport.backend):
                f = Fixture(td); t = MockTransport(f, outcome); m = manager(f, t)
                with m.locked():
                    result = m.continue_once(f.key)
                    self.assertEqual(result['status'], 'UNKNOWN_NO_WRITE_REPLAY')
                    self.assertTrue(result['create_attempted'])
                    self.assertFalse(result['whole_inputs_verified'])
                    self.assertIsNone(result['dataset_source'])
                    self.assertEqual(sum(a == 'dataset_create' for a, _, _ in t.calls), 1)
                    expected_prefix = t.last_response_bytes
                    name = 'CREATE.response.json' if outcome == 'collision' else 'CREATE.error_response.bin'
                    self.assertEqual((f.path / C.SLOT / name).read_bytes(), expected_prefix)
                    if outcome == 'unknown':
                        event = next(e for e in result['events'] if e['stage'] == 'CREATE_UNKNOWN')
                        self.assertFalse(event['response']['complete'])
                    before = (copy.deepcopy(t.calls), list(t.puts))
                    m.continue_once(f.key)
                    self.assertEqual((t.calls, t.puts), before)
                f.unchanged(self)
        with tempfile.TemporaryDirectory() as td, mock.patch.object(T, 'sdk_payload', wire):
            f = Fixture(td); t = MockTransport(f); m = manager(f, t)
            original_sync = P.sync_directory
            def fail_parent(path):
                if Path(path) == f.path:
                    raise OSError('Manufactured parent fsync failure after slot mkdir')
                return original_sync(path)
            with m.locked(), mock.patch.object(P, 'sync_directory', fail_parent):
                with self.assertRaisesRegex(OSError, 'parent fsync'):
                    m.continue_once(f.key)
            self.assertTrue((f.path / C.SLOT).is_dir())
            self.assertFalse((f.path / C.SLOT / 'REQUEST.json').exists())
            with m.locked(), self.assertRaises(FileNotFoundError):
                m.continue_once(f.key)
            self.assertEqual(t.calls, [])
            f.unchanged(self)
        values = dict(owner_slug='tester', slug='unchanged-public-target', title='Public input',
                      license_name='other', is_private=True,
                      files=[{'token': 'public-token'} for _ in range(6)], description='Public fixture')
        for name in C.ID_FIELDS:
            for bad in (1, -1, True, None, '0'):
                with self.subTest(field=name, value=bad), mock.patch.object(T, 'sdk_payload',
                        lambda action, fields, n=name, b=bad: dict(wire(action, fields), **{n: b})):
                    with self.assertRaisesRegex(AdapterError, 'Existing Dataset'):
                        C.validate_create(values)
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td); t = MockTransport(f)
            for route in ('dataset_version', 'dataset_update', 'dataset_delete', 'kernel_get', 'quota'):
                with self.subTest(route=route), self.assertRaisesRegex(AdapterError, 'no Version'):
                    t._request(route, {}, mutation=True)
            with self.assertRaisesRegex(AdapterError, 'already been spent'):
                t._request('dataset_create', values, mutation=True)
            self.assertEqual(t.calls, [])


if __name__ == '__main__':
    os.umask(0o077)
    began, cpu = time.monotonic(), time.process_time()
    names = ['test_original_no_write_admission_and_single_private_create_readback',
             'test_collision_unknown_prefix_and_fixed_slot_never_replayed']
    suite = unittest.TestSuite(ContinuationControls(name) for name in names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    receipt = dict(schema='hepta-dataset-continuation-public-controls-v1',
        status='PASS' if result.wasSuccessful() and result.testsRun == 2 else 'FAIL',
        controls=names, tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        counts=COUNTS, self_cpu_before_final=time.process_time()-cpu,
        wall_before_final=time.monotonic()-began,
        original_twelve_controls_repeated=False, actual_sdk_or_server_qualified=False,
        private_inputs=False, scientific_execution=False)
    raw = json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    P.create_bytes(Path(os.environ['CONTINUATION_CONTROL_OUTPUT']) / 'CONTROL_RESULT.json', raw)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    raise SystemExit(0 if receipt['status'] == 'PASS' else 1)
