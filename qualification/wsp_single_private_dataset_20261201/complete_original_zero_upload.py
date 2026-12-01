"""One bounded original-session completion after proven zero persisted bytes.

No old source or journal is rewritten. No Blob is allocated. The same owner,
nonce, token, session URI and input bytes are retained in one fixed child claim.
"""
import argparse
from email.message import Message
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import time
import types


def native_closed(n, expected_state, expected_exit):
    return (n.get('state')==expected_state and n.get('exit_code')==expected_exit
        and n.get('output_complete') is True and n.get('output_durable') is True
        and n.get('terminal_publication_confirmed') is True and n.get('timed_out') is False
        and all(n['log_bytes'][s]['seen']==n['log_bytes'][s]['stored']
                and n['log_synced'][s] is True and n['log_truncated'][s] is False
                and n['log_errors'][s] is None for s in ('stdout','stderr')))


def admit(p, C, P, U, D):
    original=Path(p['original_request_directory'])
    C.private_directory(original)
    data={}
    for name,pin in p['original_pins'].items():
        b=C.bounded_read(original/name,2<<20)
        C.require({'bytes':len(b),'sha256':P.digest(b)}==pin,
                  'ORIGINAL_PREFIX_PIN','The original stopped transaction changed.')
        data[name]=b
    req=json.loads(data['REQUEST.json']);state=json.loads(data['STATE.json'])
    put=json.loads(data['BLOB_00.put_observation.json'])
    proof=json.loads(data['upload_status_observation_v1/RESULT.json'])
    headers=json.loads(data['upload_status_observation_v1/PARSED_HEADERS.private.json'])
    body=data['upload_status_observation_v1/RESPONSE_BODY.private.bin']
    C.require(state['status']=='UNKNOWN_NO_WRITE_REPLAY' and state['create_attempted'] is False
        and state['last_failure']['code']=='BLOB_PUT_UNKNOWN' and put['source_bytes_read']==0
        and put['response_observed'] is False and state['request_sha256']==P.digest(data['REQUEST.json'])
        and req['request_id']==p['request_id'] and req['source_sha256']==p['original_protocol_sha256'],
        'ORIGINAL_STOP_SCOPE','Only the same closed pre-Create zero-consumption stop is eligible.')
    C.require(proof['status']=='ORIGINAL_UPLOAD_REPORTED_ZERO_PERSISTED_BYTES'
        and proof['request_id']==p['request_id'] and proof['http_status']==308
        and proof['response_complete'] is True and proof['persisted_bytes']==0
        and proof['object_bytes_sent']==0 and proof['blob_start_calls']==0
        and proof['dataset_create_calls']==0 and body==b'' and proof['response_sha256']==P.digest(body),
        'ORIGINAL_ZERO_STATUS','The actual original session must report zero persisted bytes.')
    h=Message()
    for k,v in headers['headers']:h[k]=v
    C.require(headers['parsed_headers_complete'] is True and not h.get_all('Range',[])
        and D.content_length(h)==0,'ORIGINAL_ZERO_HEADERS','Original complete HTTP308 has no Range and zero body.')
    C.require(native_closed(p['original_native_terminal'],'failed',4)
        and native_closed(p['status_native_terminal'],'succeeded',0),
        'ORIGINAL_OWNERS_CLOSED','Both original native operations must have complete durable terminal states.')
    m=P.validate_manifest(data['INPUT_MANIFEST.original.json'])
    C.require(m==req['manifest'] and len(m['files'])==1 and P.digest(data['INPUT_MANIFEST.original.json'])==req['manifest_sha256']
        and {k:m['files'][0][k] for k in ('name','logical_name','bytes','sha256')}==p['input']
        and req['account']['username']==p['expected_username']
        and state['ref']==p['expected_username']+'/'+req['slug'],
        'ORIGINAL_INPUT_ACCOUNT','The same complete input, original nonce and isolated owner are required.')
    token,url=U.upload_response(data['BLOB_00.response.json'])
    old_put=json.loads(data['BLOB_00.put_request.json'])
    C.require(old_put['session_uri']==url and old_put['bytes']==m['files'][0]['bytes']
        and old_put['sha256']==m['files'][0]['sha256'],
        'ORIGINAL_SESSION','Only the originally allocated acknowledged session is admitted.')
    status_request=json.loads(data['upload_status_observation_v1/REQUEST.json'])
    status_protocol=json.loads(data['upload_status_observation_v1/PROTOCOL.json'])
    C.require(P.digest(data['upload_status_observation_v1/PROTOCOL.json'])==p['status_protocol_sha256']
        and status_protocol['original_protocol_sha256']==p['original_protocol_sha256']
        and status_protocol['request_id']==p['request_id']
        and status_protocol['original_pins']=={n:p['original_pins'][n] for n in (
            'REQUEST.json','STATE.json','INPUT_MANIFEST.original.json','BLOB_00.response.json',
            'BLOB_00.put_request.json','BLOB_00.put_observation.json')}
        and status_request['session_uri']==url and status_request['method']=='PUT'
        and status_request['content_length']==0 and status_request['object_body_bytes']==0
        and status_request['content_range']=='bytes */%d'%m['files'][0]['bytes'],
        'ORIGINAL_STATUS_SESSION','The observed zero-byte query must bind the same original capability and prefix.')
    return req,data['INPUT_MANIFEST.original.json'],data['BLOB_00.response.json']


