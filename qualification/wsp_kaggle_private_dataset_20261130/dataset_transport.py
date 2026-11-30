"""Additional official Dataset RPCs; original account authentication is inherited."""
from __future__ import annotations
import contextlib
import hashlib
import http.client
import io
import importlib
import json
import os
from pathlib import Path
import stat
import urllib.error
import urllib.request
from kaggle_transport import (KaggleTransport, AdapterError, RemoteError, NoRedirect,
    API_ORIGIN, MAX_ERROR_BYTES, safe_http_error_diagnostics)

MAX_DATASET_RESPONSE_BYTES = 4 << 20

SDK_FILES = {
  "kagglesdk.blobs.types.blob_api_service": {
    "bytes": 5048,
    "sha256": "ea20336575b7a344c065a905aaa97d1ff3898b17442c1a52dabd85c3775fe337"
  },
  "kagglesdk.datasets.types.dataset_api_service": {
    "bytes": 89971,
    "sha256": "0ecb08b2f5b9257c4e5e09213b23990cb810079200840d553719ade3ea0eb675"
  },
  "kagglesdk.kernels.types.kernels_api_service": {
    "bytes": 90836,
    "sha256": "a7dd65206e7fc27950385e7b163cda48a40766eb8ff7f89d7a334b9bfb151b5c"
  }
}
RPC = {
 'kernel_get': ('kernels.KernelsApiService','GetKernel','kagglesdk.kernels.types.kernels_api_service','ApiGetKernelRequest'),
 'blob_start': ('blobs.BlobApiService','StartBlobUpload','kagglesdk.blobs.types.blob_api_service','ApiStartBlobUploadRequest'),
 'dataset_create': ('datasets.DatasetApiService','CreateDataset','kagglesdk.datasets.types.dataset_api_service','ApiCreateDatasetRequest'),
 'dataset_get': ('datasets.DatasetApiService','GetDataset','kagglesdk.datasets.types.dataset_api_service','ApiGetDatasetRequest'),
 'dataset_list': ('datasets.DatasetApiService','ListDatasetFiles','kagglesdk.datasets.types.dataset_api_service','ApiListDatasetFilesRequest'),
 'dataset_download': ('datasets.DatasetApiService','DownloadDataset','kagglesdk.datasets.types.dataset_api_service','ApiDownloadDatasetRequest'),
}

def sdk_payload(action, values):
    _, _, module_name, class_name = RPC[action]
    module = importlib.import_module(module_name)
    raw = Path(module.__file__).read_bytes()
    pin = SDK_FILES[module_name]
    if len(raw) != pin['bytes'] or hashlib.sha256(raw).hexdigest() != pin['sha256']:
        raise AdapterError('SDK_SOURCE_CHANGED', 'Dataset SDK source differs from the qualified official snapshot.')
    cls = getattr(module, class_name); obj = cls()
    for key, value in values.items():
        if not isinstance(getattr(cls, key, None), property):
            raise AdapterError('SDK_CONTRACT', 'Unknown official Dataset request field.')
        if action == 'blob_start' and key == 'type':
            value = module.ApiBlobType[value]
        if action == 'dataset_create' and key == 'files':
            rows = []
            for item in value:
                if set(item) != {'token'} or not isinstance(item['token'], str) or not item['token']:
                    raise AdapterError('SDK_CONTRACT', 'A Dataset file must refer to one completed original blob token.')
                row = module.ApiDatasetNewFile(); row.token = item['token']; rows.append(row)
            value = rows
        setattr(obj, key, value)
    result = obj.to_dict()
    if action == 'dataset_create' and result.get('isPrivate') is not True:
        raise AdapterError('PRIVATE_REQUIRED', 'The serialized Dataset request must explicitly require privacy.')
    return result

