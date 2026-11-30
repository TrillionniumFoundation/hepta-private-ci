import hashlib
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock
import urllib.error
import urllib.request
import account_mode as A
import dataset_transport as T
from kaggle_transport import AdapterError,RemoteError
from private_dataset import DatasetManager,canonical,validate_manifest,PROFILES
from kernel_metadata import observe_kernel
import original_guard_reference as G
import private_dataset as P

class FakeTransport:
    def __init__(self, files):
        self.files=files;self.calls=[];self.created=False;self.failure=None;self.meta_patch={}
        self.download_bad=False;self.last_response_bytes=None
    def account(self):return {'username':'owned-user','authenticated':True,'method':'oauth'}
    def call(self,action,values,mutation=False):
        self.calls.append((action,values,mutation))
        if self.failure=='forbidden' and action=='dataset_get':raise RemoteError('HTTP_ERROR','fixture',status=403)
        if self.failure=='json404' and action=='dataset_get':raise RemoteError('REMOTE_REJECTED','fixture',status=404)
        if action=='dataset_get':
            if not self.created:raise RemoteError('HTTP_ERROR','fixture',status=404)
            result={'id':5,'ref':'owned-user/'+values['dataset_slug'],'ownerRef':'owned-user','isPrivate':True,'currentVersionNumber':1}
            result.update(self.meta_patch)
        elif action=='blob_start':
            if self.failure=='blob':raise RemoteError('TRANSPORT_ERROR','fixture',ambiguous=True)
            result={'token':'manufactured-'+values['name'],'createUrl':'https://storage.googleapis.com/manufactured/'+values['name']}
        elif action=='dataset_create':
            self.created=True;self.ref=values['owner_slug']+'/'+values['slug']
            if self.failure=='create':raise RemoteError('TRANSPORT_ERROR','fixture',ambiguous=True)
            result={'ref':self.ref,'status':'ok'}
        elif action=='dataset_list':result={'datasetFiles':[{'name':n,'totalBytes':len(b)} for n,b in self.files.items()]}
        elif action=='dataset_download':result={'request':{'url':'https://storage.googleapis.com/manufactured/'+values['file_name']}}
        else:raise AssertionError(action)
        self.last_response_bytes=canonical(result)
        return result
    def put_blob(self,url,path,expected_size,expected_sha256):
        self.calls.append(('put',{'url':url},True))
        if self.failure=='put':raise RemoteError('BLOB_PUT_UNKNOWN','fixture',ambiguous=True)
        raw=Path(path).read_bytes()
        assert len(raw)==expected_size and hashlib.sha256(raw).hexdigest()==expected_sha256
        return {'http_status':200,'response_bytes':0,'response_sha256':hashlib.sha256(b'').hexdigest()}
    def download(self,url,path,expected_size,max_bytes,require_content_length):
        assert require_content_length and max_bytes==expected_size
        raw=self.files[url.rsplit('/',1)[1]]
        if self.download_bad:raw=b'x'*len(raw)
        with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'http_content_length':len(raw),'http_content_length_verified':True}

