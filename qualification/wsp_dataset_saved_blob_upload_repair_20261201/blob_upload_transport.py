"""Upload-only, once-only consumption of authenticated complete Blob ACKs.

The inherited download validator is deliberately unchanged. A session URL is a
private bearer capability; it is never reconstructed, redirected, or retried.
"""
from __future__ import annotations
import hashlib
import http.client
import json
import os
import re
import stat
import urllib.error
import urllib.parse
import urllib.request

import private_dataset as P
import server_create_only as C
from kaggle_transport import AdapterError, NoRedirect, RemoteError, remember_secret

MAX_PUT_RESPONSE = 64 << 10
UPLOAD_HOST = 'www.googleapis.com'


def upload_response(raw):
    C.require(isinstance(raw, bytes) and 1 <= len(raw) <= P.MAX_RESPONSE_PREFIX,
              'UPLOAD_ACK_BYTES', 'A complete bounded original Blob ACK is required.')
    result = json.loads(raw)
    C.require(isinstance(result, dict) and set(result) == {'token', 'createUrl'},
              'UPLOAD_ACK_SCHEMA', 'The original token and session URI must be the only ACK fields.')
    token, url = result['token'], result['createUrl']
    C.require(isinstance(token, str) and 1 <= len(token.encode()) <= P.MAX_TOKEN
              and all(32 <= ord(c) < 127 for c in token)
              and isinstance(url, str) and 1 <= len(url.encode()) <= P.MAX_URL
              and all(33 <= ord(c) < 127 for c in url),
              'UPLOAD_ACK_FIELDS', 'A bounded ASCII token and HTTPS upload capability are required.')
    remember_secret(token)
    remember_secret(url)
    try:
        u = urllib.parse.urlsplit(url)
        fields = urllib.parse.parse_qsl(u.query, keep_blank_values=True,
                                       strict_parsing=True, max_num_fields=2)
        admitted = (u.scheme == 'https' and u.netloc == UPLOAD_HOST
                    and u.hostname == UPLOAD_HOST and u.port is None
                    and u.username is None and u.password is None and not u.fragment
                    and re.fullmatch(r'/upload/storage/v1/b/[A-Za-z0-9_.-]{1,222}/o', u.path)
                    and len(fields) == 2 and len({k for k, _ in fields}) == 2
                    and dict(fields).get('uploadType') == 'resumable'
                    and set(dict(fields)) == {'uploadType', 'upload_id'}
                    and re.fullmatch(r'[A-Za-z0-9_-]{1,4096}', dict(fields)['upload_id']))
    except (ValueError, TypeError):
        admitted = False
    C.require(bool(admitted), 'UPLOAD_URL_SCOPE',
              'Only the acknowledged exact HTTPS Cloud Storage upload endpoint is admitted.')
    return token, url


class _CountedReader:
    def __init__(self, file, expected):
        self.file = file
        self.expected = expected
        self.count = 0
        self.sha = hashlib.sha256()

    def read(self, size=-1):
        data = self.file.read(size)
        self.count += len(data)
        C.require(self.count <= self.expected, 'UPLOAD_SOURCE_LENGTH',
                  'The upload source exceeded the frozen whole-file length.')
        self.sha.update(data)
        return data


