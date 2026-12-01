"""Two offline interface controls; only public files and a real local journal.

The old fixture class supplies manufactured data. None of its old test cases
is loaded or executed. OAuth, SDK serialization and all remote calls are fake.
The real new upload Request construction, counted body, guards and journal run.
"""
import copy
import email.message
import http.client
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import time
import unittest
from unittest import mock
import urllib.error

import blob_upload_repair as R
import blob_upload_transport as U
import dataset_transport as T
import private_dataset as P
import server_create_only as C
from kaggle_transport import AdapterError, NoRedirect
from test_continuation import Fixture, wire

COUNTS = dict(provider_calls=0, model_calls=0, scientific_entropy=0,
    manufactured_prior_blob_acks=0, additional_mock_blob_starts=0,
    mock_whole_put_calls=0, mock_creates=0, mock_readback_rpcs=0,
    mock_body_bytes_consumed=0, previous_journal_unchanged_checks=0,
    returned_results_saved=0)


def retained_result(result):
    ordinal=COUNTS['returned_results_saved']
    P.create_bytes(Path(os.environ['CONTINUATION_CONTROL_OUTPUT']) /
        ('RETURNED_%02d.json'%ordinal),P.canonical(result)+b'\n')
    COUNTS['returned_results_saved']+=1
    return result


def response(name):
    return dict(token='public-token-' + name,
        createUrl='https://www.googleapis.com/upload/storage/v1/b/public-fixture/o?uploadType=resumable&upload_id=public-' + name.replace('.', '-'))


class PriorTransport(C.ScopedTransport):
    def __init__(self, fixture):
        super().__init__(timeout=45, credentials_file=None, expected_username='tester')
        self.fixture = fixture

    def account(self):
        return copy.deepcopy(self.fixture.account)

    def backend(self, action, values, *, mutation=False):
        assert action == 'blob_start' and mutation is True
        COUNTS['manufactured_prior_blob_acks'] += 1
        answer = response(values['name'])
        self.last_response_bytes = P.canonical(answer)
        self.last_response_complete = True
        return answer


def fake_rpc(transport, action, values, *, mutation=False):
    return transport.backend(action, values, mutation=mutation)


class Rig:
    def __init__(self, root):
        self.f = Fixture(root)
        self.f.error_raw = P.canonical({'error':dict(code=403, status='PERMISSION_DENIED',
            message="Permission 'datasets.get' was denied")})
        self.f.state['events'][1]['response'].update(bytes=len(self.f.error_raw),
                                                    sha256=P.digest(self.f.error_raw))
        self.f.refresh()
        self.prior = self.f.path / C.SLOT
        original = C.Continuation(PriorTransport(self.f), self.f.state_root,
            source_sha256=R.R2_SOURCE, original_pins=self.f.pins)
        with original.locked():
            stopped = original.continue_once(self.f.key)
        assert stopped['events'][-1]['error']['code'] == 'UNSAFE_DOWNLOAD_HOST'
        assert stopped['create_attempted'] is False
        self.prior_raws = {n:(self.prior/n).read_bytes() for n in R.PRIOR_NAMES}
        self.prior_pins = {n:dict(bytes=len(b),sha256=P.digest(b)) for n,b in self.prior_raws.items()}
        owner = dict(child_exit_code=4,reaped=True,automatic_retry=False,error=None,
                     entry_result={'ok':True,'result':stopped})
        native = dict(state='failed',exit_code=4,output_complete=True,output_durable=True,
            terminal_publication_confirmed=True,timed_out=False,automatic_retry=False,
            log_bytes={'stdout':{'seen':1,'stored':1},'stderr':{'seen':0,'stored':0}},
            log_truncated={'stdout':False,'stderr':False},log_synced={'stdout':True,'stderr':True},
            log_errors={'stdout':None,'stderr':None})
        self.terminals = {'PRIOR_TERMINAL.original.json':P.canonical(owner),
                          'PRIOR_NATIVE_STATUS.original.json':P.canonical(native)}
        self.terminal_pins = {n:dict(bytes=len(b),sha256=P.digest(b)) for n,b in self.terminals.items()}

    def manager(self, transport, source='a'*64):
        return R.UploadRepair(transport,self.f.state_root,source_sha256=source,
            original_pins=self.f.pins,prior_pins=self.prior_pins,
            terminal_raws=self.terminals,terminal_pins=self.terminal_pins)

    def unchanged(self, test):
        for n,b in self.f.raws.items():test.assertEqual((self.f.path/n).read_bytes(),b)
        for n,b in self.prior_raws.items():test.assertEqual((self.prior/n).read_bytes(),b)
        COUNTS['previous_journal_unchanged_checks'] += 1


