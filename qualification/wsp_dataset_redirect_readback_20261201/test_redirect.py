"""Two public transport/journal controls. All inputs and API replies are manufactured.

The original account/old-claim loader and qualified SDK serializer are explicit
fixture seams. This suite does not claim authentication or provider execution.
"""
import copy
import http.client
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
import urllib.error
from unittest import mock

import blob_upload_repair as OLD
import dataset_transport as T
import download_redirect as D
import private_dataset as P
import redirect_readback as R
import server_create_only as C
from kaggle_transport import AdapterError, NoRedirect

COUNTS = dict(manufactured_api_redirects=0, manufactured_gets=0,
    manufactured_json_reads=0, durable_result_snapshots=0, original_prefix_checks=0,
    actual_provider_calls=0, real_credential_loads=0, model_calls=0, entropy=0)
OUTPUT = Path(os.environ['CONTINUATION_CONTROL_OUTPUT'])
ARTIFACTS = []
CASE_INDEX = 0


class MemorySocket:
    def __init__(self, raw):
        self.raw = raw

    def makefile(self, mode):
        return io.BytesIO(self.raw)


def response(status, body, headers):
    reasons = {200:'OK',302:'Found',303:'See Other'}
    raw = ('HTTP/1.1 %d %s\r\n' % (status,reasons[status])).encode()
    for key,value in headers:
        raw += (key + ': ' + value + '\r\n').encode()
    raw += b'Connection: close\r\n\r\n' + body
    value = http.client.HTTPResponse(MemorySocket(raw), method='GET')
    value.begin()
    return value


def sdk_fixture(action, values):
    assert action == 'dataset_download'
    assert set(values) == {'owner_slug','dataset_slug','file_name','dataset_version_number','raw'}
    return dict(ownerSlug=values['owner_slug'], datasetSlug=values['dataset_slug'],
                fileName=values['file_name'], datasetVersionNumber=values['dataset_version_number'],
                raw=values['raw'])


def public_native():
    return dict(state='failed',exit_code=4,output_complete=True,output_durable=True,
        terminal_publication_confirmed=True,timed_out=False,automatic_retry=False,
        log_bytes={s:{'seen':0,'stored':0} for s in ('stdout','stderr')},
        log_truncated={s:False for s in ('stdout','stderr')},
        log_synced={s:True for s in ('stdout','stderr')},
        log_errors={s:None for s in ('stdout','stderr')})


