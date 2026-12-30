"""Separate producer/saved invocations for the finite arithmetic subproblem.

This executable is not the fresh model/VJP profile. Its result never admits a
physical trajectory, opaque context, H lifecycle, or full machine gradient.
"""
import os
import signal
import time

START = time.monotonic()


def early_deadline(*_):
    os._exit(124)


signal.signal(signal.SIGALRM, early_deadline)
signal.signal(signal.SIGXCPU, early_deadline)
signal.setitimer(signal.ITIMER_REAL, 120.0)

import argparse
import contextlib
import hashlib
import importlib
import json
from pathlib import Path
import resource
import stat
import sys
import traceback

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-share-gradient-arithmetic-29c21622-v1')
SOURCE = ROOT / 'source_package'


def bootstrap(manifest):
    if Path(__file__).absolute() != SOURCE / 'HOST_RUN.py' or os.getcwd() != str(ROOT):
        raise ValueError('Fixed new desktop root and source entry')
    available = os.sched_getaffinity(0)
    if not available:
        raise ValueError('An available CPU is required')
    os.sched_setaffinity(0, {min(available)})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    for name, limits in {'CPU': (90, 120), 'AS': (1 << 30, 1 << 30),
                          'FSIZE': (128 << 20, 128 << 20), 'NOFILE': (64, 64), 'CORE': (0, 0)}.items():
        kind = getattr(resource, 'RLIMIT_' + name); old = resource.getrlimit(kind)
        if any(x != resource.RLIM_INFINITY and x < y for x, y in zip(old, limits)):
            raise ValueError('Insufficient inherited bound: ' + name)
        resource.setrlimit(kind, limits)
    def raw(path, cap):
        for parent in path.parents:
            if not stat.S_ISDIR(os.lstat(parent).st_mode):
                raise ValueError('Real bootstrap ancestry')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            a = os.fstat(fd)
            if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or a.st_size > cap:
                raise ValueError('Bounded bootstrap source')
            result = bytearray()
            while True:
                part = os.read(fd, min(65536, cap + 1 - len(result)))
                if not part:
                    break
                result.extend(part)
                if len(result) > cap:
                    raise ValueError('Bootstrap source cap')
            b = os.fstat(fd); c = os.lstat(path)
            fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mode, s.st_nlink, s.st_mtime_ns, s.st_ctime_ns)
            if fields(a) != fields(b) or fields(b) != fields(c) or len(result) != a.st_size:
                raise ValueError('Stable complete bootstrap source')
            return bytes(result)
        finally:
            os.close(fd)
    body = raw(SOURCE / 'SOURCE_MANIFEST.json', 128 << 10)
    if hashlib.sha256(body).hexdigest() != manifest:
        raise ValueError('Exact source manifest before any project import')
    mf = json.loads(body)
    for rel in ('HOST_RUN.py', 'controls/dg_host_contract.py', 'controls/dg_host_io.py', 'controls/dg_host_budget.py'):
        data = raw(SOURCE / rel, 256 << 10)
        if mf['files'][rel] != {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}:
            raise ValueError('Bootstrap control source changed: ' + rel)
    sys.path.insert(0, str(SOURCE / 'controls'))


class Log:
    def __init__(self, path, cap):
        self.path, self.cap, self.used = path, cap, 0
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.closed = False

    def write(self, text):
        raw = text.encode('utf-8', 'backslashreplace')
        if self.used + len(raw) > self.cap:
            raise ValueError('Finite complete function log cap')
        view = memoryview(raw)
        while view:
            n = os.write(self.fd, view)
            if n <= 0:
                raise ValueError('Log write progress')
            self.used += n; view = view[n:]
        return len(text)

    def flush(self):
        if not self.closed:
            os.fsync(self.fd)

    def close(self):
        if not self.closed:
            self.flush(); os.close(self.fd); self.closed = True


