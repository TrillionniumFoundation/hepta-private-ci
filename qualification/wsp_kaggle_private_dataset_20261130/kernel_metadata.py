"""One version/source-bound original GetKernel observation; no provider write."""
import hashlib
import json
from pathlib import Path
import re
import time
from kaggle_transport import AdapterError
from private_dataset import KEY, canonical, create_bytes, digest, sync_directory

def observe_kernel(transport, state_root, key, ref, version, source_sha256, release_sha256):
    if not KEY.fullmatch(key) or type(version) is not int or version<1 or not re.fullmatch('[0-9a-f]{64}',source_sha256):
        raise AdapterError('METADATA_IDENTITY','Exact original key, version and full source SHA are required.')
    parts=ref.split('/')
    account=transport.account()
    if len(parts)!=2 or parts[0]!=account['username'] or not re.fullmatch('[a-z0-9][a-z0-9-]{0,100}',parts[1]):
        raise AdapterError('AUTH_ACCOUNT_MISMATCH','Metadata observation must belong to the configured original account.')
    parent=Path(state_root)/'kernel_metadata'
    try:parent.mkdir(mode=0o700,exist_ok=False);sync_directory(Path(state_root))
    except FileExistsError:pass
    root=parent/key;root.mkdir(mode=0o700,exist_ok=False);sync_directory(parent)
    request=dict(schema='hepta-kaggle-kernel-metadata-request-v1',key=key,ref=ref,version=version,
                 source_sha256=source_sha256,release_sha256=release_sha256)
    create_bytes(root/'REQUEST.json',canonical(request)+b'\n')
    started=time.monotonic();cpu=time.process_time()
    result=dict(schema='hepta-kaggle-kernel-metadata-result-v1',status='UNKNOWN',request=request,
                provider_mutations=0,network_effect='Metadata does not establish DNS or outbound network reachability.')
    try:
        response=transport.call('kernel_get',dict(user_name=parts[0],kernel_slug=parts[1],version_label=str(version)))
        raw=transport.last_response_bytes
        if not isinstance(raw,bytes) or json.loads(raw)!=response:
            raise AdapterError('RAW_RESPONSE_REQUIRED','Complete original GetKernel JSON is required.')
        create_bytes(root/'GET_KERNEL.original.json',raw)
        result['original_response']=dict(bytes=len(raw),sha256=digest(raw))
        meta=response.get('metadata');blob=response.get('blob')
        if not isinstance(meta,dict) or not isinstance(blob,dict) or type(meta.get('id')) is not int or meta['id']<=0:
            raise AdapterError('KERNEL_IDENTITY','GetKernel metadata and original blob are required.')
        if meta.get('ref')!=ref or meta.get('author')!=account['username'] or meta.get('isPrivate') is not True or type(meta.get('currentVersionNumber')) is not int or meta['currentVersionNumber']!=version:
            raise AdapterError('KERNEL_IDENTITY','GetKernel owner/private/ref/version differs.')
        code=blob.get('source')
        if not isinstance(code,str) or hashlib.sha256(code.encode()).hexdigest()!=source_sha256:
            raise AdapterError('KERNEL_SOURCE','GetKernel complete original source differs.')
        result['enable_internet']=dict(present='enableInternet' in meta,
            value=meta.get('enableInternet') if type(meta.get('enableInternet')) is bool else None,
            typed=type(meta.get('enableInternet')) is bool)
        result['status']='ORIGINAL_VERSION_SOURCE_METADATA_VERIFIED'
    except Exception as exc:
        result['error']=exc.as_dict() if isinstance(exc,AdapterError) else dict(code='LOCAL_EXCEPTION',type=type(exc).__name__)
    result['process_cpu_prefix_seconds']=time.process_time()-cpu
    result['wall_prefix_seconds']=time.monotonic()-started
    result['unmeasured_tail']='Result write, console and interpreter exit.'
    create_bytes(root/'RESULT.json',canonical(result)+b'\n')
    return result
