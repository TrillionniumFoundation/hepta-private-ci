"""One frozen public byte range; no retry, installation, model or private input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import sys
import time
import urllib.parse
import urllib.request
import urllib.error

PLAN_SHA256 = 'c2f20052f2dd3c47b513028b8c450b279249b0e8364bd8562a8070de946823aa'
PLAN_BYTES = 50619
MAX_SEGMENT = 4194304


def need(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Duplicate metadata key')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite metadata')))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


class WorkExpired(Exception):
    pass


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.work_deadline = self.started + 90
        self.close_deadline = None
        signal.signal(signal.SIGALRM, self.expire)
        signal.signal(signal.SIGXCPU, self.expire)
        signal.setitimer(signal.ITIMER_REAL, 90)
        resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
        resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (5 << 20, 5 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

    def hard_exit(self, *unused):
        os._exit(124)

    def close(self):
        if self.close_deadline is None:
            self.close_deadline = min(self.started + 100, time.monotonic() + 10)
        signal.signal(signal.SIGALRM, self.hard_exit)
        signal.signal(signal.SIGXCPU, self.hard_exit)
        remaining = self.close_deadline - time.monotonic()
        if remaining <= 0:
            self.hard_exit()
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def expire(self, *unused):
        self.close()
        raise WorkExpired('Original absolute worker work deadline')

    def work(self):
        if self.close_deadline is not None or time.monotonic() >= self.work_deadline:
            self.expire()

    def guard(self):
        if self.close_deadline is not None:
            if time.monotonic() >= self.close_deadline:
                self.hard_exit()
        else:
            self.work()


def path(value, exists=False):
    p = Path(value)
    need(p.is_absolute() and str(p) == value and '..' not in p.parts,
         'Canonical absolute path')
    for q in (p, *p.parents):
        need(not q.is_symlink(), 'No source or output symlink')
    if exists:
        need(p.exists(), 'Declared original exists')
    return p


def whole(p, cap, check):
    check()
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'Bounded single-link regular file')
        parts = []
        total = 0
        while True:
            check()
            piece = os.read(fd, min(65536, cap - total + 1))
            if not piece:
                break
            total += len(piece)
            need(total <= cap, 'Whole file cap')
            parts.append(piece)
        token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(total == before.st_size and token(before) == token(os.fstat(fd))
             == token(p.lstat()), 'Stable whole file and EOF')
        return b''.join(parts)
    finally:
        os.close(fd)


def syncdir(p, check):
    check()
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check()


def write(p, raw, check):
    need(len(raw) <= 1 << 20, 'Small complete metadata')
    check()
    with p.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    syncdir(p.parent, check)
    need(whole(p, 1 << 20, check) == raw, 'Metadata durable whole readback')
    return {'path': str(p), **pin(raw)}


def public_url(url):
    p = urllib.parse.urlsplit(url)
    exact = {'github.com', 'files.pythonhosted.org', 'download-r2.pytorch.org',
             'download.pytorch.org'}
    suffix = ('githubusercontent.com', 'huggingface.co', 'hf.co', 'amazonaws.com')
    need(p.scheme == 'https' and p.hostname and p.username is None and p.password is None
         and p.port in (None, 443) and not p.fragment
         and (p.hostname in exact or any(p.hostname == s or p.hostname.endswith('.' + s)
                                         for s in suffix)), 'Fixed public HTTPS redirect boundary')
    return p


class Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, budget, expected_range):
        self.budget = budget
        self.expected_range = expected_range
        self.rows = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.budget.work()
        need(len(self.rows) < 5, 'At most five redirects, no retry')
        p = public_url(newurl)
        self.rows.append({'status': int(code), 'scheme': p.scheme,
                          'host': p.hostname, 'path': p.path})
        answer = super().redirect_request(req, fp, code, msg, headers, newurl)
        need(answer is not None and answer.get_header('Range') == self.expected_range,
             'Every redirect preserves the exact Range request')
        return answer


def error_value(exc):
    return {'type': type(exc).__name__, 'message': str(exc).split('?')[0][:400]}


def response_metadata(response, redirects):
    parsed = public_url(response.geturl())
    names = ('Content-Range', 'Content-Length', 'Content-Encoding',
             'ETag', 'Last-Modified', 'Accept-Ranges')
    return {'status': response.getcode(),
            'headers': {name: response.headers.get_all(name, []) for name in names},
            'final_location': {'scheme': parsed.scheme, 'host': parsed.hostname,
                               'path': parsed.path},
            'redirects': list(redirects.rows)}


def single_header(meta, name):
    values = meta['headers'][name]
    need(len(values) <= 1, 'No ambiguous duplicate response header: ' + name)
    return None if not values else values[0].strip()


def admit_headers(meta, segment):
    status_code = meta['status']
    content_range = single_header(meta, 'Content-Range')
    length = single_header(meta, 'Content-Length')
    encoding = single_header(meta, 'Content-Encoding')
    need(encoding in (None, '', 'identity'), 'Response bytes are not content decoded')
    if length is not None:
        need(re.fullmatch(r'[0-9]+', length) is not None
             and int(length) == segment['bytes'], 'Exact segment Content-Length')
    if status_code == 206:
        expected = 'bytes %d-%d/%d' % (segment['start'],
            segment['end_exclusive'] - 1, segment['total_bytes'])
        need(content_range == expected, 'Exact Content-Range and whole object length')
    else:
        need(status_code == 200 and segment['start'] == 0
             and segment['end_exclusive'] == segment['total_bytes']
             and content_range is None, '200 accepted only for a whole small object')


def load_inputs(args, budget):
    need(sys.version_info >= (3, 10), 'Python >= 3.10 standard library')
    source = path(str(Path(__file__).absolute()), True)
    original_source = whole(source, 262144, budget.work)
    need(re.fullmatch(r'[0-9a-f]{64}', args.source_sha256) is not None
         and pin(original_source)['sha256'] == args.source_sha256,
         'Explicit exact worker source identity')
    plan_path = path(args.plan, True)
    plan_raw = whole(plan_path, PLAN_BYTES, budget.work)
    need(pin(plan_raw) == {'bytes': PLAN_BYTES, 'sha256': PLAN_SHA256},
         'Frozen exact public byte plan')
    plan = parse(plan_raw)
    need(plan['schema'] == 'ndu.exact-public-wheel-range-plan.v3'
         and len(plan['segments']) == 75 and len(plan['objects']) == 44,
         'Fixed plan shape')
    need(0 <= args.segment_id < 75, 'One declared segment')
    segment = plan['segments'][args.segment_id]
    need(type(segment['segment_id']) is int and segment['segment_id'] == args.segment_id
         and all(type(segment[key]) is int for key in
                 ('start', 'end_exclusive', 'bytes', 'total_bytes'))
         and 0 <= segment['start'] < segment['end_exclusive'] <= segment['total_bytes']
         and segment['end_exclusive'] - segment['start'] == segment['bytes']
         and 1 <= segment['bytes'] <= MAX_SEGMENT
         and segment['output_name'] == 'segment_%04d.bin' % args.segment_id,
         'Exact finite range and output name')
    objects = [row for row in plan['objects'] if row['object_id'] == segment['object_id']]
    need(len(objects) == 1 and objects[0]['url'] == segment['url']
         and objects[0]['bytes'] == segment['total_bytes']
         and args.segment_id in objects[0]['segments'], 'Object-to-segment binding')
    public_url(segment['url'])
    output = path(args.output)
    need(output.parent.is_dir() and not output.exists(), 'Create-only independent output')
    output.mkdir(mode=0o700)
    syncdir(output.parent, budget.work)
    return source, original_source, plan_path, plan_raw, segment, objects[0], output


def main():
    budget = Budget()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--segment-id', required=True, type=int)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    source, source_raw, plan_path, plan_raw, segment, obj, output = load_inputs(args, budget)
    request = {'schema': 'ndu.exact-range-request.v3', 'segment': segment,
               'object_whole_pin': {'bytes': obj['bytes'], 'sha256': obj['sha256']},
               'worker_source': {'path': str(source), **pin(source_raw)},
               'fixed_plan': {'path': str(plan_path), **pin(plan_raw)},
               'python': {'executable': sys.executable,
                          'resolved': str(Path(sys.executable).resolve()),
                          'version': platform.python_version()},
               'limits': parse(plan_raw)['limits'],
               'private_inputs': 0, 'model_calls': 0, 'install_commands': 0}
    request_pin = write(output / 'REQUEST.json', canonical(request), budget.work)
    range_header = 'bytes=%d-%d' % (segment['start'], segment['end_exclusive'] - 1)
    redirects = Redirects(budget, range_header)
    response = None
    body = None
    response_info = None
    response_pin = None
    body_path = output / segment['output_name']
    observed = 0
    returned = 0
    pending = b''
    eof = False
    initial_requests = 0
    errors = []
    body_pin = None
    source_after = None
    plan_after = None
    try:
        budget.work()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), redirects)
        http_request = urllib.request.Request(segment['url'],
            headers={'Range': range_header, 'Accept-Encoding': 'identity',
                     'User-Agent': 'ndu-exact-range-v3'}, method='GET')
        initial_requests = 1
        try:
            response = opener.open(http_request,
                timeout=min(20.0, max(0.001, budget.work_deadline - time.monotonic())))
        except urllib.error.HTTPError as exc:
            response_info = response_metadata(exc, redirects)
            response_pin = write(output / 'RESPONSE.json', canonical(response_info), budget.guard)
            exc.close()
            raise
        response_info = response_metadata(response, redirects)
        response_pin = write(output / 'RESPONSE.json', canonical(response_info), budget.work)
        admit_headers(response_info, segment)
        body = body_path.open('xb', buffering=0)
        while True:
            budget.work()
            remaining = segment['bytes'] + 1 - observed
            need(remaining > 0, 'At most one retained overrun detection byte')
            piece = response.read1(min(65536, remaining))
            if not piece:
                eof = True
                break
            returned += len(piece)
            pending = piece
            view = memoryview(piece)
            while view:
                budget.work()
                count = body.write(view)
                need(type(count) is int and count > 0, 'Positive complete local write')
                observed += count
                view = view[count:]
                pending = bytes(view)
            need(observed <= segment['bytes'], 'Response body exceeds declared exact range')
        need(observed == segment['bytes'] and eof, 'Exact response body and EOF')
    except BaseException as exc:
        errors.append({'phase': 'request_or_body', **error_value(exc)})
    finally:
        budget.close()
        if body is not None:
            try:
                budget.guard()
                while pending:
                    budget.guard()
                    count = body.write(pending)
                    need(type(count) is int and count > 0, 'Closing retained read prefix')
                    observed += count
                    pending = pending[count:]
                body.flush()
                os.fsync(body.fileno())
                body.close()
                syncdir(output, budget.guard)
                raw = whole(body_path, MAX_SEGMENT + 1, budget.guard)
                need(len(raw) == observed == returned, 'Every returned body byte retained')
                body_pin = {'path': str(body_path), **pin(raw)}
            except BaseException as exc:
                errors.append({'phase': 'body_preservation', **error_value(exc)})
        if response is not None:
            try:
                budget.guard()
                response.close()
            except BaseException as exc:
                errors.append({'phase': 'response_close', **error_value(exc)})
        try:
            source_after_raw = whole(source, 262144, budget.guard)
            plan_after_raw = whole(plan_path, PLAN_BYTES, budget.guard)
            source_after, plan_after = pin(source_after_raw), pin(plan_after_raw)
            need(source_after_raw == source_raw and plan_after_raw == plan_raw,
                 'Source and plan unchanged after network attempt')
        except BaseException as exc:
            errors.append({'phase': 'source_after', **error_value(exc)})
        budget.guard()
        usage = resource.getrusage(resource.RUSAGE_SELF)
        passed = (not errors and eof and body_pin is not None
                  and body_pin['bytes'] == segment['bytes'] and initial_requests == 1)
        result = {'schema': 'ndu.exact-range-result.v3', 'passed': passed,
                  'scope': 'one_public_byte_segment_only',
                  'segment_id': segment['segment_id'], 'segment': segment,
                  'request': request_pin, 'response': response_pin, 'body': body_pin,
                  'observed_body_bytes': observed, 'response_eof': eof,
                  'returned_body_bytes': returned, 'pending_unwritten_bytes': len(pending),
                  'http_initial_requests': initial_requests,
                  'http_redirects': redirects.rows,
                  'http_total_requests': initial_requests + len(redirects.rows),
                  'request_counter_scope': 'opener invocations plus redirect requests',
                  'http_error_response_body_read': False,
                  'retry_count': 0, 'errors': errors,
                  'source_before': pin(source_raw), 'source_after': source_after,
                  'plan_before': pin(plan_raw), 'plan_after': plan_after,
                  'whole_object_verified': False,
                  'elapsed_seconds_at_result': time.monotonic() - budget.started,
                  'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
                  'max_rss_kib': usage.ru_maxrss, 'model_calls': 0, 'install_commands': 0,
                  'old_cache_reads': 0, 'private_input_reads': 0}
        result_pin = write(output / 'RESULT.json', canonical(result), budget.guard)
        receipt = {'schema': 'ndu.exact-range-receipt.v3', 'passed': passed,
                   'request': request_pin, 'response': response_pin,
                   'body': body_pin, 'result': result_pin,
                   'absolute_work_seconds': 90, 'absolute_total_seconds': 100,
                   'elapsed_seconds': time.monotonic() - budget.started}
        receipt_pin = write(output / 'RECEIPT.json', canonical(receipt), budget.guard)
        budget.guard()
        sys.stdout.write(json.dumps({'passed': passed, 'receipt': receipt_pin},
                                    sort_keys=True, allow_nan=False) + '\n')
        sys.stdout.flush()
        budget.guard()
        os._exit(0 if passed else 1)


if __name__ == '__main__':
    main()