def saved_inputs(inp, mf, C, I, budget):
    requested = inp['producer_files']
    I.need(type(requested) is dict and set(requested) == {'archive', 'report', 'receipt'},
           'All three complete producer artifacts')
    names = {'archive': 'ORIGINALS.zip', 'report': 'ARCHIVE_REPORT.json', 'receipt': 'RECEIPT.json'}
    originals = {}
    for key, name in names.items():
        desc = requested[key]; path = C.OUTPUTS['producer'] / name
        I.need(type(desc) is dict and set(desc) == {'path', 'bytes', 'sha256'} and desc['path'] == str(path),
               'Fixed producer original path')
        raw, _ = I.read(path, C.ARCHIVE_CAP if key == 'archive' else 128 << 10, budget.check)
        I.need(I.pin(raw) == {k: desc[k] for k in ('bytes', 'sha256')}, 'Full producer original pin')
        originals[key] = raw
    files = I.unpack(originals['archive'], C, budget.check)
    required = {'REQUEST.json', 'NORMAL_REQUEST.json', 'ROOT_REVIEW.json', 'SOURCE_BEFORE.json',
        'SOURCE_AFTER.json', 'RESOURCE_BEFORE.json', 'RESOURCE_AFTER.json', 'PROCESS.json', 'STATE.json',
        'ALGEBRA_INPUT.json', 'ALGEBRA_RESULT.json', 'FUNCTION_RESULT.json',
        'function.stdout.txt', 'function.stderr.txt', 'OUTPUT_MANIFEST.json'}
    I.need(set(files) == required, 'Only a complete successful producer archive, never a failed prefix')
    report, receipt = I.parse(originals['report']), I.parse(originals['receipt'])
    state, process = I.parse(files['STATE.json']), I.parse(files['PROCESS.json'])
    req, normal = I.parse(files['REQUEST.json']), I.parse(files['NORMAL_REQUEST.json'])
    before, after = I.parse(files['SOURCE_BEFORE.json']), I.parse(files['SOURCE_AFTER.json'])
    I.need(report['schema'] == C.PROFILE + '.archive-report'
           and report['archive'] == I.pin(originals['archive'])
           and report['members'] == {name: I.pin(body) for name, body in files.items()}
           and report['complete_CRC_SHA_EOF'] is True, 'Complete original archive report')
    I.need(receipt['schema'] == C.PROFILE + '.receipt' and receipt['role'] == 'producer'
           and receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors'] == []
           and receipt['archive'] == report['archive'] and receipt['report'] == I.pin(originals['report'])
           and receipt['state'] == I.pin(files['STATE.json']), 'Producer durable receipt joins every original')
    I.need(state['passed'] is True and state['error'] is None and state['preservation_errors'] == []
           and state['function_started'] is True and state['function_completed'] is True
           and state['source_unchanged'] is True and state['role'] == 'producer'
           and process['function_invocations'] == 1 and process['error'] is None,
           'Successful recorded producer process and complete close')
    I.need(req['role'] == 'producer' and req['source_manifest'] == mf and req['producer_files'] is None
           and normal == C.normal('producer', mf, files['REQUEST.json'].decode('ascii'))
           and before == after and before['manifest']['sha256'] == mf,
           'Exact recorded normal, request and complete source-before/after')
    I.need(I.pin(files['ALGEBRA_INPUT.json']) == {k: inp['algebra_input'][k] for k in ('bytes', 'sha256')}
           and req['algebra_input'] == inp['algebra_input'], 'Both invocations bind the complete same arithmetic input')
    return files, originals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--role', choices=('producer', 'saved'), required=True)
    parser.add_argument('--source-manifest', required=True)
    args = parser.parse_args()
    if len(args.source_manifest) != 64 or any(x not in '0123456789abcdef' for x in args.source_manifest):
        raise ValueError('A fixed complete manifest digest is required')
    bootstrap(args.source_manifest)
    import dg_host_contract as C
    import dg_host_io as I
    from dg_host_budget import Budget, lower_limits
    budget = Budget(START); resources = lower_limits()
    output = C.OUTPUTS[args.role]
    I.parents(output); output.mkdir(mode=0o700); I.sync(output.parent)
    error = None; preservation = []; completed = False; unchanged = False
    before = None; function_summary = None; logs = []; imports = []; role = args.role
    def write(name, body):
        I.need(I.member_name(name) and len(body) <= C.FILE_CAP, 'Bounded output name and bytes')
        path = output / name
        if path.parent != output and not path.parent.exists():
            I.need(path.parent.parent == output, 'Only one registered output subdirectory')
            path.parent.mkdir(mode=0o700); I.sync(output)
        return I.put(path, body, budget.check)
    try:
        request_raw = sys.stdin.buffer.read((64 << 10) + 1)
        I.need(0 < len(request_raw) <= 64 << 10, 'Small complete stdin request')
        write('REQUEST.json', request_raw)
        inp = I.parse(request_raw)
        I.need(type(inp) is dict and set(inp) == {'schema', 'profile', 'key', 'role', 'source_manifest',
            'mathematical_forward_parent', 'algebra_input', 'root_review', 'producer_files',
            'fresh_model_actual', 'root_actual_admission'}, 'Complete separate arithmetic input schema')
        I.need(inp['schema'] == C.PROFILE + '.input' and inp['profile'] == C.PROFILE and inp['key'] == C.KEY
               and inp['role'] == role and inp['source_manifest'] == args.source_manifest
               and inp['mathematical_forward_parent'] == C.MATH_PARENT
               and inp['fresh_model_actual'] is None and inp['root_actual_admission'] is None,
               'Exact new task, source and scope; no fabricated physical actual')
        write('NORMAL_REQUEST.json', I.encoded(C.normal(role, args.source_manifest, request_raw.decode('ascii'))))
        desc = inp['root_review']; path = C.INPUTS / ('ROOT_' + role.upper() + '_REVIEW.json')
        I.need(type(desc) is dict and set(desc) == {'path', 'bytes', 'sha256'} and desc['path'] == str(path),
               'Fixed independently filled root review')
        review_raw, _ = I.read(path, 64 << 10, budget.check)
        I.need(I.pin(review_raw) == {k: desc[k] for k in ('bytes', 'sha256')}, 'Complete review original')
        write('ROOT_REVIEW.json', review_raw); review = I.parse(review_raw)
        I.need(type(review) is dict and set(review) == {'schema', 'profile', 'role', 'source_manifest',
               'algebra_input', 'producer_archive', 'flags', 'scope', 'actual'}, 'Complete review fields')
        I.need(review['schema'] == C.PROFILE + '.root-review' and review['profile'] == C.PROFILE
               and review['role'] == role and review['source_manifest'] == args.source_manifest
               and review['algebra_input'] == inp['algebra_input']
               and set(review['flags']) == set(C.ROOT_FLAGS) and all(x is True for x in review['flags'].values())
               and review['scope'] == 'arithmetic-only-not-physical-admission' and review['actual'] is None,
               'Actual root approval for only this finite arithmetic input')
        desc = inp['algebra_input']
        I.need(type(desc) is dict and set(desc) == {'path', 'bytes', 'sha256'}
               and desc['path'] == str(C.INPUTS / 'ALGEBRA_INPUT.json'), 'Fixed complete arithmetic input path')
        before = I.source_snapshot(SOURCE, args.source_manifest, C, budget.check)
        write('SOURCE_BEFORE.json', I.encoded(before)); write('RESOURCE_BEFORE.json', I.encoded(resources))
        stdout = Log(output / 'function.stdout.txt', C.LOG_CAP); logs.append(stdout)
        stderr = Log(output / 'function.stderr.txt', C.LOG_CAP); logs.append(stderr)
        sys.path.insert(0, str(SOURCE / 'source'))
        old_modules = set(sys.modules)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            if role == 'producer':
                I.need(inp['producer_files'] is None and review['producer_archive'] is None,
                       'A producer request cannot inherit another actual')
                input_raw, _ = I.read(C.INPUTS / 'ALGEBRA_INPUT.json', C.FILE_CAP, budget.check)
                I.need(I.pin(input_raw) == {k: desc[k] for k in ('bytes', 'sha256')}, 'Whole arithmetic input SHA/EOF')
                write('ALGEBRA_INPUT.json', input_raw)
                W = importlib.import_module('dg_wire'); A = importlib.import_module('dg_algebra')
                values = W.decode(input_raw)
                I.need(values['graph']['origin'].get('forward_source_manifest_sha256') == C.MATH_PARENT,
                       'Formal arithmetic task binds the declared mathematical ROOT-forward parent')
                budget.begin_function(); result = A.calculate(values); budget.end_function()
                result_raw = W.encode(result); result_pin = write('ALGEBRA_RESULT.json', result_raw)
                function_summary = {'schema': C.PROFILE + '.producer-summary', 'complete': True,
                    'input': I.pin(input_raw), 'result': result_pin, 'counts': result['counts'],
                    'physical_source_or_live_context_admitted': False, 'actual': None}
                del values, result, result_raw
            else:
                I.need(review['producer_archive'] == inp['producer_files']['archive'], 'Review binds exact producer archive')
                parent, external = saved_inputs(inp, args.source_manifest, C, I, budget)
                for name, raw in parent.items():
                    write('producer/' + name, raw)
                write('producer/ARCHIVE_REPORT.json', external['report'])
                write('producer/RECEIPT.json', external['receipt'])
                S = importlib.import_module('dgr_physics_source')
                source_parts = [I.read(SOURCE / name, C.SOURCE_FILE_CAP, budget.check)[0] for name in
                    ('provenance/qvi_batch.py', 'source/dg_physics_jvp.py',
                     'provenance/dg_physics_jvp.before_scale_fix.original.py')]
                source_relations = S.verify(*source_parts)
                write('PHYSICS_SOURCE_RELATIONS.json', I.encoded(source_relations))
                R = importlib.import_module('dgr_main')
                I.need(I.parse(parent['ALGEBRA_INPUT.json'])['graph']['origin'].get('forward_source_manifest_sha256')
                       == C.MATH_PARENT, 'Independent exact mathematical-parent input join')
                budget.begin_function()
                function_summary = R.verify(parent['ALGEBRA_INPUT.json'], parent['ALGEBRA_RESULT.json'])
                budget.end_function()
                I.need(function_summary.get('algebra_relations_passed') is True
                       and function_summary.get('producer_imports') == 0 and function_summary.get('root_searches') == 0,
                       'Independent complete saved algebra checks')
                del parent, external
            imports = sorted(n for n in set(sys.modules) - old_modules if n.startswith(('dg_', 'dgr_')))
            if role == 'saved':
                I.need(all(n.startswith('dgr_') for n in imports), 'No producer imports in independent reader process')
            for name in imports:
                file = Path(sys.modules[name].__file__).absolute()
                I.need(file.parent == SOURCE / 'source' and file.name == name + '.py'
                       and ('source/' + file.name) in before['files'], 'Only exact prechecked mathematical modules')
            write('FUNCTION_RESULT.json', I.encoded(function_summary))
            completed = True
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
        if logs:
            try:
                text = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
                logs[-1].write(text[:24000])
            except BaseException as close_exc:
                preservation.append('error-log:' + repr(close_exc)[:1000])
    finally:
        budget.close()
        for log in logs:
            try:
                log.close(); I.sync(output)
                raw, _ = I.read(log.path, C.LOG_CAP, budget.check)
                I.need(len(raw) == log.used, 'Complete closed original function log')
            except BaseException as exc:
                preservation.append('log-close:' + repr(exc)[:1000])
        try:
            after = I.source_snapshot(SOURCE, args.source_manifest, C, budget.check)
            write('SOURCE_AFTER.json', I.encoded(after)); unchanged = before == after
            I.need(unchanged, 'Complete source word and token identity unchanged')
        except BaseException as exc:
            preservation.append('source-after:' + repr(exc)[:1000])
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
            write('RESOURCE_AFTER.json', I.encoded({'elapsed_seconds': time.monotonic() - START,
                'user_seconds': usage.ru_utime, 'system_seconds': usage.ru_stime,
                'maxrss_platform_units': usage.ru_maxrss, 'affinity': sorted(os.sched_getaffinity(0)),
                'nice': os.nice(0), 'rlimits': {n: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + n)))
                    for n in ('CPU', 'AS', 'FSIZE', 'NOFILE', 'CORE')}}))
            write('PROCESS.json', I.encoded({'schema': C.PROFILE + '.process', 'role': role,
                'function_invocations': int(budget.function_started), 'function_completed': completed,
                'mathematical_imports': imports, 'error': error,
                'elapsed_seconds': time.monotonic() - START, 'H_lifecycle_admitted_here': False}))
        except BaseException as exc:
            preservation.append('process-prefix:' + repr(exc)[:1000])
    passed = completed and unchanged and error is None and not preservation
    state = {'schema': C.PROFILE + '.state', 'role': role, 'passed': passed,
        'function_started': budget.function_started, 'function_completed': completed,
        'source_unchanged': unchanged, 'error': error, 'preservation_errors': list(preservation),
        'physical_actual_or_opaque_context_admitted': False, 'full_machine_gradient_admitted': False,
        'H_lifecycle_admitted_here': False, 'root_actual_admission': None}
    state_pin = None; report_pin = None; report = None
    try:
        state_pin = write('STATE.json', I.encoded(state))
        report = I.archive(output, C, budget.check)
        report_pin = write('ARCHIVE_REPORT.json', I.encoded(report))
    except BaseException as exc:
        preservation.append('archive-close:' + repr(exc)[:1000]); passed = False
    receipt = {'schema': C.PROFILE + '.receipt', 'role': role, 'passed': passed,
        'error': error, 'preservation_errors': preservation, 'state': state_pin,
        'archive': None if report is None else report['archive'], 'report': report_pin,
        'actual_source_or_live_VJP_admitted': False, 'root_actual_admission': None}
    try:
        write('RECEIPT.json', I.encoded(receipt))
    except BaseException as exc:
        receipt['passed'] = False; receipt['preservation_errors'].append('receipt-close:' + repr(exc)[:1000])
    sys.stdout.write(I.encoded(receipt).decode('ascii')); sys.stdout.flush()
    return 0 if receipt['passed'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
