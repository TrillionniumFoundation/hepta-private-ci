"""One fixed evaluation of thirty sealed candidates using the original operator.

The original container also carries reference weights. Only X.npy and gate.npy
are opened. Task.__init__, Task.reference, and reference-normalized score are
deliberately not invoked. Candidate construction is outside this process.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback
import zipfile


def digest(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(path, pin):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin['bytes']:
        raise ValueError('input file identity')
    raw = path.read_bytes()
    if digest(raw) != {k: pin[k] for k in ('bytes', 'sha256')}:
        raise ValueError('input complete byte hash')
    return raw


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return digest(raw)


def main():
    before = time.monotonic()
    protocol_path, protocol_sha, input_path, output_path = sys.argv[1:]
    raw = Path(protocol_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocol_sha:
        raise ValueError('protocol identity')
    p = json.loads(raw)
    if p['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY':
        raise ValueError('unfrozen evaluation')
    inputs = json.loads(checked(input_path, p['input_config']))
    if set(inputs) != {'candidate_root', 'public_root', 'hidden_root'}:
        raise ValueError('three fixed roots')
    out = Path(output_path); out.mkdir(parents=True, exist_ok=False)
    denied = {'socket.connect', 'socket.bind', 'socket.getaddrinfo', 'subprocess.Popen',
              'os.system', 'os.posix_spawn', 'os.fork', 'pty.spawn'}
    def audit(event, args):
        if event in denied:
            raise RuntimeError('NO_NETWORK_OR_SPAWN:' + event)
    sys.addaudithook(audit)
    counts = {name: dict(attempted=0, completed=0) for name in
              ('hidden', 'source_outputs', 'candidate_outputs', 'relative_error')}
    result = dict(schema='hepta-webench-independent-hidden-evaluation-v1', status='FAILED',
        protocol_sha256=protocol_sha, cases=[], operation_counts=counts,
        candidate_edit_calls=0, gradient_calls=0, optimizer_calls=0,
        reference_tensor_reads=0, private_generator_json_reads=0,
        reference_constructor_calls=0, reference_normalized_score=None,
        formal_blind_agent_benchmark_claimed=False, automatic_retry=False,
        candidate_selection_after_hidden=False, hidden_members_opened=[])
    journal = (out / 'PREFIX.jsonl').open('xb')
    def record(event, **fields):
        body = (json.dumps(dict(event=event, **fields), sort_keys=True, allow_nan=False) + '\n').encode()
        journal.write(body); journal.flush(); os.fsync(journal.fileno())
    def budget():
        usage = resource.getrusage(resource.RUSAGE_SELF)
        if usage.ru_utime + usage.ru_stime > 110 or time.monotonic() - before > 130:
            raise TimeoutError('bounded evaluation prefix')
    def operation(kind, case, arm, fn):
        budget(); counts[kind]['attempted'] += 1
        record('OPERATION_ATTEMPT', kind=kind, case=case, arm=arm)
        answer = fn()
        counts[kind]['completed'] += 1
        record('OPERATION_COMPLETE', kind=kind, case=case, arm=arm)
        return answer
    try:
        for name, pin in p['source_files'].items():
            checked(Path(protocol_path).parent / name, pin)
        import numpy as np
        import family as F
        if np.__version__ != p['numpy_version'] or sys.version.split()[0] != p['python_version']:
            raise ValueError('frozen local numeric version')
        if not sys.dont_write_bytecode or len(os.sched_getaffinity(0)) != 1:
            raise ValueError('single CPU and no-bytecode invocation')
        if any(os.environ.get(k) != '1' for k in p['threadpool_variables']):
            raise ValueError('single-thread environment')
        from numpy._core import _multiarray_umath
        result['runtime'] = dict(python=sys.version, numpy=np.__version__,
            python_executable=digest(Path(sys.executable).read_bytes()),
            numpy_extension=digest(Path(_multiarray_umath.__file__).read_bytes()),
            affinity=sorted(os.sched_getaffinity(0)),
            pools={k: os.environ[k] for k in p['threadpool_variables']})
        root = Path(inputs['candidate_root'])
        seal = json.loads(checked(root / 'CANDIDATES_SEALED.json', p['candidate_seal']))
        checked(root / 'RESULT.json', p['candidate_result'])
        if (seal['primary_method'] != p['primary_method'] or seal['selection_uses_hidden_data']
                or seal['hidden_test_reads_before_seal'] != 0 or seal['reference_answer_reads'] != 0):
            raise ValueError('pre-hidden candidate seal')
        if [c['case'] for c in seal['cases']] != p['cases']:
            raise ValueError('all five cases in frozen order')
        # Authenticate all thirty candidate files before the first hidden member is opened.
        for c in seal['cases']:
            if sorted(c['candidates']) != p['arms']:
                raise ValueError('six fixed candidate arms')
            for arm in p['arms']:
                pin = c['candidates'][arm]
                if pin['file'] != c['case'] + '_' + arm + '.npz':
                    raise ValueError('candidate member name')
                checked(root / pin['file'], pin)
        record('ALL_30_CANDIDATES_AUTHENTICATED', candidate_seal=p['candidate_seal'])
        for c in seal['cases']:
            budget(); name = c['case']
            row = dict(case=name, candidates={}, status='STARTED')
            result['cases'].append(row)
            public_raw = checked(Path(inputs['public_root']) / (name + '.npz'), p['public_inputs'][name])
            with np.load(io.BytesIO(public_raw), allow_pickle=False) as z:
                w = {k: z[k] for k in z.files}
            if set(w) != set(F.NET_KEYS) | {'rank', 'gate'}:
                raise ValueError('original public tensors')
            if int(w['rank'][0]) != 12:
                raise ValueError('original rank')
            net = {k: w[k] for k in F.NET_KEYS}
            hidden_raw = checked(Path(inputs['hidden_root']) / (name + '.npz'), p['hidden_inputs'][name])
            decoded = {}
            with zipfile.ZipFile(io.BytesIO(hidden_raw)) as z:
                names = z.namelist()
                if (len(names) != len(set(names))
                        or set(names) != {'X.npy', 'gate.npy', 'mu.npy', 'Sigma.npy', 'U.npy', 'V.npy', 'b.npy'}):
                    raise ValueError('original hidden container membership')
                for member in ('X.npy', 'gate.npy'):
                    info = z.getinfo(member)
                    if info.file_size > 400000 or info.flag_bits & 1:
                        raise ValueError('bounded selected hidden member')
                    body = z.read(member)  # ZipFile checks this member's original CRC.
                    result['hidden_members_opened'].append(dict(case=name, member=member, **digest(body)))
                    decoded[member] = np.load(io.BytesIO(body), allow_pickle=False)
            x, hidden_gate = decoded['X.npy'], decoded['gate.npy']
            if x.shape != (4096, 12) or x.dtype != np.float64 or not np.isfinite(x).all() or np.max(np.abs(x)) > F.LIMIT:
                raise ValueError('original hidden input shape/type/finite domain')
            if (hidden_gate.shape != (1,) or hidden_gate.dtype != np.float64
                    or hidden_gate.tobytes() != w['gate'].tobytes()):
                raise ValueError('public and hidden original gate words')
            row['gate'] = float(hidden_gate[0])
            row['public_input'] = p['public_inputs'][name]
            row['hidden_container'] = p['hidden_inputs'][name]
            row['input_shape'] = list(x.shape)
            x.flags.writeable = False
            for array in w.values(): array.flags.writeable = False
            h = operation('hidden', name, None, lambda: F.hidden(net, x))
            y = operation('source_outputs', name, None, lambda: F.outputs_from_hidden(net, h))
            if h.shape != (4096, 48) or y.shape != (4096, 96) or not np.isfinite(h).all() or not np.isfinite(y).all():
                raise ArithmeticError('original forward shape/finiteness')
            h.flags.writeable = False; y.flags.writeable = False
            row['hidden_words_sha256'] = hashlib.sha256(h.tobytes()).hexdigest()
            row['source_output_words_sha256'] = hashlib.sha256(y.tobytes()).hexdigest()
            row['source_output_shape'] = list(y.shape)
            for arm in p['arms']:
                pin = c['candidates'][arm]
                candidate_raw = checked(root / pin['file'], pin)
                with np.load(io.BytesIO(candidate_raw), allow_pickle=False) as z:
                    candidate = {k: z[k] for k in z.files}
                if set(candidate) != {'U', 'V', 'b'}:
                    raise ValueError('candidate tensor names')
                for k, shape in [('U', (96, 12)), ('V', (12, 48)), ('b', (96,))]:
                    a = candidate[k]
                    if (a.shape != shape or a.dtype != np.float64 or not np.isfinite(a).all()
                            or np.max(np.abs(a)) > F.LIMIT
                            or hashlib.sha256(a.tobytes()).hexdigest() != pin['raw_tensor_sha256'][k]):
                        raise ValueError('original format gate and sealed candidate words')
                    a.flags.writeable = False
                with np.errstate(all='ignore'):
                    yp = operation('candidate_outputs', name, arm, lambda: F.outputs_from_hidden(net, h, candidate))
                    error = operation('relative_error', name, arm, lambda: F.relative_error(yp, y))
                finite = bool(np.isfinite(error))
                metrics = dict(valid=True, success=bool(finite and error <= row['gate']),
                    gate=row['gate'], error=float(error) if finite else None,
                    error_over_gate=float(error / row['gate']) if finite else None,
                    error_f64_little_endian_hex=struct.pack('<d', error).hex(),
                    test_inputs=4096, rank_budget=12, score=None, reference_error=None,
                    reference_normalized_fields_omitted=True,
                    candidate_file={k: pin[k] for k in ('file', 'bytes', 'sha256')},
                    output_shape=list(yp.shape), output_dtype=str(yp.dtype),
                    output_all_finite=bool(np.isfinite(yp).all()),
                    output_words_sha256=hashlib.sha256(yp.tobytes()).hexdigest(),
                    inferred_population_error_before_hidden=pin['population_error_under_recovered_moments'])
                if yp.shape != (4096, 96):
                    raise ArithmeticError('candidate output shape')
                row['candidates'][arm] = metrics
                write(out / (name + '_' + arm + '.json'), metrics)
                record('CANDIDATE_GRADED', case=name, arm=arm, success=metrics['success'], error=metrics['error'])
            row['status'] = 'SIX_SEALED_CANDIDATES_EVALUATED'
            write(out / (name + '.json'), row)
            checked(Path(inputs['hidden_root']) / (name + '.npz'), p['hidden_inputs'][name])
            checked(Path(inputs['public_root']) / (name + '.npz'), p['public_inputs'][name])
            print(json.dumps(dict(case=name, complete=True, candidates=6)), flush=True)
        for c in seal['cases']:
            for pin in c['candidates'].values(): checked(root / pin['file'], pin)
        checked(root / 'CANDIDATES_SEALED.json', p['candidate_seal'])
        expected = {'hidden': 5, 'source_outputs': 5, 'candidate_outputs': 30, 'relative_error': 30}
        if any(counts[k] != dict(attempted=n, completed=n) for k, n in expected.items()):
            raise ValueError('fixed evaluation operation counts')
        if len(result['hidden_members_opened']) != 10:
            raise ValueError('exactly X and gate for five cases')
        result['pass_counts'] = {a: sum(r['candidates'][a]['success'] for r in result['cases']) for a in p['arms']}
        result['status'] = 'COMPLETE'
        result['all_original_and_candidate_files_unchanged'] = True
    except BaseException as error:
        result['error'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        record('FAILED', error_type=type(error).__name__, message=str(error))
    finally:
        journal.flush(); os.fsync(journal.fileno()); journal.close()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result['self_cpu_cumulative_seconds'] = usage.ru_utime + usage.ru_stime
    result['body_wall_seconds'] = time.monotonic() - before
    result['maximum_rss_bytes'] = usage.ru_maxrss * 1024
    result['unmeasured_tail'] = 'result write and process exit; owner and external wait4 additionally required'
    pin = write(out / 'RESULT.json', result)
    print(json.dumps(dict(status=result['status'], result=pin, counts=counts)), flush=True)
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    os.umask(0o077)
    raise SystemExit(main())