class Transport(U.UploadTransport):
    def __init__(self, rig, outcome='ok'):
        super().__init__(timeout=45, credentials_file=None, expected_username='tester')
        self.rig = rig
        self.outcome = outcome
        self.calls = []
        self.put_urls = []
        self.before_put = None

    def account(self):
        return copy.deepcopy(self.rig.f.account)

    def backend(self, action, values, *, mutation=False):
        self.calls.append((action,copy.deepcopy(values),mutation))
        if action == 'blob_start':
            COUNTS['additional_mock_blob_starts'] += 1
            answer = response(values['name'])
        elif action == 'dataset_create':
            COUNTS['mock_creates'] += 1
            assert values['is_private'] is True and set(values) == C.CREATE_FIELDS
            assert values['files'] == [{'token':response(f['name'])['token']} for f in self.rig.f.manifest['files']]
            answer = {'ref':self.rig.f.ref}
        elif action == 'dataset_get':
            COUNTS['mock_readback_rpcs'] += 1
            answer = dict(id=1234,ref=self.rig.f.ref,ownerRef='tester',isPrivate=True,currentVersionNumber=1)
        elif action == 'dataset_list':
            COUNTS['mock_readback_rpcs'] += 1
            assert values['dataset_version_number'] == 1
            answer = {'datasetFiles':[{'name':n} for n in self.rig.f.file_bytes]}
        elif action == 'dataset_download':
            COUNTS['mock_readback_rpcs'] += 1
            assert values['dataset_version_number'] == 1 and values['raw'] is True
            answer = {'request':{'url':'https://storage.googleapis.com/public/' + values['file_name']}}
        else:
            raise AssertionError('Unexpected RPC')
        self.last_response_bytes=P.canonical(answer)
        self.last_response_complete=True
        return answer

    def download(self,url,target,*,expected_size,max_bytes,require_content_length):
        assert require_content_length is True and expected_size == max_bytes
        raw=self.rig.f.file_bytes[url.rsplit('/',1)[1]]
        assert len(raw)==expected_size
        P.create_bytes(target,raw)
        return dict(bytes=len(raw),sha256=P.digest(raw))

    def fake_opener_factory(self,*handlers):
        assert len(handlers)==1 and isinstance(handlers[0],NoRedirect)
        return Opener(self)


class Reply:
    def __init__(self,status,raw,declared=None):
        self.status=status;self.body=io.BytesIO(raw)
        self.headers=email.message.Message()
        self.headers['Content-Length']=str(len(raw) if declared is None else declared)
    def __enter__(self):return self
    def __exit__(self,*args):return None
    def read(self,n):return self.body.read(n)


class PartialHTTPError(urllib.error.HTTPError):
    def read(self,n=-1):raise http.client.IncompleteRead(b'{"error":',32)


class MemorySocket:
    def __init__(self,raw):self.raw=raw
    def makefile(self,mode):return io.BytesIO(self.raw)


class Opener:
    def __init__(self,transport):self.t=transport
    def open(self,request,timeout):
        t=self.t;f=t.rig.f.manifest['files'][t._put_completed]
        assert timeout==45 and request.get_method()=='PUT'
        assert request.full_url==response(f['name'])['createUrl']
        headers={k.lower():v for k,v in request.header_items()}
        assert set(headers)=={'content-type','content-length','content-range','user-agent'}
        assert headers['content-length']==str(f['bytes'])
        assert headers['content-range']=='bytes 0-%d/%d'%(f['bytes']-1,f['bytes'])
        assert headers['content-type']=='application/octet-stream'
        if t.before_put:t.before_put()
        chunks=[]
        while True:
            b=request.data.read(7)
            if not b:break
            chunks.append(b)
        body=b''.join(chunks)
        assert body==t.rig.f.file_bytes[f['name']]
        COUNTS['mock_body_bytes_consumed']+=len(body)
        COUNTS['mock_whole_put_calls']+=1
        t.put_urls.append(request.full_url)
        if t.outcome=='incomplete_http_error':
            raise PartialHTTPError(request.full_url,403,'manufactured',email.message.Message(),io.BytesIO(b''))
        if t.outcome=='timeout':raise TimeoutError('manufactured upload timeout')
        if t.outcome=='308':return Reply(308,b'partial')
        if t.outcome=='short_content_length':
            # Real stdlib HTTP framing, in memory: read(amt) returns this short
            # declared body without necessarily raising IncompleteRead.
            reply=http.client.HTTPResponse(MemorySocket(
                b'HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\n{"complete":true}'))
            reply.begin()
            return reply
        if t.outcome=='chunked_not_admitted':
            body=b'{"complete":true}'
            wire=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'
            wire+=('%x\r\n'%len(body)).encode()+body+b'\r\n0\r\n\r\n'
            reply=http.client.HTTPResponse(MemorySocket(wire))
            reply.begin()
            return reply
        return Reply(200,b'{"complete":true}')


