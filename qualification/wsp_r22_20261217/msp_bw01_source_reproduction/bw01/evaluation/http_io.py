"""Exact bounded HTTPS helper functions reused from the recorded calibration intake."""
from pathlib import Path

import hashlib

import json

import os

import re

import resource

import signal

import ssl

import sys

import time

import traceback

import urllib.parse

import urllib.request

HOSTS = {'huggingface.co', 'cas-bridge.xethub.hf.co', 'cdn-lfs.huggingface.co',
         'cdn-lfs-us-1.huggingface.co', 'cdn-lfs-eu-1.huggingface.co',
         'us.aws.cdn.hf.co', 'eu.aws.cdn.hf.co'}

def sha(b): return hashlib.sha256(b).hexdigest()

def save(name, b):
    with (ROOT / name).open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    fd = os.open((ROOT / name).parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path': name, 'bytes': len(b), 'sha256': sha(b)}

def jsave(name, obj):
    return save(name, (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n').encode())

def permitted(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'https' or u.hostname not in HOSTS or u.port not in (None, 443) or u.username is not None or u.password is not None:
        raise ValueError('URL is not on the fixed public HTTPS metadata/artifact host set')

def public_url(url):
    u = urllib.parse.urlsplit(url)
    return {'origin_and_path': urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, '', '')),
            'query_sha256': sha(u.query.encode()) if u.query else None}

class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, record): self.record, self.count = record, 0
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.count += 1
        if self.count > 3: raise ValueError('redirect limit')
        permitted(newurl)
        self.record['redirects'].append({'status': code, 'from': public_url(req.full_url), 'to': public_url(newurl)})
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def get(url, name, cap, exact_size=None, identity=None):
    if len(FETCHES) >= 3: raise RuntimeError('logical HTTP budget exhausted')
    permitted(url)
    rec = {'url': url, 'cap': cap, 'redirects': []}; FETCHES.append(rec)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(rec),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    begin = time.monotonic()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Hepta-WSP-R22-BW01-intake/1'}, method='GET')
        with opener.open(req, timeout=15) as response:
            permitted(response.url)
            rec['status'] = response.status
            rec['final_url'] = public_url(response.url)
            rec['headers'] = {k: response.headers.get(k) for k in ('Content-Type', 'Content-Length', 'ETag', 'X-Repo-Commit')}
            length = response.headers.get('Content-Length')
            if length is not None and int(length) > cap: raise ValueError('declared body exceeds cap')
            body = response.read(cap + 1)
            if len(body) > cap or exact_size is not None and len(body) != exact_size: raise ValueError('body extent mismatch')
        if identity is not None:
            if identity.get('lfs'):
                match = sha(body) == identity['lfs']['oid']
                algorithm = 'sha256-lfs-object'
            else:
                match = hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == identity['oid']
                algorithm = 'sha1-git-blob'
            if not match: raise ValueError('pinned object identity mismatch')
            rec['upstream_identity_verified'] = algorithm
        rec['artifact'] = save(name, body)
        return body
    except BaseException as error:
        rec['exception_type'] = type(error).__name__
        rec['message'] = str(error)
        raise
    finally: rec['wall_seconds'] = time.monotonic() - begin

ROOT = None
FETCHES = []
