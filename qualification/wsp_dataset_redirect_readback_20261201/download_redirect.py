"""Read-only Dataset HTTP302 capabilities and anonymous whole-file GET.

The original JSON RPC transport, download validator and spent upload claims are
unchanged. Parsed response headers are explicitly metadata, never original JSON.
"""
from __future__ import annotations
import contextlib
import hashlib
import http.client
import json
import os
import re
import stat
import time
import urllib.error
import urllib.parse
import urllib.request

import blob_upload_transport as U
import dataset_transport as T
import private_dataset as P
import server_create_only as C
from kaggle_transport import AdapterError, NoRedirect, RemoteError, API_ORIGIN, remember_secret

MAX_HEADERS = 64 << 10
MAX_HEADER_COUNT = 128
GET_BLOCK = 128 << 10


def location_url(value):
    C.require(isinstance(value, str) and 1 <= len(value.encode()) <= P.MAX_URL
              and all(33 <= ord(c) < 127 for c in value),
              'REDIRECT_LOCATION', 'One bounded exact ASCII HTTPS capability is required.')
    remember_secret(value)
    try:
        u = urllib.parse.urlsplit(value)
        parts = u.path.split('/')
        decoded = urllib.parse.unquote(u.path, errors='strict').split('/')
        valid = (u.scheme == 'https'
            and u.netloc in ('storage.googleapis.com', 'storage.googleapis.com:443')
            and u.hostname == 'storage.googleapis.com' and u.port in (None, 443)
            and u.username is None and u.password is None and not u.fragment
            and urllib.parse.urlunsplit(u) == value
            and len(parts) >= 3 and parts[0] == ''
            and re.fullmatch(r'[a-z0-9][a-z0-9._-]{1,221}', parts[1])
            and all(p and p not in ('.', '..') for p in parts[1:])
            and all(p and p not in ('.', '..') for p in decoded[1:])
            and len(parts) == len(decoded)
            and re.fullmatch(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/-]+", u.path)
            and not re.search(r'%(?![0-9A-Fa-f]{2})', u.path + u.query))
    except (ValueError, UnicodeError):
        valid = False
    C.require(bool(valid), 'REDIRECT_URL_SCOPE',
              'Only the unmodified authenticated Cloud Storage bucket/object URL is admitted.')
    return value


def response_headers(response, record):
    pairs = list(response.headers.raw_items())
    raw = P.canonical(pairs)
    record.update(parsed_headers_are_not_wire_bytes=True,
                  parsed_header_count=len(pairs), parsed_header_json_bytes=len(raw))
    if len(pairs) > MAX_HEADER_COUNT or len(raw) > MAX_HEADERS:
        record.update(parsed_headers_complete=False,
                      parsed_header_json_prefix_hex=raw[:MAX_HEADERS].hex())
        raise AdapterError('RESPONSE_HEADER_LIMIT',
                           'The bounded original parsed-header prefix was retained.')
    record.update(parsed_headers_complete=True, headers=pairs)
    return pairs


def content_length(headers):
    lengths = headers.get_all('Content-Length', [])
    transfer = headers.get_all('Transfer-Encoding', [])
    encoding = headers.get_all('Content-Encoding', [])
    valid = (bool(lengths)
        and all(isinstance(x, str) and re.fullmatch(r'[0-9]{1,10}', x.strip()) for x in lengths)
        and len({int(x.strip()) for x in lengths}) == 1
        and not transfer and all(x.strip().lower() == 'identity' for x in encoding))
    C.require(valid, 'DOWNLOAD_FRAMING',
              'Whole downloads require consistent Content-Length and no transfer/content encoding.')
    return int(lengths[0].strip())