class UploadRepairControls(unittest.TestCase):
    def test_saved_blob_once_then_original_remaining_uploads_and_private_readback(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(T,'sdk_payload',wire), \
                mock.patch.object(T.DatasetTransport,'_request',fake_rpc), \
                mock.patch.object(socket,'socket',side_effect=AssertionError('No network in public controls')):
            rig=Rig(td);t=Transport(rig);m=rig.manager(t)
            synced=[];real_sync=P.sync_directory
            def sync(p):real_sync(p);synced.append(str(p))
            def before_put():
                child=rig.prior/R.CHILD_SLOT
                self.assertIn(str(rig.prior),synced)
                for n in ('CLAIM.json','REQUEST.json','STATE.json'):self.assertTrue((child/n).is_file())
                rig.unchanged(self)
            t.before_put=before_put
            with m.locked(),mock.patch.object(P,'sync_directory',sync), \
                    mock.patch.object(U.urllib.request,'build_opener',t.fake_opener_factory):
                result=retained_result(m.complete_once(rig.f.key))
                self.assertEqual(result['status'],'CREATE_ACK_PENDING_READBACK')
                self.assertIsNone(result['dataset_source'])
                self.assertEqual([a for a,_,_ in t.calls],['blob_start']*5+['dataset_create'])
                self.assertEqual(len(t.put_urls),6)
                self.assertEqual(t.put_urls[0],json.loads(rig.prior_raws['BLOB_00.response.json'])['createUrl'])
                prior_calls=(len(t.calls),len(t.put_urls))
                self.assertEqual(m.complete_once(rig.f.key)['status'],result['status'])
                self.assertEqual((len(t.calls),len(t.put_urls)),prior_calls)
                result=m.observe(rig.f.key)
                self.assertEqual(result['status'],'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED')
                self.assertEqual(len(result['verified_files']),6)
            rig.unchanged(self)
            changed=rig.manager(Transport(rig),source='b'*64)
            with changed.locked(),self.assertRaises(AdapterError):changed.complete_once(rig.f.key)
            with self.assertRaises(AdapterError):t._download_url(t.put_urls[0])
            for action in ('dataset_version','dataset_update','dataset_delete'):
                with self.assertRaises(AdapterError):t._request(action,{},mutation=True)
            with self.assertRaises(AdapterError):t.arm_uploads(rig.f.manifest['files'])
            with self.assertRaises(AdapterError):t.put_blob(t.put_urls[0],'ignored',expected_size=1,expected_sha256='0'*64)

    def test_exact_prefix_url_guard_and_unknown_upload_cannot_replay(self):
        original=response('input_0.bin')
        bad_urls=[original['createUrl'].replace('www.googleapis.com','evil.googleapis.com'),
            original['createUrl'].replace('https://','http://'),
            original['createUrl'].replace('www.googleapis.com','www.googleapis.com:443'),
            original['createUrl'].replace('/upload/storage/v1/','/storage/v1/'),
            original['createUrl']+'&upload_id=duplicate',original['createUrl']+'#fragment']
        for url in bad_urls:
            with self.assertRaises(AdapterError):U.upload_response(P.canonical(dict(original,createUrl=url)))
        for outcome in ('308','incomplete_http_error','timeout','short_content_length','chunked_not_admitted'):
            with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as td, \
                    mock.patch.object(T,'sdk_payload',wire), \
                    mock.patch.object(T.DatasetTransport,'_request',fake_rpc), \
                    mock.patch.object(socket,'socket',side_effect=AssertionError('No network in public controls')):
                rig=Rig(td);t=Transport(rig,outcome);m=rig.manager(t)
                with m.locked(),mock.patch.object(U.urllib.request,'build_opener',t.fake_opener_factory):
                    result=retained_result(m.complete_once(rig.f.key))
                    self.assertEqual(result['status'],'UNKNOWN_NO_WRITE_REPLAY')
                    self.assertFalse(result['create_attempted'])
                    self.assertEqual(len(t.put_urls),1)
                    self.assertEqual(t.calls,[])
                    self.assertEqual(m.complete_once(rig.f.key)['status'],result['status'])
                    self.assertEqual(len(t.put_urls),1)
                    prefix=next(e['response'] for e in result['events'] if e['stage']=='BLOB_00_PUT_UNKNOWN')
                    if outcome=='incomplete_http_error':
                        self.assertTrue(prefix['observed']);self.assertFalse(prefix['complete'])
                        self.assertEqual((rig.prior/R.CHILD_SLOT/prefix['path']).read_bytes(),b'{"error":')
                    elif outcome=='timeout':
                        self.assertFalse(prefix['observed']);self.assertIsNone(prefix['complete'])
                    elif outcome=='short_content_length':
                        self.assertEqual(prefix['http_status'],200);self.assertFalse(prefix['complete'])
                        self.assertEqual(prefix['declared_length'],99)
                        self.assertTrue(prefix['eof_observed'])
                        self.assertEqual((rig.prior/R.CHILD_SLOT/prefix['path']).read_bytes(),b'{"complete":true}')
                    elif outcome=='chunked_not_admitted':
                        self.assertEqual(prefix['http_status'],200);self.assertFalse(prefix['complete'])
                        self.assertEqual(prefix['framing'],'transfer-encoding-not-admitted')
                        self.assertEqual(prefix['transfer_encoding_count'],1)
                        self.assertEqual((rig.prior/R.CHILD_SLOT/prefix['path']).read_bytes(),b'{"complete":true}')
                    else:
                        self.assertEqual(prefix['http_status'],308)
                        self.assertEqual((rig.prior/R.CHILD_SLOT/prefix['path']).read_bytes(),b'partial')
                rig.unchanged(self)
        with tempfile.TemporaryDirectory() as td,mock.patch.object(T,'sdk_payload',wire), \
                mock.patch.object(T.DatasetTransport,'_request',fake_rpc):
            rig=Rig(td);t=Transport(rig);m=rig.manager(t)
            altered=json.loads(rig.prior_raws['STATE.json'])
            altered['events'][-1]['error']['code']='OTHER_UNKNOWN'
            raw=P.canonical(altered)
            (rig.prior/'STATE.json').write_bytes(raw)
            m.prior_pins['STATE.json']=dict(bytes=len(raw),sha256=P.digest(raw))
            with m.locked(),self.assertRaises(AdapterError):m.complete_once(rig.f.key)
            self.assertFalse((rig.prior/R.CHILD_SLOT).exists())
            self.assertEqual(t.calls,[])
        with tempfile.TemporaryDirectory() as td,mock.patch.object(T,'sdk_payload',wire), \
                mock.patch.object(T.DatasetTransport,'_request',fake_rpc):
            rig=Rig(td);t=Transport(rig);m=rig.manager(t);real_sync=P.sync_directory
            def fail_parent(path):
                if Path(path)==rig.prior:raise OSError('manufactured parent fsync failure')
                return real_sync(path)
            with m.locked(),mock.patch.object(P,'sync_directory',fail_parent),self.assertRaises(OSError):
                m.complete_once(rig.f.key)
            self.assertTrue((rig.prior/R.CHILD_SLOT).is_dir())
            self.assertFalse((rig.prior/R.CHILD_SLOT/'CLAIM.json').exists())
            with m.locked(),self.assertRaises(OSError):m.complete_once(rig.f.key)
            self.assertEqual(t.calls,[])
            self.assertEqual(t.put_urls,[])
            rig.unchanged(self)


if __name__=='__main__':
    started_cpu,started_wall=time.process_time(),time.monotonic()
    suite=unittest.TestSuite([UploadRepairControls(name) for name in (
        'test_saved_blob_once_then_original_remaining_uploads_and_private_readback',
        'test_exact_prefix_url_guard_and_unknown_upload_cannot_replay')])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    record=dict(schema='hepta-saved-blob-upload-repair-public-controls-v1',
        status='PASS' if result.wasSuccessful() and result.testsRun==2 else 'FAIL',
        controls_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        counts=COUNTS,body_cpu_seconds=time.process_time()-started_cpu,
        body_wall_seconds=time.monotonic()-started_wall,
        scope='Only manufactured public data, real local locks/fsync/claims, mocked SDK/OAuth/RPC/HTTP. No original control suite, private inputs or real provider request.')
    raw=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode()
    P.create_bytes(Path(os.environ['CONTINUATION_CONTROL_OUTPUT'])/'CONTROL_RESULT.json',raw)
    print(json.dumps(record,sort_keys=True),flush=True)
    raise SystemExit(0 if record['status']=='PASS' else 1)