class Fixture:
    def __init__(self, root, outcome='normal'):
        self.root = Path(root); self.outcome = outcome
        self.state_root = self.root / 'state'
        self.parent = self.root / 'original'
        self.parent.mkdir(mode=0o700)
        self.key = 'public-manufactured-original'
        self.owner = 'publictester'; self.slug = 'manufactured-input'
        self.bodies = {('file_%d.bin' % i): ('public whole input %d\n' % i).encode() for i in range(6)}
        self.files = [dict(name=n,logical_name=n,path=str(self.root/n),bytes=len(b),sha256=P.digest(b))
                      for n,b in self.bodies.items()]
        for n,b in self.bodies.items():
            P.create_bytes(self.root/n,b)
        self.request = dict(request_id=self.key,account={'username':self.owner},
                            manifest={'files':self.files},manifest_sha256='4'*64)
        request_raw = P.canonical(self.request)+b'\n'
        self.meta = dict(id=701,ref=self.owner+'/'+self.slug,ownerRef=self.owner,
                         isPrivate=True,currentVersionNumber=1)
        self.listed = dict(datasetFiles=[{'name':n} for n in self.bodies])
        events = [dict(stage='MANUFACTURED_PRIOR_%02d'%i) for i in range(29)]
        events += [
            dict(stage='VERIFY_00_DOWNLOAD_00_DISPATCHED',mutation=False),
            dict(stage='VERIFY_00_DOWNLOAD_00_UNKNOWN',error={'code':'HTTP_ERROR','details':{'http_status':302}}),
            dict(stage='READBACK_UNKNOWN_OR_REJECTED')]
        self.state = dict(request_id=self.key,account=self.request['account'],
            manifest_sha256=self.request['manifest_sha256'],request_sha256=P.digest(request_raw),
            source_sha256='1'*64,slug=self.slug,ref=self.meta['ref'],
            events=events,status='READBACK_UNKNOWN_OR_REJECTED',version=1,
            dataset_id=701,create_attempted=True,whole_inputs_verified=False,
            resource_profile='renewal-whole-input-128m-256m-v1')
        raw = {
            'REQUEST.json':request_raw, 'STATE.json':P.canonical(self.state)+b'\n',
            'CREATE.response.json':P.canonical(dict(ref='/datasets/'+self.meta['ref'],
                url='https://www.kaggle.com/datasets/'+self.meta['ref'],status='Ok'))+b'\n',
            'VERIFY_00.response.json':P.canonical(self.meta)+b'\n',
            'VERIFY_00_FILES.response.json':P.canonical(self.listed)+b'\n',
            'VERIFY_00_DOWNLOAD_00.error_response.bin':b''}
        for i in range(33):
            raw['MANUFACTURED_CLOSED_%02d.json'%i] = P.canonical({'public_ordinal':i})+b'\n'
        assert len(raw)==39
        self.originals = raw
        for n,b in raw.items():
            P.create_bytes(self.parent/n,b)
        self.closed_pins = {n:dict(bytes=len(b),sha256=P.digest(b)) for n,b in raw.items()}
        self.owner_raw = P.canonical(dict(child_exit_code=4,reaped=True,automatic_retry=False,
            error=None,entry_result={'result':self.state}))+b'\n'
        self.native_raw = P.canonical(public_native())+b'\n'
        self.transport = D.RedirectTransport(timeout=45,credentials_file=str(self.root/'unused.json'),
                                             expected_username=self.owner)
        self.transport.token='PUBLIC_FIXTURE_TOKEN'
        self.transport.basic=None
        self.transport.account=lambda: {'username':self.owner}
        self.transport.opener=types.SimpleNamespace(open=self.api_open)
        self.api_calls=[];self.get_calls=[];self.json_calls=[]

    def url(self, ordinal):
        return 'https://storage.googleapis.com/public-manufactured-bucket/objects/file_%d.bin?capability=fixture-%d'%(ordinal,ordinal)

    def manager(self):
        return R.RedirectReadback(self.transport,self.state_root,source_sha256='1'*64,
            original_pins={n:dict(bytes=1,sha256='2'*64) for n in C.ORIGINAL_NAMES},
            prior_pins={n:dict(bytes=1,sha256='3'*64) for n in OLD.PRIOR_NAMES},
            terminal_raws={},terminal_pins={},readback_sha256='5'*64,
            closed_pins=self.closed_pins,closed_owner_raw=self.owner_raw,
            closed_native_raw=self.native_raw,closed_terminal_pins={
                'owner':dict(bytes=len(self.owner_raw),sha256=P.digest(self.owner_raw)),
                'native':dict(bytes=len(self.native_raw),sha256=P.digest(self.native_raw))})

    def original_loader_fixture(self, manager, key):
        assert key==self.key
        manager.path=self.parent;manager.r=copy.deepcopy(self.state)
        return copy.deepcopy(self.request)

    def json_rpc_fixture(self, transport, action, values, *, mutation=False):
        assert mutation is False and action in ('dataset_get','dataset_list')
        self.json_calls.append((action,copy.deepcopy(values)));COUNTS['manufactured_json_reads']+=1
        value=copy.deepcopy(self.meta if action=='dataset_get' else self.listed)
        if self.outcome=='changed_dataset_id' and action=='dataset_get':
            value['id']=702
        transport.last_response_bytes=P.canonical(value)
        transport.last_response_complete=True
        return value

    def api_open(self, request, timeout):
        ordinal=len(self.api_calls)
        assert timeout==45 and request.get_method()=='POST'
        assert request.full_url==D.API_ORIGIN+'/v1/datasets.DatasetApiService/DownloadDataset'
        value=json.loads(request.data)
        assert value==sdk_fixture('dataset_download',dict(owner_slug=self.owner,dataset_slug=self.slug,
            file_name=self.files[ordinal]['name'],dataset_version_number=1,raw=True))
        headers={k.lower():v for k,v in request.header_items()}
        assert headers['authorization']=='Bearer PUBLIC_FIXTURE_TOKEN'
        self.api_calls.append(request.full_url);COUNTS['manufactured_api_redirects']+=1
        url=self.url(ordinal)
        if self.outcome=='wrong_host':
            url=url.replace('storage.googleapis.com','evil.example')
        pairs=[('Location',url),('Content-Length','0')]
        body=b''
        if self.outcome=='missing_location':
            pairs=[('Content-Length','0')]
        elif self.outcome=='duplicate_location':
            pairs.insert(0,('Location',url))
        elif self.outcome=='short_redirect_body':
            pairs=[('Location',url),('Content-Length','5')];body=b'ab'
        elif self.outcome=='chunked_redirect':
            pairs=[('Location',url),('Transfer-Encoding','chunked')];body=b'0\r\n\r\n'
        actual = response(302,body,pairs)
        raise urllib.error.HTTPError(request.full_url,302,'Found',actual.headers,actual)

    def fake_opener_factory(self,*handlers):
        assert len(handlers)==1 and isinstance(handlers[0],NoRedirect)
        return types.SimpleNamespace(open=self.get_open)

    def get_open(self, request, timeout):
        ordinal=len(self.get_calls)
        assert timeout==45 and request.get_method()=='GET'
        assert request.data is None and request.full_url==self.url(ordinal)
        headers={k.lower():v for k,v in request.header_items()}
        assert set(headers)=={'user-agent','accept-encoding'} and headers['accept-encoding']=='identity'
        self.get_calls.append(request.full_url);COUNTS['manufactured_gets']+=1
        body=self.bodies[self.files[ordinal]['name']]
        if self.outcome=='download_redirect':
            actual=response(303,b'',[('Location','https://evil.example/never-follow'),('Content-Length','0')])
            raise urllib.error.HTTPError(request.full_url,303,'See Other',actual.headers,actual)
        if self.outcome=='short_download':
            return response(200,body[:-2],[('Content-Length',str(len(body)))])
        if self.outcome=='wrong_sha':
            body=b'x'*len(body)
        return response(200,body,[('Content-Length',str(len(body))),('Content-Encoding','identity')])

    def unchanged(self, test):
        for name,raw in self.originals.items():
            test.assertEqual((self.parent/name).read_bytes(),raw)
        COUNTS['original_prefix_checks']+=1

    def retain(self, result):
        global CASE_INDEX
        index=CASE_INDEX;CASE_INDEX+=1
        case=OUTPUT/('case_%02d'%index);case.mkdir(mode=0o700)
        raw=P.canonical(result)+b'\n'
        P.create_bytes(case/'RETURNED_RESULT.json',raw)
        paths={}
        sidecar=self.parent/R.SLOT
        if sidecar.exists():
            for p in sorted(sidecar.rglob('*')):
                if p.is_file():
                    rel=p.relative_to(sidecar);target=case/'sidecar'/rel
                    target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                    data=p.read_bytes();P.create_bytes(target,data)
                    paths[str(rel)]=dict(bytes=len(data),sha256=P.digest(data))
        P.create_bytes(case/'FILES.json',P.canonical(paths)+b'\n')
        ARTIFACTS.append(dict(index=index,outcome=self.outcome,result_sha256=P.digest(raw),
                             retained_files=len(paths),api_calls=len(self.api_calls),
                             get_calls=len(self.get_calls),json_calls=len(self.json_calls)))
        COUNTS['durable_result_snapshots']+=1

    def patches(self, stack):
        stack.enter_context(mock.patch.object(OLD.UploadRepair,'_load',
            lambda manager,key:self.original_loader_fixture(manager,key)))
        stack.enter_context(mock.patch.object(T.DatasetTransport,'_request',
            lambda transport,action,values,mutation=False:self.json_rpc_fixture(transport,action,values,mutation=mutation)))
        stack.enter_context(mock.patch.object(T,'sdk_payload',sdk_fixture))
        stack.enter_context(mock.patch.object(D.urllib.request,'build_opener',self.fake_opener_factory))