class RedirectTransport(U.UploadTransport):
    """No public method in this transport can dispatch a provider write."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._scope = None
        self._seen = set()
        self._next_file = 0
        self._pending = None
        self._get_spent = set()
        self.last_redirect = None
        self.last_redirect_body = None
        self.last_redirect_wire = None
        self.last_download = None
        self.download_receipt_sink = None

    def arm_readback(self, owner, slug, files, original_dataset_id):
        C.require(self._scope is None and len(files) == 6
                  and type(original_dataset_id) is int and original_dataset_id > 0,
                  'READBACK_SCOPE', 'One original six-file private version-one resource is required.')
        self._scope = dict(owner=owner, slug=slug, files=[dict(f) for f in files],
                           dataset_id=original_dataset_id)

    def _request(self, action, values, *, mutation=False):
        C.require(mutation is False and action in
                  ('introspect', 'dataset_get', 'dataset_list', 'dataset_download'),
                  'READONLY_ROUTE', 'This source cannot allocate blobs, PUT, Create, Version, Update or Delete.')
        if action == 'introspect':
            return T.DatasetTransport._request(self, action, values, mutation=False)
        C.require(self._scope is not None, 'UNARMED_READBACK', 'Original identity admission precedes Dataset reads.')
        s = self._scope
        if action == 'dataset_get':
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'])
        elif action == 'dataset_list':
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'],
                            dataset_version_number=1, page_size=100, page_token='')
        else:
            C.require(self._next_file < 6 and self._pending is None,
                      'DOWNLOAD_ORDER', 'Only the next frozen whole file may be requested.')
            f = s['files'][self._next_file]
            expected = dict(owner_slug=s['owner'], dataset_slug=s['slug'],
                            file_name=f['name'], dataset_version_number=1, raw=True)
        key = (action, self._next_file if action == 'dataset_download' else None)
        C.require(values == expected and key not in self._seen, 'READONLY_ONCE_BINDING',
                  'Read-only RPCs must retain the original target, version, order and exact fields.')
        self._seen.add(key)
        if action != 'dataset_download':
            return T.DatasetTransport._request(self, action, values, mutation=False)
        return self._redirect(values)

    def _redirect(self, values):
        self.last_redirect = dict(schema='hepta-http-redirect-observation-v1',
            parsed_headers_are_not_wire_bytes=True, original_body_observed=False,
            response_complete=False, api_redirects_followed=0)
        self.last_redirect_body = None
        self.last_redirect_wire = None
        self.last_response_bytes = None
        self.last_response_complete = None
        payload = T.sdk_payload('dataset_download', values)
        C.require(payload.get('ownerSlug') == values['owner_slug']
                  and payload.get('datasetSlug') == values['dataset_slug']
                  and payload.get('fileName') == values['file_name']
                  and payload.get('datasetVersionNumber') == 1 and payload.get('raw') is True,
                  'DOWNLOAD_SDK_BINDING', 'The actual qualified SDK request must retain the versioned raw file.')
        wire = json.dumps(payload).encode()
        C.require(len(wire) <= P.MAX_RPC_REQUEST and self.token and not self.basic,
                  'DOWNLOAD_API_AUTH', 'The original isolated OAuth API request is required.')
        self.last_redirect_wire = wire
        req = urllib.request.Request(API_ORIGIN + '/v1/datasets.DatasetApiService/DownloadDataset',
            data=wire, method='POST', headers={'Content-Type':'application/json',
            'Accept':'*/*', 'User-Agent':'HeptaRuntime-DatasetRedirectReadback/0.1.0',
            'Authorization':'Bearer ' + self.token})
        response = None
        self.last_put_response_bytes = None
        self.last_put_response_complete = None
        self.last_put_status = None
        self.last_put_declared_length = None
        self.last_put_framing = None
        self.last_put_eof_observed = False
        self.last_put_transfer_encoding_count = None
        try:
            try:
                response = self.opener.open(req, timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                response = exc
            self.last_redirect['http_status'] = response.status
            response_headers(response, self.last_redirect)
            body = self._capture(response)  # The unchanged strict bounded framing helper.
            self.last_redirect_body = body
            self.last_redirect.update(original_body_observed=True,
                body_bytes=len(body), body_sha256=P.digest(body), response_complete=True,
                framing=self.last_put_framing, declared_length=self.last_put_declared_length,
                message_eof_observed=self.last_put_eof_observed)
            C.require(response.status == 302, 'DOWNLOAD_REDIRECT_STATUS',
                      'Only one complete actual HTTP302 response authorizes this capability.')
            locations = response.headers.get_all('Location', [])
            C.require(len(locations) == 1, 'DOWNLOAD_LOCATION_COUNT',
                      'Exactly one original Location header is required.')
            url = location_url(locations[0])
            self._pending = (self._next_file, url)
            self.last_redirect['location_sha256'] = P.digest(url.encode())
            self.last_redirect['capability_admitted'] = True
            return {'request':{'url':url}, 'derived_from_original_http302':True}
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
            raise RemoteError('DOWNLOAD_REDIRECT_UNKNOWN',
                              'The original versioned redirect request did not yield a complete admitted response.',
                              ambiguous=False) from None
        finally:
            if isinstance(self.last_put_response_bytes, bytes):
                self.last_redirect_body = self.last_put_response_bytes
                self.last_redirect.update(original_body_observed=True,
                    body_bytes=len(self.last_redirect_body),
                    body_sha256=P.digest(self.last_redirect_body),
                    response_complete=self.last_put_response_complete is True,
                    framing=self.last_put_framing, declared_length=self.last_put_declared_length,
                    message_eof_observed=self.last_put_eof_observed)
            if response is not None:
                with contextlib.suppress(Exception):
                    response.close()

    def download(self, url, path, *, expected_size, max_bytes, require_content_length=False):
        ordinal = self._next_file
        C.require(self._scope is not None and ordinal < 6
                  and self._pending == (ordinal, url) and ordinal not in self._get_spent,
                  'GET_CAPABILITY_BINDING', 'Only the just-retained original capability may be consumed once.')
        f = self._scope['files'][ordinal]
        C.require(expected_size == max_bytes == f['bytes'] and require_content_length is True
                  and path.name == f['name'] and callable(self.download_receipt_sink),
                  'GET_WHOLE_INPUT_BINDING', 'Exact original file length/name and durable receipt collection are required.')
        location_url(url)
        self._get_spent.add(ordinal)
        started, cpu = time.monotonic(), time.process_time()
        record = dict(schema='hepta-anonymous-whole-get-v1', ordinal=ordinal,
            capability_sha256=P.digest(url.encode()), expected_bytes=f['bytes'],
            expected_sha256=f['sha256'], api_authorization_sent=False,
            cookies_sent=False, redirects=0, automatic_retries=0,
            observed_bytes=0, saved_bytes=0, complete=False, response_observed=False)
        self.last_download = record
        response = None; fd = None; h = hashlib.sha256(); count = 0
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            req = urllib.request.Request(url, method='GET', headers={
                'User-Agent':'HeptaRuntime-DatasetRedirectReadback/0.1.0',
                'Accept-Encoding':'identity'})
            opener = urllib.request.build_opener(NoRedirect())
            try:
                response = opener.open(req, timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                response = exc
            record.update(response_observed=True, http_status=response.status)
            response_headers(response, record)
            declared = content_length(response.headers)
            record['declared_length'] = declared
            C.require(response.status == 200, 'DOWNLOAD_HTTP_STATUS',
                      'Only a complete HTTP200 whole-file response is accepted; redirects are not followed.')
            while count <= f['bytes']:
                try:
                    block = response.read(min(GET_BLOCK, f['bytes'] + 1 - count))
                except http.client.IncompleteRead as exc:
                    block = exc.partial[:f['bytes'] + 1 - count]
                    if block:
                        record['observed_bytes'] += len(block)
                        view = memoryview(block)
                        while view:
                            written = os.write(fd, view)
                            if written <= 0:
                                raise OSError('DOWNLOAD_SHORT_WRITE')
                            h.update(view[:written]); count += written; view = view[written:]
                            record['saved_bytes'] = count
                    raise RemoteError('DOWNLOAD_BODY_INCOMPLETE',
                                      'The original incomplete body prefix was retained.', ambiguous=False) from None
                if not block:
                    record['message_eof_observed'] = True
                    break
                record['observed_bytes'] += len(block)
                view = memoryview(block)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        raise OSError('DOWNLOAD_SHORT_WRITE')
                    h.update(view[:written]); count += written; view = view[written:]
                    record['saved_bytes'] = count
            os.fsync(fd)
            record.update(saved_prefix_sha256=h.hexdigest(), file_fsync_complete=True)
            C.require(declared == count == f['bytes'] and record.get('message_eof_observed') is True
                      and h.hexdigest() == f['sha256'], 'DOWNLOAD_WHOLE_IDENTITY',
                      'The full message length and complete SHA must match the original frozen file.')
            st = os.fstat(fd)
            C.require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
                      and st.st_nlink == 1 and st.st_size == count,
                      'DOWNLOAD_OUTPUT_IDENTITY', 'The retained complete file identity changed.')
            record['complete'] = True
            self._pending = None; self._next_file += 1
            return dict(bytes=count, sha256=h.hexdigest(), http_content_length=declared,
                        response_complete=True, anonymous_get=True, redirects=0, automatic_retries=0)
        except BaseException as exc:
            record['error'] = (exc.as_dict() if isinstance(exc, AdapterError)
                               else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__})
            raise
        finally:
            if fd is not None:
                try:
                    os.fsync(fd)
                    record['file_fsync_complete'] = True
                except BaseException as exc:
                    record['file_fsync_error'] = {'type':type(exc).__name__}
                    record['complete'] = False
                os.close(fd)
            if response is not None:
                with contextlib.suppress(Exception):
                    response.close()
            record.update(saved_bytes=count, saved_prefix_sha256=h.hexdigest(),
                          local_cpu_prefix_seconds=time.process_time()-cpu,
                          wall_prefix_seconds=time.monotonic()-started)
            # The caller installs this sink before any GET. A sink failure forbids success.
            self.download_receipt_sink(record)
            C.require(record.get('file_fsync_complete') is True and not record.get('file_fsync_error'),
                      'DOWNLOAD_RETENTION', 'The complete or failed original file prefix was not durably retained.')

    def put_blob(self, *args, **kwargs):
        raise AdapterError('READONLY_ROUTE', 'This independent source has no PUT route.')

    def put_next(self, *args, **kwargs):
        raise AdapterError('READONLY_ROUTE', 'This independent source has no PUT route.')
