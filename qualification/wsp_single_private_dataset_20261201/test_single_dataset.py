"""Offline integration controls: real files/fsync and official SDK serialization.

Only HTTP request/response delivery and authentication are manufactured. No
provider is contacted. Whole PUT/GET, framing, URL guards, transaction journals,
and the actual installed pinned Kaggle SDK serializer execute unchanged.
"""
import contextlib
from email.message import Message
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'inherited')]
import single_dataset as S
import dataset_transport as T
import private_dataset as P
import blob_upload_transport as U
import download_redirect as D
from kaggle_transport import AdapterError, RemoteError

UPLOAD = 'https://www.googleapis.com/upload/storage/v1/b/fixture-only-bucket/o?uploadType=resumable&upload_id=fixture_only_capability'
DOWNLOAD = 'https://storage.googleapis.com/fixture-only-bucket/data.zip?fixture=only'


class Response:
    def __init__(self, status, body=b'', headers=()):
        self.status, self.body, self.position = status, body, 0
        self.headers = Message()
        for k,v in headers:
            self.headers[k] = str(v)
    def read(self, amount=-1):
        end = len(self.body) if amount < 0 else self.position + amount
        out = self.body[self.position:end]
        self.position += len(out)
        return out
    def close(self): pass
    def __enter__(self): return self
    def __exit__(self, *args): pass


class World:
    def __init__(self, file, payload):
        self.file, self.payload = file, payload
        self.rpc_calls, self.put_calls, self.get_calls = [], 0, 0
        self.created, self.fail_create, self.bad_put, self.bad_get = None, False, False, False
        self.meta_override = {}
        self.api_redirects = 0
    def rpc(self, t, action, values, *, mutation=False):
        self.rpc_calls.append((action, dict(values), mutation))
        if action == 'blob_start':
            out = {'token':'fixture-original-token', 'createUrl':UPLOAD}
        elif action == 'dataset_create':
            self.created = dict(values)
            if self.fail_create:
                t.last_response_bytes = None
                t.last_response_complete = None
                raise RemoteError('TRANSPORT_ERROR', 'Manufactured missing Create ACK.', ambiguous=True)
            out = {'ref':values['owner_slug'] + '/' + values['slug'], 'error':''}
        elif action == 'dataset_get':
            assert self.created is not None
            out = dict(id=314159, ref=self.created['owner_slug'] + '/' + self.created['slug'],
                       ownerRef=self.created['owner_slug'], isPrivate=True, currentVersionNumber=1)
            out.update(self.meta_override)
        elif action == 'dataset_list':
            out = {'datasetFiles':[{'name':self.file['name']}], 'nextPageToken':''}
        else:
            raise AssertionError('UNEXPECTED_RPC_' + action)
        t.last_response_bytes = P.canonical(out)
        t.last_response_complete = True
        return out
    def open(self, request, timeout=None):
        headers = {k.lower():v for k,v in request.header_items()}
        method = request.get_method()
        if method == 'PUT':
            assert request.full_url == UPLOAD
            assert 'authorization' not in headers and 'cookie' not in headers
            assert headers.get('content-length') == str(len(self.payload))
            assert headers.get('content-range') == 'bytes 0-%d/%d' % (len(self.payload)-1, len(self.payload))
            body = bytearray()
            while True:
                block = request.data.read(37)
                if not block: break
                body.extend(block)
            assert bytes(body) == self.payload
            self.put_calls += 1
            return Response(200, b'', [('Content-Length', 9 if self.bad_put else 0)])
        if method == 'GET':
            assert request.full_url == DOWNLOAD
            assert 'authorization' not in headers and 'cookie' not in headers
            self.get_calls += 1
            body = bytes([self.payload[0] ^ 1]) + self.payload[1:] if self.bad_get else self.payload
            return Response(200, body, [('Content-Length',len(body))])
        assert method == 'POST' and request.full_url == 'https://api.kaggle.com/v1/datasets.DatasetApiService/DownloadDataset'
        assert headers.get('authorization') == 'Bearer fixture-only-not-a-credential'
        wire = json.loads(request.data)
        assert wire['datasetVersionNumber'] == 1 and wire['raw'] is True
        assert wire['fileName'] == self.file['name']
        self.api_redirects += 1
        return Response(302, b'', [('Content-Length',0), ('Location',DOWNLOAD)])