class DatasetTransport(KaggleTransport):
    def _request(self, action, values, *, mutation=False):
        if action not in RPC:
            return super()._request(action, values, mutation=mutation)
        self.last_response_bytes = None
        self.last_response_complete = None
        service, method, _, _ = RPC[action]
        payload = sdk_payload(action, values)
        if not self.token or self.basic:
            raise AdapterError('OAUTH_ONLY', 'Dataset actions require the original isolated OAuth account mode.')
        headers = {'Content-Type':'application/json','Accept':'application/json',
                   'User-Agent':'HeptaRuntime-PrivateDataset/0.1.0',
                   'Authorization':'Bearer '+self.token}
        req = urllib.request.Request(API_ORIGIN+'/v1/'+service+'/'+method,
            data=json.dumps(payload).encode(), headers=headers, method='POST')
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                body = response.read(MAX_DATASET_RESPONSE_BYTES+1)
                self.last_response_bytes = body
                self.last_response_complete = len(body)<=MAX_DATASET_RESPONSE_BYTES
                if len(body)>MAX_DATASET_RESPONSE_BYTES or 'application/json' not in response.headers.get('Content-Type','').lower():
                    raise RemoteError('INVALID_DATASET_RESPONSE','Dataset response type or size failed.',ambiguous=mutation)
                result = json.loads(body)
                if not isinstance(result,dict):
                    raise RemoteError('INVALID_DATASET_RESPONSE','Dataset response must be an object.',ambiguous=mutation)
                code=result.get('code')
                if type(code) is int and code>=400:
                    raise RemoteError('REMOTE_REJECTED','Dataset RPC rejected.',status=code,ambiguous=mutation)
                return result
        except urllib.error.HTTPError as exc:
            try:
                try:
                    body=exc.read(MAX_ERROR_BYTES+1)
                    complete=len(body)<=MAX_ERROR_BYTES
                except http.client.IncompleteRead as partial:
                    body=partial.partial[:MAX_ERROR_BYTES+1]
                    complete=False
                self.last_response_bytes=body
                self.last_response_complete=complete
                proxy=urllib.error.HTTPError(exc.url,exc.code,exc.msg,exc.headers,io.BytesIO(body))
                diagnostics=safe_http_error_diagnostics(proxy, action)
            except Exception:diagnostics={'rpc_action':action}
            finally:
                with contextlib.suppress(Exception):exc.close()
            raise RemoteError('HTTP_ERROR','Dataset HTTP request failed.',status=exc.code,
                              ambiguous=mutation,diagnostics=diagnostics) from None
        except http.client.IncompleteRead as exc:
            self.last_response_bytes=exc.partial[:MAX_DATASET_RESPONSE_BYTES+1]
            self.last_response_complete=False
            raise RemoteError('INCOMPLETE_DATASET_RESPONSE','Original response prefix was retained.',ambiguous=mutation) from None
        except (urllib.error.URLError,TimeoutError,OSError,json.JSONDecodeError):
            raise RemoteError('TRANSPORT_ERROR','Dataset transport did not yield a complete response.',ambiguous=mutation) from None

    def put_blob(self, url, path, *, expected_size, expected_sha256):
        """One complete anonymous PUT. No redirects, chunks, resume or retries."""
        self._download_url(url)
        opener=urllib.request.build_opener(NoRedirect())
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_uid!=os.getuid() or before.st_size!=expected_size:
                raise AdapterError('INPUT_IDENTITY','Whole upload source identity failed.')
            with os.fdopen(fd,'rb',closefd=False) as f:
                h=hashlib.sha256()
                while True:
                    data=f.read(1<<20)
                    if not data:break
                    h.update(data)
                if h.hexdigest()!=expected_sha256:
                    raise AdapterError('INPUT_IDENTITY','Whole upload source SHA failed.')
                f.seek(0)
                req=urllib.request.Request(url,data=f,method='PUT',headers={
                    'Content-Type':'application/octet-stream','Content-Length':str(expected_size),
                    'User-Agent':'HeptaRuntime-PrivateDataset/0.1.0'})
                try:
                    with opener.open(req,timeout=self.timeout) as response:
                        body=response.read(MAX_ERROR_BYTES+1)
                        if response.status not in (200,201) or len(body)>MAX_ERROR_BYTES:
                            raise RemoteError('BLOB_PUT_ACK_UNKNOWN','Whole upload did not return a bounded complete success ACK.',ambiguous=True)
                        result={'http_status':response.status,'response_bytes':len(body),
                                'response_sha256':hashlib.sha256(body).hexdigest(),'bytes_sent_expected':expected_size,
                                'api_authorization_sent':False,'redirects':0,'automatic_retries':0}
                except urllib.error.HTTPError as exc:
                    with contextlib.suppress(Exception):exc.close()
                    raise RemoteError('BLOB_PUT_HTTP_ERROR','Whole upload HTTP request failed.',status=exc.code,ambiguous=True) from None
                except (urllib.error.URLError,TimeoutError,OSError):
                    raise RemoteError('BLOB_PUT_UNKNOWN','Whole upload response is unknown.',ambiguous=True) from None
                after=os.fstat(fd)
                fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
                if any(getattr(before,k)!=getattr(after,k) for k in fields):
                    raise RemoteError('INPUT_CHANGED_DURING_PUT','Source changed while uploading.',ambiguous=True)
                return result
        finally:os.close(fd)
