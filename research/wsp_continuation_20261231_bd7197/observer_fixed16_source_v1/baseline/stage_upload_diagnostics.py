"""Bounded local upload-error observation; no provider, retry or recovery authority.

Exception text, URL, request/response bodies, headers and traceback are never
read or serialized. This separate artifact never changes the phase-v1 history.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

SCHEMA = 'hepta-colab-private-upload-error-v1'
MAX_NODES, MAX_EDGES, MAX_DEPTH, MAX_ARGS = 8, 24, 4, 4
MAX_BYTES = 32768
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_.]{0,127}\Z')
UUID = re.compile(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def sha(body):
    return hashlib.sha256(body).hexdigest()


def exception_type(exc):
    cls = type(exc)
    def clean(value):
        return value if type(value) is str and IDENTIFIER.fullmatch(value) else 'REDACTED'
    return {'module': clean(type.__getattribute__(cls, '__module__')),
            'class': clean(type.__getattribute__(cls, '__name__'))}


def instance_dict(value):
    try:
        observed = object.__getattribute__(value, '__dict__')
    except BaseException:
        return {}
    return observed if type(observed) is dict else {}


def numeric_fields(exc):
    result = {}
    if isinstance(exc, OSError):
        value = OSError.errno.__get__(exc, type(exc))
        if type(value) is int and -(1 << 31) <= value < (1 << 31):
            result['errno'] = value
    # Only the adapter annotates an actual observed HTTP status. No response
    # object, headers, request, URL, or exception arguments are serialized.
    value = instance_dict(exc).get('hepta_http_status')
    if type(value) is int and 100 <= value <= 599:
        result['http_status'] = value
    return result


def exception_graph(exc):
    if not isinstance(exc, BaseException):
        raise ValueError('upload_diagnostic_exception_required')
    objects, depths, positions = [exc], [0], {id(exc): 0}
    nodes, edges, truncated = [], [], False
    at = 0
    while at < len(objects):
        current, depth = objects[at], depths[at]
        suppressed = BaseException.__suppress_context__.__get__(current, type(current))
        nodes.append({'index': at, **exception_type(current), **numeric_fields(current),
                      'suppress_context': bool(suppressed)})
        links = []
        for name in ('__cause__', '__context__'):
            target = vars(BaseException)[name].__get__(current, type(current))
            if isinstance(target, BaseException):
                links.append((name.strip('_'), target))
        reason = instance_dict(current).get('reason')
        if isinstance(reason, BaseException):
            links.append(('reason', reason))
        args = BaseException.args.__get__(current, type(current))
        if type(args) is tuple:
            if len(args) > MAX_ARGS:
                truncated = True
            for index, value in enumerate(args[:MAX_ARGS]):
                if isinstance(value, BaseException):
                    links.append(('exception_arg_' + str(index), value))
        for relation, target in links:
            if len(edges) >= MAX_EDGES:
                truncated = True
                continue
            index = positions.get(id(target))
            if index is None:
                if depth >= MAX_DEPTH or len(objects) >= MAX_NODES:
                    truncated = True
                    continue
                index = len(objects)
                positions[id(target)] = index
                objects.append(target)
                depths.append(depth + 1)
            edges.append({'from': at, 'relation': relation, 'to': index})
        at += 1
    return {'nodes': nodes, 'edges': edges, 'truncated': truncated,
            'scope': 'typed_exception_links_only', 'exception_text_retained': False,
            'traceback_retained': False, 'request_or_response_data_retained': False}


def _record(recorder, payload, exc, *, offset, size, marker):
    journal = recorder.journal
    binding = journal.binding
    identity = {key: payload[key] for key in ('job_id','endpoint','kernel_id','session_id')}
    if (binding['identity'] != identity or binding['payload_sha256'] != payload['payload_sha256']
            or binding['code_sha256'] != payload['code_sha256']
            or binding['capture_policy'] != payload['phase_capture']
            or binding['private_contract_sha256'] != sha(canonical(payload['private_inputs']))):
        raise ValueError('upload_diagnostic_binding_mismatch')
    job_id = identity['job_id']
    if type(job_id) is not str or not UUID.fullmatch(job_id):
        raise ValueError('upload_diagnostic_job_id')
    archive = payload['private_inputs']['archive']
    if (type(offset) is not int or type(size) is not int or not 0 <= offset < archive['bytes']
            or not 0 < size <= (1 << 20) or offset + size > archive['bytes']
            or marker is not None and (type(marker) is not int or marker == 0 or marker < -1)):
        raise ValueError('upload_diagnostic_chunk_extent')
    root = Path(journal.root)
    if not root.is_absolute() or '..' in root.parts:
        raise ValueError('upload_diagnostic_state_path')
    for parent in (root, *root.parents):
        if parent.is_symlink():
            raise ValueError('upload_diagnostic_state_symlink')
    observed = root.stat()
    if (not stat.S_ISDIR(observed.st_mode) or observed.st_uid != os.geteuid()
            or observed.st_mode & 0o077):
        raise ValueError('upload_diagnostic_state_permissions')
    record = {'schema': SCHEMA, 'binding': binding,
              'diagnostic_source_sha256': sha(Path(__file__).read_bytes()),
              'operation': 'archive_put', 'method': 'PUT',
              'archive': {'bytes': archive['bytes'], 'sha256': archive['sha256']},
              'chunk': {'offset': offset, 'bytes': size, 'marker': marker},
              'network_timeouts_seconds': {'connect': 10, 'read': 30},
              'observed_wall_ns': time.time_ns(), 'observed_monotonic_ns': time.monotonic_ns(),
              'error': exception_graph(exc), 'remote_effect_outcome': 'unknown',
              'retry_authorized': False, 'scientific_dispatch_authorized': False}
    body = canonical(record) + b'\n'
    if len(body) > MAX_BYTES:
        raise ValueError('upload_diagnostic_size')
    target = root / (job_id + '.private-upload-error-v1.json')
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb', buffering=0) as stream:
        view = memoryview(body)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError('upload_diagnostic_short_write')
            view = view[count:]
        os.fsync(stream.fileno())
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        observed = os.fstat(stream.fileno())
        if (not stat.S_ISREG(observed.st_mode) or observed.st_nlink != 1
                or observed.st_size != len(body) or stream.read(MAX_BYTES + 1) != body):
            raise OSError('upload_diagnostic_readback')
    return {'retained': True, 'bytes': len(body), 'sha256': sha(body)}


def observe_upload_failure(recorder, payload, exc, *, offset, size, marker):
    """Best-effort metadata only: even its own failure never replaces the error."""
    try:
        return _record(recorder, payload, exc, offset=offset, size=size, marker=marker)
    except BaseException:
        return {'retained': False}