class Controls(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve()
        self.contents={'source.bin':b'whole public source fixture\n','wheel.bin':b'whole wheel fixture\0\1'}
        rows=[]
        for name,data in self.contents.items():
            p=self.root/name;p.write_bytes(data)
            rows.append({'name':name,'logical_name':name+'.original','path':str(p),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        self.raw=canonical({'schema':'hepta-private-dataset-input-v1','resource_profile':'renewal-whole-input-128m-256m-v1','title':'Private fixture inputs','license_name':'other',
            'description':'Manufactured control bytes only; no original inputs or provider traffic.','files':rows})
        self.t=FakeTransport(self.contents);self.m=DatasetManager(self.t,self.root/'state',source_sha256='a'*64)
    def tearDown(self):self.tmp.cleanup()
    def create(self,key='fixture'):
        with self.m.locked():return self.m.create(key,self.raw)
    def observe(self,key='fixture'):
        with self.m.locked():return self.m.observe(key)
    def test_exact_sdk_serialization_and_private_required(self):
        blob=T.sdk_payload('blob_start',dict(type='DATASET',name='source.bin',content_type='application/octet-stream',content_length=23))
        self.assertEqual(blob['type'],'DATASET');self.assertEqual(blob['contentLength'],23)
        values=dict(owner_slug='owned-user',slug='hepta-fixture',title='Fixture Dataset',license_name='other',is_private=True,files=[{'token':'fixture-token'}])
        result=T.sdk_payload('dataset_create',values)
        self.assertIs(result['isPrivate'],True);self.assertEqual(result['ownerSlug'],'owned-user');self.assertEqual(result['files'],[{'token':'fixture-token'}])
        values['is_private']=False
        with self.assertRaises(AdapterError):T.sdk_payload('dataset_create',values)
        get=T.sdk_payload('dataset_list',dict(owner_slug='owned-user',dataset_slug='hepta-fixture',dataset_version_number=1,page_size=100,page_token=''))
        self.assertEqual(get['datasetVersionNumber'],1)
    def test_complete_create_readback_and_same_key_never_writes_again(self):
        self.assertEqual(self.create()['status'],'CREATE_ACK_PENDING_READBACK')
        complete=self.observe();self.assertTrue(complete['whole_inputs_verified']);self.assertTrue(complete['dataset_source'].endswith('/1'))
        before=len(self.t.calls);self.create();self.assertEqual(len(self.t.calls),before)
        self.assertEqual(sum(x[0]=='dataset_create' for x in self.t.calls),1)
        for name,data in self.contents.items():self.assertEqual((self.root/'state'/'fixture'/'download'/name).read_bytes(),data)
    def test_blob_and_put_unknown_block_create_and_replay(self):
        for failure in ('blob','put'):
            with self.subTest(failure=failure):
                self.t.failure=failure
                result=self.create(failure);self.assertEqual(result['status'],'UNKNOWN_NO_WRITE_REPLAY')
                before=len(self.t.calls);self.create(failure);self.assertEqual(len(self.t.calls),before)
                self.assertFalse(result['create_attempted'])
                self.assertNotIn('dataset_create',[x[0] for x in self.t.calls])
    def test_unknown_create_can_only_reconcile_original_private_version(self):
        self.t.failure='create'
        self.assertEqual(self.create()['status'],'UNKNOWN_NO_WRITE_REPLAY')
        before=len(self.t.calls);self.create();self.assertEqual(len(self.t.calls),before)
        self.assertTrue(self.observe()['whole_inputs_verified'])
        self.assertEqual(sum(x[0]=='dataset_create' for x in self.t.calls),1)
        events=self.m.r['events'];self.assertTrue(any(x['stage']=='CREATE_UNKNOWN' for x in events))
    def test_only_exact_http404_establishes_absence(self):
        for failure in ('forbidden','json404'):
            self.t.failure=failure
            result=self.create(failure);self.assertEqual(result['status'],'UNKNOWN_NO_WRITE_REPLAY')
            self.assertNotIn('blob_start',[x[0] for x in self.t.calls])
    def test_wrong_private_version_owner_and_whole_bytes_rejected(self):
        self.create()
        for patch in ({'isPrivate':False},{'currentVersionNumber':True},{'currentVersionNumber':2},{'ownerRef':'foreign'}):
            self.t.meta_patch=patch
            result=self.observe();self.assertFalse(result['whole_inputs_verified'])
        self.t.meta_patch={};self.t.download_bad=True
        result=self.observe();self.assertFalse(result['whole_inputs_verified'])
        self.assertEqual(result['status'],'READBACK_UNKNOWN_OR_REJECTED')
    def test_limits_and_source_guard_fail_before_provider(self):
        m=json.loads(self.raw);m['files'][0]['bytes']=True
        with self.assertRaises(AdapterError):validate_manifest(canonical(m))
        self.assertFalse(self.t.calls)
        m=json.loads(self.raw);m['resource_profile']='caller-unbounded'
        with self.assertRaises(AdapterError):validate_manifest(canonical(m))
        m['resource_profile']='laya-whole-input-1g-2g-v1';m['files'][0]['bytes']=643835514
        with mock.patch('private_dataset.read_input') as checked:
            validate_manifest(canonical(m));self.assertEqual(checked.call_count,2)
        m['files'][0]['bytes']=(1<<30)+1
        with self.assertRaises(AdapterError):validate_manifest(canonical(m))
        p=self.root/'account.py';p.write_text('raise AssertionError("must not execute")')
        with self.assertRaises(ValueError):A.load_original_account(p)
        code='value=3\nif __name__=="__main__": raise AssertionError("must not execute")\n'
        p.write_text(code);loaded=A.load_original_account(p,hashlib.sha256(code.encode()).hexdigest());self.assertEqual(loaded.value,3)
    def test_original_override_denial_and_oauth_wrong_account_before_refresh(self):
        entry=dict(username='owned-user',credentials_file=str(self.root/'credential.json'),batch_state_dir=str(self.root/'batch'))
        config={'accounts':{'tomas':entry}}
        for arg in ('--state-dir=/else','--credentials-file','--expected-username=foreign'):
            with self.assertRaises(ValueError):G.invocation('tomas','batch',[arg],config)
        admitted,argv=G.invocation('tomas','batch',['readiness'],config)
        self.assertIs(admitted,entry);self.assertIn('owned-user',argv)
        credential=self.root/'credential.json';credential.write_text(json.dumps({'username':'foreign','refresh_token':'manufactured-only'}));credential.chmod(0o600)
        obj=types.SimpleNamespace(_loaded=False,oauth_path=credential,expected_username='owned-user')
        with self.assertRaises(AdapterError):G.isolated_oauth_load(obj)
    def test_anonymous_whole_put_and_no_redirect_or_retries(self):
        body=b'whole fixture bytes';p=self.root/'upload.bin';p.write_bytes(body)
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*a):return False
            def read(self,n):return b'OK'
        seen=[]
        class Opener:
            def open(self,req,timeout):
                seen.append(req);self.assert_body=req.data.read();return Response()
        op=Opener();transport=T.DatasetTransport(timeout=5,expected_username='owned-user');transport.token='manufactured-private-token'
        with mock.patch.object(urllib.request,'build_opener',return_value=op):
            ack=transport.put_blob('https://storage.googleapis.com/fixture',p,expected_size=len(body),expected_sha256=hashlib.sha256(body).hexdigest())
        self.assertEqual(op.assert_body,body);self.assertEqual(len(seen),1);self.assertEqual(seen[0].method,'PUT')
        self.assertFalse(any(k.lower() in ('authorization','cookie','proxy-authorization') for k in seen[0].headers))
        self.assertEqual(ack['automatic_retries'],0)
        with mock.patch.object(urllib.request,'build_opener') as build:
            with self.assertRaises(AdapterError):transport.put_blob('https://unapproved.invalid/fixture',p,expected_size=len(body),expected_sha256=hashlib.sha256(body).hexdigest())
            build.assert_not_called()
        class Bad:
            def open(self,req,timeout):raise urllib.error.HTTPError(req.full_url,307,'fixture',{},None)
        with mock.patch.object(urllib.request,'build_opener',return_value=Bad()):
            with self.assertRaises(RemoteError):transport.put_blob('https://storage.googleapis.com/fixture',p,expected_size=len(body),expected_sha256=hashlib.sha256(body).hexdigest())
    def test_kernel_metadata_distinguishes_missing_flag_and_never_writes_provider(self):
        class K(FakeTransport):
            def call(self,action,values,mutation=False):
                self.calls.append((action,values,mutation))
                self.last_response_bytes=canonical({'metadata':{'id':6,'ref':'owned-user/old-kernel','author':'owned-user','isPrivate':True,'currentVersionNumber':1},
                    'blob':{'source':'fixture source'}})
                return json.loads(self.last_response_bytes)
        t=K({})
        out=observe_kernel(t,self.root/'state','original-kernel','owned-user/old-kernel',1,hashlib.sha256(b'fixture source').hexdigest(),'a'*64)
        self.assertEqual(out['status'],'ORIGINAL_VERSION_SOURCE_METADATA_VERIFIED')
        self.assertEqual(out['enable_internet'],{'present':False,'value':None,'typed':False})
        self.assertEqual([x[0] for x in t.calls],['kernel_get']);self.assertFalse(t.calls[0][2])

    def test_new_directory_entries_are_synced_before_first_provider_dispatch(self):
        events=[];real=P.sync_directory
        def sync(path):events.append(('fsync_directory',Path(path)));return real(path)
        original=self.t.call
        def call(*args,**kwargs):
            events.append(('rpc',args[0]));return original(*args,**kwargs)
        with mock.patch.object(P,'sync_directory',side_effect=sync),mock.patch.object(self.t,'call',side_effect=call):
            manager=DatasetManager(self.t,self.root/'new_state',source_sha256='a'*64)
            with manager.locked():manager.create('durable',self.raw)
        first=next(i for i,e in enumerate(events) if e[0]=='rpc')
        self.assertIn(('fsync_directory',self.root),events[:first])
        self.assertIn(('fsync_directory',self.root/'new_state'),events[:first])
        before=len(self.t.calls)
        with mock.patch.object(P,'sync_directory',side_effect=OSError('manufactured directory fsync failure')):
            with self.assertRaises(OSError):DatasetManager(self.t,self.root/'failed_state',source_sha256='a'*64)
        self.assertEqual(len(self.t.calls),before)
        # The failed first admission leaves a directory. Resuming it must still
        # sync the parent before the first provider RPC, not infer durability.
        self.assertTrue((self.root/'failed_state').is_dir())
        events.clear();resumed=FakeTransport(self.contents);resumed_original=resumed.call
        def resumed_call(*args,**kwargs):
            events.append(('rpc',args[0]));return resumed_original(*args,**kwargs)
        with mock.patch.object(P,'sync_directory',side_effect=sync),mock.patch.object(resumed,'call',side_effect=resumed_call):
            manager=DatasetManager(resumed,self.root/'failed_state',source_sha256='a'*64)
            with manager.locked():manager.create('after-failed-parent-sync',self.raw)
        first=next(i for i,e in enumerate(events) if e[0]=='rpc')
        self.assertIn(('fsync_directory',self.root),events[:first])
        before=len(resumed.calls)
        with mock.patch.object(P,'sync_directory',side_effect=OSError('manufactured repeated parent fsync failure')):
            with self.assertRaises(OSError):DatasetManager(resumed,self.root/'failed_state',source_sha256='a'*64)
        self.assertEqual(len(resumed.calls),before)
    def test_bounded_error_prefix_tokens_and_no_create_observation_are_retained(self):
        # An HTTPError body can itself fail while reading. Exercise the actual
        # transport catch nesting without opening any network connection.
        partial=b'{"observed_prefix":'
        class IncompleteHttpError(urllib.error.HTTPError):
            def read(self,n=-1):raise T.http.client.IncompleteRead(partial,7)
        class NoNetwork:
            def open(self,request,timeout):
                raise IncompleteHttpError(request.full_url,503,'manufactured',{},None)
        transport=T.DatasetTransport(timeout=5,expected_username='owned-user')
        transport.token='manufactured-private-token';transport.opener=NoNetwork()
        with self.assertRaises(RemoteError) as caught:
            transport._request('dataset_get',dict(owner_slug='owned-user',dataset_slug='manufactured'))
        self.assertEqual(caught.exception.status,503)
        self.assertEqual(transport.last_response_bytes,partial)
        self.assertIs(transport.last_response_complete,False)
        class Reject(FakeTransport):
            def call(self,action,values,mutation=False):
                if action=='blob_start':
                    self.last_response_bytes=b'[1,2,3]';self.last_response_complete=True
                    raise RemoteError('INVALID_DATASET_RESPONSE','manufactured nonobject response',ambiguous=True)
                return super().call(action,values,mutation)
        t=Reject(self.contents);m=DatasetManager(t,self.root/'prefix_state',source_sha256='a'*64)
        with m.locked():out=m.create('prefix',self.raw)
        self.assertEqual((m.path/'BLOB_00.error_response.bin').read_bytes(),b'[1,2,3]')
        observed=next(x['response'] for x in out['events'] if x['stage']=='BLOB_00_UNKNOWN')
        self.assertIs(observed['complete'],True);self.assertTrue(observed['observed'])
        before=(len(t.calls),len(m.r['events']))
        with m.locked():m.observe('prefix')
        self.assertEqual((len(t.calls),len(m.r['events'])),before)
        class BigToken(FakeTransport):
            def call(self,action,values,mutation=False):
                result=super().call(action,values,mutation)
                if action=='blob_start':result['token']='x'*4097;self.last_response_bytes=canonical(result)
                return result
        t=BigToken(self.contents);m=DatasetManager(t,self.root/'token_state',source_sha256='a'*64)
        with m.locked():out=m.create('token',self.raw)
        self.assertFalse(out['create_attempted']);self.assertNotIn('put',[x[0] for x in t.calls])
        m.r['events']=[{'stage':'VERIFY_%02d_DISPATCHED'%i} for i in range(32)]
        before=len(t.calls)
        with self.assertRaises(AdapterError):m._rpc('VERIFY_32','dataset_get',{})
        self.assertEqual(len(t.calls),before)
        with self.assertRaises(AdapterError):m._rpc('TOO_BIG','dataset_create',{'body':'x'*65536},True)
        self.assertEqual(len(t.calls),before)

if __name__=='__main__':unittest.main()