class Controls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='hepta-single-dataset-offline-')
        self.root = Path(self.temp.name)
        self.payload = b'public-offline-fixture-unchanged-whole-file\n' * 47
        src = self.root / 'fixture.zip'
        src.write_bytes(self.payload); src.chmod(0o600)
        self.file = dict(name='fixture.zip', logical_name='fixture.zip', path=str(src),
                         bytes=len(self.payload), sha256=hashlib.sha256(self.payload).hexdigest())
        self.protocol = dict(request_id='single-fixture-v1', input={k:self.file[k] for k in ('name','logical_name','bytes','sha256')})
        self.manifest = P.canonical(dict(schema='hepta-private-dataset-input-v1',
            resource_profile='renewal-whole-input-128m-256m-v1', title='Private fixture input',
            license_name='other', description='Private offline fixture only.', files=[self.file])) + b'\n'
        self.world = World(self.file, self.payload)
        w = self.world
        self.patches = [patch.object(T.DatasetTransport, '_request', lambda t,a,v,mutation=False: w.rpc(t,a,v,mutation=mutation)),
                        patch('urllib.request.build_opener', lambda *args: w)]
        for p in self.patches: p.start()
    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.temp.cleanup()
    def manager(self, read=False):
        cls = S.SingleReadTransport if read else S.SingleUploadTransport
        t = cls(timeout=45, expected_username='fixtureowner')
        t._loaded = True; t.token = 'fixture-only-not-a-credential'; t.credential_method='fixture'
        t._account = {'username':'fixtureowner', 'authenticated':True}
        return S.SingleDatasetManager(t, self.root / 'state', source_sha256='a'*64, protocol=self.protocol)
    def create(self, manager=None):
        m = manager or self.manager()
        with m.locked(): result = m.create(self.protocol['request_id'], self.manifest)
        return result
    def observe(self):
        m = self.manager(read=True)
        with m.locked(): return m.observe(self.protocol['request_id'])
    def test_create_original_sdk_private_once_and_whole_readback(self):
        self.assertEqual(self.create()['status'], 'CREATE_ACK_PENDING_READBACK')
        self.assertEqual(self.create()['status'], 'CREATE_ACK_PENDING_READBACK')
        self.assertEqual([a for a,_,_ in self.world.rpc_calls], ['blob_start','dataset_create'])
        self.assertEqual(self.world.put_calls, 1)
        out = self.observe()
        self.assertTrue(out['whole_inputs_verified'])
        self.assertFalse(out['remote_effect_unknown'])
        self.assertTrue(out['dataset_source'].endswith('/1'))
        self.assertEqual(self.world.get_calls, 1)
        self.assertEqual(self.observe()['dataset_source'], out['dataset_source'])
        self.assertEqual(self.world.get_calls, 1)
        self.assertNotIn('dataset_get', [a for a,_,_ in self.world.rpc_calls[:2]])
    def test_partial_put_ack_stops_before_create_and_never_replays(self):
        self.world.bad_put = True
        out = self.create()
        self.assertEqual(out['status'], 'UNKNOWN_NO_WRITE_REPLAY')
        self.assertFalse(out['dataset_create_attempted'])
        self.assertEqual(self.create()['status'], out['status'])
        self.assertEqual([a for a,_,_ in self.world.rpc_calls], ['blob_start'])
        self.assertEqual(self.world.put_calls, 1)
        self.assertIsNone(self.observe()['dataset_source'])
    def test_unknown_create_reconciles_readonly_without_second_create(self):
        self.world.fail_create = True
        out = self.create()
        self.assertTrue(out['dataset_create_attempted'])
        self.assertFalse(out['create_ack_retained'])
        self.assertIsNone(out['dataset_source'])
        self.assertEqual(self.create()['status'], 'UNKNOWN_NO_WRITE_REPLAY')
        got = self.observe()
        self.assertTrue(got['whole_inputs_verified'])
        self.assertFalse(got['create_ack_retained'])
        self.assertEqual(sum(a=='dataset_create' for a,_,_ in self.world.rpc_calls), 1)
    def test_wrong_privacy_version_owner_and_id_do_not_get_file(self):
        self.create()
        for override in ({'isPrivate':False}, {'currentVersionNumber':2}, {'ownerRef':'other'}, {'id':True}):
            self.world.meta_override = override
            out = self.observe()
            self.assertFalse(out['whole_inputs_verified'])
            self.assertEqual(out['failure']['code'], 'DATASET_IDENTITY')
        self.assertEqual(self.world.get_calls, 0)
    def test_wrong_whole_sha_rejected_then_fresh_readonly_observation(self):
        self.create(); self.world.bad_get = True
        out = self.observe()
        self.assertFalse(out['whole_inputs_verified']); self.assertIsNone(out['dataset_source'])
        self.assertEqual(out['failure']['code'], 'DOWNLOAD_WHOLE_IDENTITY')
        self.world.bad_get = False
        out = self.observe()
        self.assertTrue(out['whole_inputs_verified']); self.assertEqual(out['observation_count'],2)
        self.assertEqual(self.world.put_calls,1)
    def test_no_unsafe_routes_or_double_put(self):
        m = self.manager()
        for action in ('kernel_get','dataset_get','dataset_update','dataset_delete','dataset_create_version'):
            with self.assertRaises(AdapterError): m.transport._request(action, {}, mutation=True)
        self.create(m)
        raw = (m.path / 'BLOB_00.response.json').read_bytes()
        with self.assertRaises(AdapterError): m.transport.put_next(raw,self.file)
        r = self.manager(read=True).transport
        for action in ('blob_start','dataset_create','dataset_delete'):
            with self.assertRaises(AdapterError): r._request(action,{},mutation=True)
        self.assertEqual(self.world.put_calls,1)
    def test_incomplete_local_claim_is_spent_without_rpc(self):
        m = self.manager()
        (m.root / self.protocol['request_id']).mkdir(mode=0o700)
        with m.locked(), self.assertRaises(FileNotFoundError):
            m.create(self.protocol['request_id'],self.manifest)
        self.assertEqual(self.world.rpc_calls, [])
    def test_manifest_conflict_and_source_symlink_rejected(self):
        m = json.loads(self.manifest); m['files'][0]['sha256']='0'*64
        with self.assertRaises(AdapterError): self.create_with_raw(P.canonical(m))
        link = self.root / 'alias.zip'; link.symlink_to(self.file['path'])
        m = json.loads(self.manifest); m['files'][0]['path']=str(link)
        with self.assertRaises(AdapterError): self.create_with_raw(P.canonical(m))
        self.assertEqual(self.world.rpc_calls, [])
    def create_with_raw(self,raw):
        m=self.manager()
        with m.locked(): return m.create(self.protocol['request_id'],raw)
    def test_purpose_separated_url_guards(self):
        U.upload_response(P.canonical({'token':'fixture','createUrl':UPLOAD}))
        D.location_url(DOWNLOAD)
        bad_uploads=[DOWNLOAD,UPLOAD.replace('www.googleapis.com','www.googleapis.com.attacker.example'),
                     UPLOAD.replace('https://','https://u:p@'), UPLOAD+'#fragment', UPLOAD+'&uploadType=resumable',
                     UPLOAD.replace('/upload/storage','/other/storage')]
        for url in bad_uploads:
            with self.assertRaises(AdapterError): U.upload_response(P.canonical({'token':'fixture','createUrl':url}))
        for url in [UPLOAD,DOWNLOAD.replace('/data.zip','/../data.zip'),DOWNLOAD.replace('storage.googleapis.com','attacker.example')]:
            with self.assertRaises(AdapterError): D.location_url(url)
    def test_original_sdk_wire_forbids_nonzero_or_boolean_existing_id(self):
        values=dict(owner_slug='fixtureowner',slug='hepta-input-'+'a'*32,title='Private fixture',
                    license_name='other',is_private=True,files=[{'token':'fixture-token'}],description='Private fixture.')
        real=json.loads(S.validate_create_one(values))
        self.assertIs(real['isPrivate'],True)
        for bad in (1, True, '0'):
            with patch.object(T,'sdk_payload',return_value=dict(real,id=bad)), self.assertRaises(AdapterError):
                S.validate_create_one(values)
        for bad in ([], [{'token':'different'}], real['files']*2):
            with patch.object(T,'sdk_payload',return_value=dict(real,files=bad)), self.assertRaises(AdapterError):
                S.validate_create_one(values)


if __name__ == '__main__':
    started, cpu = time.monotonic(),time.process_time()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    receipt=dict(schema='hepta-single-dataset-offline-controls-v1',provider_calls=0,
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        success=result.wasSuccessful(), wall_seconds=time.monotonic()-started,
        cpu_seconds=time.process_time()-cpu,
        scope='Actual pinned SDK serializer, local fsync/journals, inherited URL/framing/whole PUT/GET. HTTP delivery and authentication manufactured.')
    print(json.dumps(receipt,sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