class UploadTransport(C.ScopedTransport):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._files = None
        self._responses = {}
        self._put_attempted = set()
        self._put_completed = 0
        self._tokens = []
        self.last_put_response_bytes = None
        self.last_put_response_complete = None
        self.last_put_status = None
        self.last_put_declared_length = None
        self.last_put_framing = None
        self.last_put_eof_observed = False
        self.last_put_transfer_encoding_count = None
        self.last_put_source_bytes_read = 0

    def arm_saved_upload(self, files, original_ack):
        C.require(self._files is None and self._blob_intents is None and len(files) == 6,
                  'UPLOAD_REPAIR_ARM', 'One already-started Blob followed by five new ordinals is required.')
        upload_response(original_ack)
        self._files = [dict(f) for f in files]
        self._blob_intents = [dict(type='DATASET', name=f['name'],
            content_type='application/octet-stream', content_length=f['bytes']) for f in files]
        self._blob_index = 1  # Ordinal zero was spent by the immutable previous process.
        self._responses[0] = original_ack

    def arm_uploads(self, files):
        raise AdapterError('BLOB_ZERO_REPLAY_FORBIDDEN', 'This transport cannot allocate Blob zero again.')

    def put_blob(self, *args, **kwargs):
        raise AdapterError('UNBOUND_UPLOAD_FORBIDDEN', 'Use a complete admitted response and the next frozen file.')

    def _request(self, action, values, *, mutation=False):
        ordinal = self._blob_index
        if action == 'blob_start':
            C.require(self._files is not None and ordinal >= 1
                      and self._put_completed == ordinal,
                      'UPLOAD_ORDER', 'The preceding complete PUT must be acknowledged before another Blob starts.')
        result = super()._request(action, values, mutation=mutation)
        if action == 'blob_start':
            raw = self.last_response_bytes
            C.require(self.last_response_complete is True and isinstance(raw, bytes)
                      and json.loads(raw) == result, 'UPLOAD_ACK_COMPLETE',
                      'Only a complete original response can authorize a PUT.')
            upload_response(raw)
            self._responses[ordinal] = raw
        return result

    def arm_create(self, values):
        C.require(self._put_completed == 6 and values['files'] == self._tokens,
                  'UPLOADS_INCOMPLETE', 'Create requires exactly the six successfully uploaded original tokens.')
        return super().arm_create(values)

    def _capture(self, response):
        self.last_put_status = response.status
        self.last_put_response_bytes = b''
        self.last_put_response_complete = False
        headers = response.headers
        lengths = headers.get_all('Content-Length', [])
        transfer = headers.get_all('Transfer-Encoding', [])
        valid_lengths = (all(isinstance(v, str) and re.fullmatch(r'[0-9]{1,10}', v.strip())
                             for v in lengths)
                         and (not lengths or len({int(v.strip()) for v in lengths}) == 1))
        declared = int(lengths[0].strip()) if lengths and valid_lengths else None
        self.last_put_declared_length = declared
        self.last_put_transfer_encoding_count = len(transfer)
        # stdlib chunk decoding is deliberately not a strict CRLF proof.
        # This narrow repair admits no Transfer-Encoding, even a valid chunked response.
        framing_ok = valid_lengths and not transfer
        self.last_put_framing = ('transfer-encoding-not-admitted' if transfer else
            'invalid-content-length' if not valid_lengths else
            'content-length' if lengths else 'connection-close')
        # read(amt) may return a short Content-Length body without raising.
        # Retain each observed prefix, prove EOF, and independently check length.
        while len(self.last_put_response_bytes) <= MAX_PUT_RESPONSE:
            room = MAX_PUT_RESPONSE + 1 - len(self.last_put_response_bytes)
            try:
                block = response.read(room)
            except http.client.IncompleteRead as exc:
                self.last_put_response_bytes += exc.partial[:room]
                raise RemoteError('BLOB_PUT_RESPONSE_INCOMPLETE',
                                  'The bounded original PUT response prefix was retained.', ambiguous=True) from None
            if not block:
                self.last_put_eof_observed = True
                break
            self.last_put_response_bytes += block
        raw = self.last_put_response_bytes
        C.require(len(raw) <= MAX_PUT_RESPONSE,
                  'BLOB_PUT_RESPONSE_LIMIT', 'The original PUT response exceeded its fixed byte bound.')
        C.require(framing_ok and self.last_put_eof_observed
                  and (declared is None or declared == len(raw)),
                  'BLOB_PUT_RESPONSE_FRAMING', 'The returned bounded body did not prove complete HTTP framing.')
        self.last_put_response_complete = True
        return raw

    def put_next(self, raw, frozen_file):
        ordinal = self._put_completed
        C.require(self._files is not None and ordinal < 6
                  and ordinal not in self._put_attempted
                  and self._blob_index == ordinal + 1
                  and raw == self._responses.get(ordinal)
                  and frozen_file == self._files[ordinal],
                  'UPLOAD_ONCE_BINDING', 'Only the next complete original ACK and whole input may be consumed once.')
        token, url = upload_response(raw)
        f = self._files[ordinal]
        P.read_input(f['path'], f['bytes'], f['sha256'])
        self._put_attempted.add(ordinal)  # A local or remote failure cannot retry this ordinal.
        self.last_put_response_bytes = None
        self.last_put_response_complete = None
        self.last_put_status = None
        self.last_put_declared_length = None
        self.last_put_framing = None
        self.last_put_eof_observed = False
        self.last_put_transfer_encoding_count = None
        self.last_put_source_bytes_read = 0
        fd = os.open(f['path'], os.O_RDONLY | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            C.require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                      and before.st_nlink == 1 and before.st_size == f['bytes'],
                      'UPLOAD_INPUT_IDENTITY', 'The whole-file upload source identity changed.')
            with os.fdopen(fd, 'rb', closefd=False) as opened:
                admitted = hashlib.sha256()
                while True:
                    block = opened.read(1 << 20)
                    if not block:
                        break
                    admitted.update(block)
                stable = os.fstat(fd)
                identity = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
                C.require(admitted.hexdigest() == f['sha256']
                          and all(getattr(before, k) == getattr(stable, k) for k in identity),
                          'UPLOAD_OPEN_FILE_IDENTITY', 'The already-open whole source changed before HTTP dispatch.')
                opened.seek(0)
                reader = _CountedReader(opened, f['bytes'])
                headers = {'Content-Type':'application/octet-stream',
                           'Content-Length':str(f['bytes']),
                           'Content-Range':'bytes 0-%d/%d' % (f['bytes'] - 1, f['bytes']),
                           'User-Agent':'HeptaRuntime-PrivateDataset-UploadRepair/0.1.0'}
                request = urllib.request.Request(url, data=reader, method='PUT', headers=headers)
                # Fresh anonymous opener: no API bearer, cookie handler or redirect follow-up.
                opener = urllib.request.build_opener(NoRedirect())
                try:
                    with opener.open(request, timeout=self.timeout) as response:
                        body = self._capture(response)
                        C.require(response.status in (200, 201), 'BLOB_PUT_ACK_UNKNOWN',
                                  'A complete 200 or 201 is required; no range query or retry follows.')
                except urllib.error.HTTPError as exc:
                    try:
                        self._capture(exc)
                    finally:
                        exc.close()
                    raise RemoteError('BLOB_PUT_HTTP_ERROR', 'The original whole PUT was rejected.',
                                      status=exc.code, ambiguous=True) from None
                except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
                    raise RemoteError('BLOB_PUT_UNKNOWN', 'The original whole PUT did not yield a complete response.',
                                      ambiguous=True) from None
                finally:
                    self.last_put_source_bytes_read = reader.count
                C.require(reader.count == f['bytes'] and reader.sha.hexdigest() == f['sha256'],
                          'UPLOAD_READBACK_IDENTITY', 'The consumed complete body differs from the frozen source.')
            after = os.fstat(fd)
            fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
            C.require(all(getattr(before, k) == getattr(after, k) for k in fields),
                      'UPLOAD_INPUT_CHANGED', 'The source changed during the upload; the remote effect is unknown.')
            ack = dict(http_status=self.last_put_status, response_bytes=len(body),
                response_sha256=P.digest(body), response_complete=True,
                response_declared_length=self.last_put_declared_length,
                response_framing=self.last_put_framing,
                response_eof_observed=self.last_put_eof_observed,
                response_transfer_encoding_count=self.last_put_transfer_encoding_count,
                body_bytes_read=self.last_put_source_bytes_read,
                body_sha256=reader.sha.hexdigest(), bytes_sent_expected=f['bytes'],
                original_blob_response_sha256=P.digest(raw), api_authorization_sent=False,
                redirects=0, automatic_retries=0)
            self._tokens.append({'token':token})
            self._put_completed += 1
            return ack
        finally:
            os.close(fd)
