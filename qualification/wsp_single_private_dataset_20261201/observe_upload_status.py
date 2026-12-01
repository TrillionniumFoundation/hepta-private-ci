"""Query one original interrupted upload session with zero object bytes.

Google's documented status query uses PUT with Content-Length: 0 and
Content-Range: bytes */N. This sidecar cannot allocate a Blob, send data, create a
Dataset, or change the original journal. It consumes one fixed observation slot.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request


def main():
    os.umask(0o077)
    protocol_file=Path(sys.argv[1])
    raw=protocol_file.read_bytes()
    if len(raw)>16384 or hashlib.sha256(raw).hexdigest()!=sys.argv[2]:
        raise ValueError('OBSERVER_PROTOCOL_PIN')
    p=json.loads(raw)
    if (p['schema']!='hepta-original-upload-status-observation-v1'
            or p['operation']!='one-zero-body-status-query'
            or p['source_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError('OBSERVER_SCOPE')
    release=Path(p['release'])
    sys.path[:0]=[str(release),str(release/'inherited')]
    import account_single_dataset as A
    A.release(release,p['original_protocol_sha256'])
    import server_create_only as C,private_dataset as P,blob_upload_transport as U,download_redirect as D
    original=Path(p['original_request_directory'])
    C.private_directory(original)
    data={}
    for name,pin in p['original_pins'].items():
        b=C.bounded_read(original/name,2<<20)
        C.require({'bytes':len(b),'sha256':P.digest(b)}==pin,'ORIGINAL_PREFIX_PIN','The closed original prefix changed.')
        data[name]=b
    state=json.loads(data['STATE.json']);request=json.loads(data['REQUEST.json'])
    observation=json.loads(data['BLOB_00.put_observation.json'])
    C.require(state['status']=='UNKNOWN_NO_WRITE_REPLAY' and state['create_attempted'] is False
        and state['last_failure']['code']=='BLOB_PUT_UNKNOWN'
        and observation['source_bytes_read']==0 and observation['response_observed'] is False
        and request['request_id']==p['request_id'] and request['source_sha256']==p['original_protocol_sha256'],
        'CLOSED_PREFIX_SCOPE','Only this original stopped pre-Create zero-body-consumption prefix is admitted.')
    native=json.loads(C.bounded_read(Path(p['native_terminal']),65536))
    C.require(P.digest(P.canonical(native)+b'\n')==p['native_terminal_sha256']
        and native['state']=='failed' and native['exit_code']==4
        and native['output_complete'] is True and native['output_durable'] is True
        and native['terminal_publication_confirmed'] is True and native['timed_out'] is False,
        'ORIGINAL_NATIVE_TERMINAL','The original owner must be closed with complete durable streams.')
    for stream in ['stdout','stderr']:
        C.require(native['log_bytes'][stream]['seen']==native['log_bytes'][stream]['stored']
            and native['log_synced'][stream] is True and native['log_truncated'][stream] is False
            and native['log_errors'][stream] is None,'ORIGINAL_STREAMS','Retain complete original logs.')
    f=request['manifest']['files'][0]
    C.require(len(request['manifest']['files'])==1 and f['bytes']==p['bytes']
        and f['sha256']==p['input_sha256'],'INPUT_IDENTITY','The original whole-file identity is fixed.')
    token,url=U.upload_response(data['BLOB_00.response.json'])
    put_request=json.loads(data['BLOB_00.put_request.json'])
    C.require(put_request['session_uri']==url and put_request['bytes']==f['bytes']
        and put_request['sha256']==f['sha256'],'ORIGINAL_SESSION','The exact original upload session is required.')
    output=original/'upload_status_observation_v1'
    output.mkdir(mode=0o700,exist_ok=False)
    P.sync_directory(original)
    P.create_bytes(output/'PROTOCOL.json',raw)
    P.create_bytes(output/'REQUEST.json',P.canonical(dict(method='PUT',session_uri=url,
        content_length=0,content_range='bytes */%d'%f['bytes'],object_body_bytes=0,
        api_authorization=False,cookies=False,redirects=0,retries=0))+b'\n')
    started,cpu=time.monotonic(),time.process_time()
    record=dict(schema='hepta-original-upload-status-result-v1',request_id=p['request_id'],
        object_bytes_sent=0,blob_start_calls=0,dataset_create_calls=0,automatic_retries=0,
        original_journal_changed=False,status='OBSERVATION_UNKNOWN')
    t=U.UploadTransport(timeout=30)
    response=None
    try:
        req=urllib.request.Request(url,data=b'',method='PUT',headers={
            'Content-Length':'0','Content-Range':'bytes */%d'%f['bytes'],
            'User-Agent':'HeptaRuntime-OriginalUploadStatus/0.1.0'})
        opener=urllib.request.build_opener(U.NoRedirect())
        try:response=opener.open(req,timeout=30)
        except urllib.error.HTTPError as exc:response=exc
        headers={}
        D.response_headers(response,headers)
        P.create_bytes(output/'PARSED_HEADERS.private.json',P.canonical(headers)+b'\n')
        body=t._capture(response)
        P.create_bytes(output/'RESPONSE_BODY.private.bin',body)
        record.update(http_status=response.status,response_complete=True,response_sha256=P.digest(body),
                      response_bytes=len(body),framing=t.last_put_framing)
        ranges=response.headers.get_all('Range',[])
        C.require(len(ranges)<=1,'STATUS_RANGE_COUNT','At most one original persisted-range header is allowed.')
        if response.status in (200,201):
            record['status']='ORIGINAL_UPLOAD_REPORTED_COMPLETE'
        elif response.status==308 and not ranges:
            record.update(status='ORIGINAL_UPLOAD_REPORTED_ZERO_PERSISTED_BYTES',persisted_bytes=0)
        elif response.status==308:
            match=re.fullmatch(r'bytes=0-([0-9]+)',ranges[0])
            C.require(match is not None and 0<=int(match[1])<f['bytes'],'STATUS_RANGE','Original persisted range must fit this object.')
            record.update(status='ORIGINAL_UPLOAD_REPORTED_PARTIAL',persisted_bytes=int(match[1])+1)
        else:
            record['status']='ORIGINAL_SESSION_STATUS_REJECTED'
    except Exception as exc:
        record['error']={'code':getattr(exc,'code','OBSERVATION_TRANSPORT_ERROR'),'type':type(exc).__name__}
        if isinstance(t.last_put_response_bytes,bytes) and not (output/'RESPONSE_BODY.private.bin').exists():
            P.create_bytes(output/'RESPONSE_BODY.private.bin',t.last_put_response_bytes)
    finally:
        if response is not None:response.close()
        record.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
        P.create_bytes(output/'RESULT.json',P.canonical(record)+b'\n')
    print(json.dumps(record,sort_keys=True))
    return 0 if record['status'].startswith('ORIGINAL_UPLOAD_REPORTED_') else 4


if __name__=='__main__':
    try:raise SystemExit(main())
    except SystemExit:raise
    except Exception as exc:
        print(json.dumps({'status':'OBSERVER_ADMISSION_FAILED','error_type':type(exc).__name__,
                          'code':getattr(exc,'code','OBSERVER_ADMISSION_FAILED')}))
        raise SystemExit(2)
