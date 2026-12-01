"""Offline controls for the original-zero-byte continuation, no provider calls."""
from email.message import Message
import hashlib
import json
from pathlib import Path
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'inherited')]
import test_single_dataset as F
import complete_original_zero_upload as O
import single_dataset as S,private_dataset as P,server_create_only as C,blob_upload_transport as U,download_redirect as D


class Controls(unittest.TestCase):
    def setUp(self):
        self.f=F.Controls('test_purpose_separated_url_guards');self.f.setUp()
        self.world=self.f.world
        self.original=dict(method=S.METHOD,request_id=self.f.protocol['request_id'],source_sha256='b'*64,
            manifest_sha256=P.digest(self.f.manifest),manifest=json.loads(self.f.manifest),
            account={'username':'fixtureowner','authenticated':True},nonce='7'*32,slug='hepta-input-'+'7'*32)
        self.blob=P.canonical({'token':'fixture-original-token','createUrl':F.UPLOAD})
        self.anchor=(self.original,self.f.manifest,self.blob)
        self.Upload,self.Manager=O.classes(S,P,C,U,self.anchor)
    def tearDown(self):self.f.tearDown()
    def manager(self,read=False):
        cls=S.SingleReadTransport if read else self.Upload
        t=cls(timeout=45,expected_username='fixtureowner')
        t._loaded=True;t.token='fixture-only-not-a-credential';t.credential_method='fixture'
        t._account={'username':'fixtureowner','authenticated':True}
        return self.Manager(t,self.f.root/'completion',source_sha256='c'*64,protocol=self.f.protocol)
    def complete(self):
        m=self.manager()
        with m.locked():return m.continue_once(self.f.protocol['request_id'])
    def observe(self):
        m=self.manager(True)
        with m.locked():return m.observe(self.f.protocol['request_id'])
    def test_same_original_resource_no_blob_new_private_create_and_whole_sha(self):
        out=self.complete()
        self.assertEqual(out['ref'],'fixtureowner/'+self.original['slug'])
        self.assertEqual(out['status'],'CREATE_ACK_PENDING_READBACK')
        self.assertEqual([a for a,_,_ in self.world.rpc_calls],['dataset_create'])
        self.assertEqual(self.world.created['files'],[{'token':'fixture-original-token'}])
        self.assertEqual(self.complete()['ref'],out['ref'])
        self.assertEqual(self.world.put_calls,1)
        self.assertTrue(self.observe()['whole_inputs_verified'])
    def test_unknown_completion_put_is_spent_no_create(self):
        self.world.bad_put=True
        out=self.complete()
        self.assertEqual(out['status'],'UNKNOWN_NO_WRITE_REPLAY')
        self.assertFalse(out['dataset_create_attempted'])
        self.assertEqual(self.complete()['status'],out['status'])
        self.assertEqual(self.world.put_calls,1)
        self.assertEqual(self.world.rpc_calls,[])
    def test_unknown_first_create_can_only_reconcile_readonly(self):
        self.world.fail_create=True
        self.assertEqual(self.complete()['status'],'UNKNOWN_NO_WRITE_REPLAY')
        self.assertEqual(self.complete()['status'],'UNKNOWN_NO_WRITE_REPLAY')
        got=self.observe()
        self.assertTrue(got['whole_inputs_verified']);self.assertFalse(got['create_ack_retained'])
        self.assertEqual(sum(a=='dataset_create' for a,_,_ in self.world.rpc_calls),1)
        self.assertEqual(self.world.put_calls,1)
    def test_new_blob_and_new_create_intent_are_forbidden(self):
        m=self.manager()
        with self.assertRaises(Exception):m.transport._request('blob_start',{},mutation=True)
        with self.assertRaises(Exception):m.transport.arm_one(self.f.file)
        with self.assertRaises(Exception):m.create(self.f.protocol['request_id'],self.f.manifest)
        self.assertEqual(self.world.rpc_calls,[])
    def test_anchor_requires_closed_zero_byte_and_original_whole_file_evidence(self):
        root=self.f.root/'original';root.mkdir(mode=0o700)
        (root/'upload_status_observation_v1').mkdir(mode=0o700)
        native=dict(state='failed',exit_code=4,output_complete=True,output_durable=True,
            terminal_publication_confirmed=True,timed_out=False,
            log_bytes={s:{'seen':1,'stored':1} for s in ['stdout','stderr']},
            log_synced={s:True for s in ['stdout','stderr']},log_truncated={s:False for s in ['stdout','stderr']},
            log_errors={s:None for s in ['stdout','stderr']})
        data={'REQUEST.json':P.canonical(self.original)+b'\n',
            'INPUT_MANIFEST.original.json':self.f.manifest,'BLOB_00.response.json':self.blob,
            'STATE.json':P.canonical(dict(status='UNKNOWN_NO_WRITE_REPLAY',create_attempted=False,
                last_failure={'code':'BLOB_PUT_UNKNOWN'},request_sha256=P.digest(P.canonical(self.original)+b'\n'),
                ref='fixtureowner/'+self.original['slug'])),
            'BLOB_00.put_observation.json':P.canonical(dict(source_bytes_read=0,response_observed=False)),
            'BLOB_00.put_request.json':P.canonical(dict(session_uri=F.UPLOAD,bytes=self.f.file['bytes'],sha256=self.f.file['sha256'])),
            'upload_status_observation_v1/RESULT.json':P.canonical(dict(status='ORIGINAL_UPLOAD_REPORTED_ZERO_PERSISTED_BYTES',
                request_id=self.f.protocol['request_id'],http_status=308,response_complete=True,persisted_bytes=0,
                object_bytes_sent=0,blob_start_calls=0,dataset_create_calls=0,response_sha256=P.digest(b''))),
            'upload_status_observation_v1/PARSED_HEADERS.private.json':P.canonical(dict(parsed_headers_complete=True,headers=[['Content-Length','0']])),
            'upload_status_observation_v1/RESPONSE_BODY.private.bin':b''}
        data['upload_status_observation_v1/REQUEST.json']=P.canonical(dict(
            session_uri=F.UPLOAD,method='PUT',content_length=0,object_body_bytes=0,
            content_range='bytes */%d'%self.f.file['bytes']))
        data['upload_status_observation_v1/PROTOCOL.json']=P.canonical(dict(
            original_protocol_sha256='b'*64,request_id=self.f.protocol['request_id'],
            original_pins={n:{'bytes':len(data[n]),'sha256':P.digest(data[n])} for n in (
                'REQUEST.json','STATE.json','INPUT_MANIFEST.original.json','BLOB_00.response.json',
                'BLOB_00.put_request.json','BLOB_00.put_observation.json')}))
        for n,b in data.items():P.create_bytes(root/n,b)
        p=dict(original_request_directory=str(root),request_id=self.f.protocol['request_id'],
            original_protocol_sha256='b'*64,expected_username='fixtureowner',input=self.f.protocol['input'],
            status_protocol_sha256=P.digest(data['upload_status_observation_v1/PROTOCOL.json']),
            original_native_terminal=native,status_native_terminal=dict(native,state='succeeded',exit_code=0),
            original_pins={n:{'bytes':len(b),'sha256':P.digest(b)} for n,b in data.items()})
        got=O.admit(p,C,P,U,D)
        self.assertEqual(got,self.anchor)
        n='upload_status_observation_v1/RESULT.json'
        bad=json.loads(data[n]);bad['persisted_bytes']=1;b=P.canonical(bad)
        (root/n).write_bytes(b);p['original_pins'][n]={'bytes':len(b),'sha256':P.digest(b)}
        with self.assertRaises(Exception):O.admit(p,C,P,U,D)
        (root/n).write_bytes(data[n]);p['original_pins'][n]={'bytes':len(data[n]),'sha256':P.digest(data[n])}
        p['status_native_terminal']=dict(native,state='running',exit_code=None)
        with self.assertRaises(Exception):O.admit(p,C,P,U,D)


if __name__=='__main__':
    start,cpu=time.monotonic(),time.process_time()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
    print(json.dumps(dict(schema='hepta-original-completion-offline-controls-v1',tests_run=result.testsRun,
        errors=len(result.errors),failures=len(result.failures),success=result.wasSuccessful(),provider_calls=0,
        wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
        scope='Real SDK serializer/fsync/URL/framing/whole bytes; HTTP and closed-native evidence are explicitly manufactured.'),sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