class RedirectControls(unittest.TestCase):
    def setUp(self):
        os.umask(0o077)

    def test_original_http302_and_anonymous_six_whole_files(self):
        import contextlib
        with tempfile.TemporaryDirectory() as td:
            f=Fixture(td);m=f.manager()
            with contextlib.ExitStack() as stack:
                f.patches(stack)
                with m.locked():
                    result=m.observe(f.key)
                    f.retain(result)
                    self.assertEqual(result['status'],'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED')
                    self.assertTrue(result['whole_inputs_verified'])
                    self.assertEqual(len(result['verified_files']),6)
                    self.assertEqual(len(f.api_calls),6);self.assertEqual(len(f.get_calls),6)
                    self.assertEqual(len(f.json_calls),2)
                    for i,file in enumerate(f.files):
                        self.assertEqual((m.path/'download'/file['name']).read_bytes(),f.bodies[file['name']])
                        receipt=json.loads((m.path/('ANONYMOUS_GET_%02d.receipt.json'%i)).read_bytes())
                        self.assertTrue(receipt['complete']);self.assertFalse(receipt['api_authorization_sent'])
                        self.assertFalse(receipt['cookies_sent']);self.assertEqual(receipt['redirects'],0)
                    caps=list(m.path.glob('*.capability.derived.json'))
                    self.assertEqual(len(caps),6)
                    for p in caps:
                        cap=json.loads(p.read_bytes())
                        self.assertEqual(cap['schema'],'hepta-derived-download-capability-v1')
                        self.assertTrue(cap['value']['derived_from_original_http302'])
                    snapshot=(m.path/'STATE.json').read_bytes()
                    with self.assertRaises(AdapterError):
                        m.observe(f.key)
                    self.assertEqual((m.path/'STATE.json').read_bytes(),snapshot)
            f.unchanged(self)

    def test_boundaries_failed_prefix_and_no_repeat(self):
        import contextlib
        invalid_urls=[
            'http://storage.googleapis.com/bucket/object?x=1',
            'https://storage.googleapis.com.evil.example/bucket/object?x=1',
            'https://user@storage.googleapis.com/bucket/object?x=1',
            'https://storage.googleapis.com/bucket/../object?x=1',
            'https://storage.googleapis.com/bucket/%2e%2e/object?x=1',
            'https://storage.googleapis.com/bucket/%2fobject?x=1',
            'https://storage.googleapis.com/bucket/object?x=1#fragment']
        for value in invalid_urls:
            with self.subTest(url=value),self.assertRaises(AdapterError):
                D.location_url(value)
        outcomes=('missing_location','duplicate_location','wrong_host','short_redirect_body',
                  'chunked_redirect','download_redirect','short_download','wrong_sha','changed_dataset_id')
        for outcome in outcomes:
            with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as td:
                f=Fixture(td,outcome);m=f.manager()
                with contextlib.ExitStack() as stack:
                    f.patches(stack)
                    with m.locked():
                        result=m.observe(f.key)
                        f.retain(result)
                        self.assertEqual(result['status'],'READBACK_UNKNOWN_OR_REJECTED')
                        self.assertFalse(result['whole_inputs_verified'])
                        self.assertIsNone(result['dataset_source'])
                        before=(len(f.api_calls),len(f.get_calls),len(f.json_calls),(m.path/'STATE.json').read_bytes())
                        with self.assertRaises(AdapterError):
                            m.observe(f.key)
                        self.assertEqual(before,(len(f.api_calls),len(f.get_calls),len(f.json_calls),(m.path/'STATE.json').read_bytes()))
                        if outcome in ('short_download','wrong_sha','download_redirect'):
                            self.assertEqual(len(f.get_calls),1)
                            receipt=json.loads((m.path/'ANONYMOUS_GET_00.receipt.json').read_bytes())
                            self.assertFalse(receipt['complete'])
                            if outcome=='short_download':
                                self.assertEqual((m.path/'download'/'file_0.bin').read_bytes(),f.bodies['file_0.bin'][:-2])
                            if outcome=='wrong_sha':
                                self.assertEqual(receipt['saved_bytes'],f.files[0]['bytes'])
                        else:
                            self.assertEqual(len(f.get_calls),0)
                        if outcome in ('short_redirect_body','chunked_redirect'):
                            receipts=list(m.path.glob('*.http_metadata.json'))
                            self.assertEqual(len(receipts),1)
                            saved=json.loads(receipts[0].read_bytes())
                            self.assertFalse(saved['response_complete'])
                            self.assertEqual(saved['http_status'],302)
                f.unchanged(self)
                for action in ('blob_start','dataset_create','dataset_version','dataset_update','dataset_delete','kernel_get'):
                    with self.assertRaises(AdapterError):
                        f.transport._request(action,{},mutation=True)
                with self.assertRaises(AdapterError):
                    f.transport.put_blob('unused','unused',expected_size=1,expected_sha256='0'*64)
        with tempfile.TemporaryDirectory() as td:
            f=Fixture(td);m=f.manager()
            f.closed_pins['STATE.json']={'bytes':1,'sha256':'f'*64}
            with contextlib.ExitStack() as stack:
                f.patches(stack)
                with m.locked(),self.assertRaises(AdapterError):
                    m.observe(f.key)
            self.assertEqual(f.api_calls,[]);self.assertEqual(f.get_calls,[]);self.assertEqual(f.json_calls,[])
            self.assertFalse((f.parent/R.SLOT).exists())
            f.unchanged(self)


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(RedirectControls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    record=dict(schema='hepta-http302-public-controls-v1',tests_run=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),successful=result.wasSuccessful(),
        counts=COUNTS,returned_records=ARTIFACTS,
        qualification_scope='Manufactured HTTPResponse/socket-free transport and real journal/fsync only. Explicit original-auth/old-claim and SDK-serialization seams. No provider/numeric/owner qualification.')
    P.create_bytes(OUTPUT/'CONTROL_RESULT.json',P.canonical(record)+b'\n')
    print(json.dumps(record,sort_keys=True),flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