def classes(S,P,C,U,anchor):
    original,manifest_raw,blob_raw=anchor
    class OriginalUpload(S.SingleUploadTransport):
        def arm_original(self,file):
            C.require(file==original['manifest']['files'][0],'ORIGINAL_UPLOAD_INPUT','Keep the exact original input.')
            super().arm_one(file)
            self._blob_index=1  # Already allocated by the independently closed original owner.
            self._responses[0]=blob_raw
        def arm_one(self,*args,**kwargs):
            raise ValueError('NEW_BLOB_ALLOCATION_FORBIDDEN')
        def _request(self,action,values,*,mutation=False):
            C.require(action!='blob_start','NEW_BLOB_ALLOCATION_FORBIDDEN','This source cannot allocate a Blob.')
            return super()._request(action,values,mutation=mutation)
    class Completion(S.SingleDatasetManager):
        def _load(self,key):
            req=super()._load(key)
            C.require(req.get('continuation')=='original-zero-persisted-v1'
                and req.get('original_request_sha256')==P.digest(P.canonical(original)+b'\n')
                and all(req[k]==original[k] for k in ('nonce','slug','manifest','manifest_sha256','request_id')),
                'CONTINUATION_BINDING','The child claim must retain the same original input and resource.')
            return req
        def create(self,*args,**kwargs):
            raise ValueError('NEW_DATASET_INTENT_FORBIDDEN')
        def continue_once(self,key):
            self._key(key);self.path=self.root/key
            if self.path.exists() or self.path.is_symlink():
                self._load(key);return self._public()
            m=self._manifest(manifest_raw);f=m['files'][0];account=self.transport.account()
            C.require(account['username']==original['account']['username'],'AUTH_ACCOUNT_MISMATCH','Keep the original account.')
            free=os.statvfs(self.root)
            C.require(free.f_bavail*free.f_frsize>=f['bytes']+P.READBACK_JOURNAL_RESERVE,
                'READBACK_SPACE','Reserve the complete readback and bounded journal before dispatch.')
            values=dict(owner_slug=account['username'],slug=original['slug'],title=m['title'],
                license_name=m['license_name'],is_private=True,files=[{'token':U.upload_response(blob_raw)[0]}],description=m['description'])
            S.validate_create_one(values)
            req=dict(original,source_sha256=self.source_sha256,continuation='original-zero-persisted-v1',
                original_request_sha256=P.digest(P.canonical(original)+b'\n'))
            raw=P.canonical(req)+b'\n'
            self.path.mkdir(mode=0o700,exist_ok=False);P.sync_directory(self.root)
            P.create_bytes(self.path/'REQUEST.json',raw)
            P.create_bytes(self.path/'INPUT_MANIFEST.original.json',manifest_raw)
            P.create_bytes(self.path/'ORIGINAL_BLOB.response.json',blob_raw)
            self.r=dict(schema='hepta-private-dataset-journal-v1',method=S.METHOD,request_id=key,
                account=account,request_sha256=P.digest(raw),source_sha256=self.source_sha256,
                manifest_sha256=P.digest(manifest_raw),ref=account['username']+'/'+original['slug'],
                slug=original['slug'],status='ORIGINAL_ZERO_BYTE_COMPLETION_CLAIMED',events=[],
                create_attempted=False,create_ack_retained=False,mutation_dispatched=False,
                whole_inputs_verified=False,observation_count=0,resource_profile=m['resource_profile'])
            self._save()
            try:
                self.transport.arm_original(f)
                self.r['mutation_dispatched']=True;self._save()
                P.create_bytes(self.path/'PUT.request.json',P.canonical(dict(
                    original_blob_response_sha256=P.digest(blob_raw),session_uri=U.upload_response(blob_raw)[1],
                    bytes=f['bytes'],sha256=f['sha256'],content_range='bytes 0-%d/%d'%(f['bytes']-1,f['bytes']),
                    new_blob_allocations=0,automatic_retries=0))+b'\n')
                self._stage('ORIGINAL_SESSION_PUT_DISPATCHED')
                started,cpu=time.monotonic(),time.process_time()
                try:ack=self.transport.put_next(blob_raw,f)
                finally:
                    body=self.transport.last_put_response_bytes
                    if isinstance(body,bytes):P.create_bytes(self.path/'PUT.response_body.bin',body)
                    P.create_bytes(self.path/'PUT.observation.json',P.canonical(dict(
                        response_observed=isinstance(body,bytes),response_complete=self.transport.last_put_response_complete,
                        response_bytes=len(body) if isinstance(body,bytes) else None,
                        response_sha256=P.digest(body) if isinstance(body,bytes) else None,
                        source_bytes_read=self.transport.last_put_source_bytes_read,
                        wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu))+b'\n')
                P.create_bytes(self.path/'PUT.ack.json',P.canonical(ack)+b'\n')
                self._stage('ORIGINAL_SESSION_PUT_ACK',ack)
                self.transport.arm_create(values)
                P.create_bytes(self.path/'CREATE.wire.json',S.validate_create_one(values)+b'\n')
                self.r['create_attempted']=True;self._save()
                result=self._rpc('CREATE','dataset_create',values,True)
                C.require(not result.get('error') and result.get('ref')==self.r['ref'],
                    'CREATE_ACK_IDENTITY','The first Create must affirm the original unchanged target.')
                self.r['create_ack_retained']=True;self._stage('CREATE_ACK_PENDING_READBACK')
            except Exception as exc:self._fail(exc,'UNKNOWN_NO_WRITE_REPLAY')
            return self._public()
    return OriginalUpload,Completion


def main():
    os.umask(0o077);logging.disable(logging.CRITICAL)
    started,cpu=time.monotonic(),time.process_time()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('protocol',type=Path);parser.add_argument('protocol_sha256')
    parser.add_argument('operation',choices=('continue-once','observe','inspect'))
    a=parser.parse_args();raw=a.protocol.read_bytes()
    if len(raw)>32768 or hashlib.sha256(raw).hexdigest()!=a.protocol_sha256:raise ValueError('CONTINUATION_PROTOCOL_PIN')
    p=json.loads(raw)
    if (p['schema']!='hepta-original-zero-byte-completion-v1'
            or p['status']!='FROZEN_FOR_ONE_ORIGINAL_ZERO_BYTE_COMPLETION'
            or p['source_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError('CONTINUATION_SOURCE_PIN')
    base=Path(p['release'])
    sys.path[:0]=[str(base),str(base/'inherited')]
    import account_single_dataset as E
    oldp=E.release(base,p['original_protocol_sha256'])
    if p['account_alias']!=oldp['account_alias'] or p['expected_username']!=oldp['expected_username'] or p['request_id']!=oldp['request_id']:
        raise ValueError('ORIGINAL_PROTOCOL_ACCOUNT')
    import single_dataset as S,private_dataset as P,server_create_only as C,blob_upload_transport as U,download_redirect as D,account_mode as A
    anchor=admit(p,C,P,U,D)
    OriginalUpload,Completion=classes(S,P,C,U,anchor)
    original=A.load_original_account(Path.home()/A.ORIGINAL_ACCOUNT_RELATIVE)
    cfg=json.loads(original.CONFIG.read_text());entry,_=original.invocation(p['account_alias'],'batch',[],cfg)
    if entry['username']!=p['expected_username']:raise ValueError('ACCOUNT_IDENTITY')
    for name in ('KAGGLE_API_TOKEN','KAGGLE_USERNAME','KAGGLE_KEY','KAGGLE_CONFIG_DIR'):os.environ.pop(name,None)
    cls=OriginalUpload if a.operation=='continue-once' else S.SingleReadTransport
    t=cls(timeout=45,credentials_file=entry['credentials_file'],expected_username=entry['username'])
    t._load_credentials=types.MethodType(original.isolated_oauth_load,t)
    state=Path(p['original_request_directory'])/'original_session_completion_v1'
    m=Completion(t,state,source_sha256=a.protocol_sha256,protocol=p)
    with m.locked():
        if a.operation=='continue-once':out=m.continue_once(p['request_id'])
        elif a.operation=='observe':out=m.observe(p['request_id'])
        else:m._load(p['request_id']);out=m._public()
    print(json.dumps(dict(result=out,continuation='original-zero-persisted-v1',new_blob_allocations=0,
        cost=dict(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,billing_amount=None)),sort_keys=True))
    return 0 if out['status'] in ('CREATE_ACK_PENDING_READBACK','PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED') else 4


if __name__=='__main__':
    try:raise SystemExit(main())
    except SystemExit:raise
    except Exception as exc:
        print(json.dumps({'status':'COMPLETION_ADMISSION_FAILED','error_type':type(exc).__name__,
                          'code':getattr(exc,'code','COMPLETION_ADMISSION_FAILED')}))
        raise SystemExit(2)
