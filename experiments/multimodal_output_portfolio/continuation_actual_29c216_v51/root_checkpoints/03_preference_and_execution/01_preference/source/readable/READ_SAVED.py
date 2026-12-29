"""Optional saved-byte checker. No strict evaluator/model/native import."""
import argparse
from pathlib import Path
import os
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'source'))
import pc_contract as C
import pc_io as io

class WorkExpired(BaseException):
    pass

def main():
    entry = time.monotonic(); deadline = entry + 300; closing = False
    def expired(*_):
        nonlocal closing, deadline
        if closing:
            os._exit(124)
        closing = True; deadline = min(entry + 360, time.monotonic() + 60)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, deadline - time.monotonic()))
        raise WorkExpired('Saved-byte work deadline')
    def guard():
        if time.monotonic() >= deadline:
            expired()
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, 300)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (240, 300))
    p = argparse.ArgumentParser()
    for k in ('source-sha', 'input', 'input-sha', 'output'):
        p.add_argument('--' + k, required=True)
    a = p.parse_args(); output = Path(a.output); result = None; error = None
    try:
        io.need(str(ROOT) == C.SOURCE and a.output == C.ROOT + '/saved_readback_once_v1'
            and not output.exists() and output.parent.resolve(strict=True) == output.parent, 'New saved-only namespace')
        output.mkdir(mode=0o700); io.sync(output.parent, guard)
        before = io.source(ROOT, a.source_sha, guard)
        raw = io.read(Path(a.input), 65536, guard)
        io.need(io.pin(raw)['sha256'] == io.sha(a.input_sha), 'Actual saved input binding')
        io.write(output / 'INPUT.original.json', raw, 65536, guard); binding = io.parse(raw)
        io.need(set(binding) == {'schema', 'archive', 'receipt', 'normal'} and
                binding['schema'] == C.PROFILE + '.saved-input', 'All actual descriptors; null refused')
        originals = {}
        refs = [('receipt', binding['receipt'])] + [('normal_' + k, binding['normal'][k]) for k in ('request', 'start', 'status', 'logs')]
        for name, desc in refs:
            body = io.read(Path(desc['path']), 65536, guard)
            io.need(io.pin(body) == {k: desc[k] for k in ('bytes', 'sha256')}, 'Whole actual original: ' + name)
            originals[name] = body; io.write(output / (name + '.original.json'), body, 65536, guard)
        sys.path.insert(0, str(ROOT / 'dependencies/history_admission'))
        import attribution_admission as A
        req, start, status, logs = (A.unwrap(originals['normal_' + k]) for k in ('request', 'start', 'status', 'logs'))
        receipt = io.parse(originals['receipt']); job = start['job']; jid = job['id']
        io.need(receipt['schema'] == C.PROFILE + '.receipt' and receipt['passed'] is True
            and receipt['source_manifest_sha256'] == a.source_sha and receipt['error'] is None
            and receipt['preservation_errors'] == [] and receipt['new_strict_evaluator_calls'] == receipt['completed_evaluations'] == 2
            and receipt['old_corner_evaluations_repeated'] == 0 and receipt['exact_rational_consumer_calls'] == 1
            and receipt['adoption_authorized'] is False, 'Successful actual receipt required first')
        args = req['args']; opts = dict(zip(args[5::2], args[6::2]))
        io.need(len(args) == 17 and len(opts) == 6 and args[:5] == ['-I', '-B', '-S', '-u', C.SOURCE + '/ENTRY.py']
            and opts['--source-sha'] == a.source_sha and opts['--output'] == C.OUTPUT
            and opts['--binding-sha'] == receipt['binding_sha256'] and opts['--review-sha'] == receipt['root_review_sha256']
            and req == C.normal(a.source_sha, opts['--binding'], opts['--binding-sha'], opts['--review'], opts['--review-sha']),
            'Exact original normal and source/request relation')
        io.need(jid == status['job_id'] == logs['job_id'] and all(job[k] == req[k] for k in ('host', 'executable', 'args', 'cwd', 'idempotency_key'))
            and start['audit_recorded'] is True and start['launch']['ok'] is True and job['launch_state'] == 'launched'
            and job['launch_error'] is None and job['env_keys'] == [], 'One actual successful launch')
        io.need(status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
            and all(status[k] is True for k in ('audit_recorded', 'output_complete', 'output_durable', 'terminal_publication_confirmed'))
            and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled'))
            and logs['audit_recorded'] is True, 'Unknown/failed/running does not admit a result')
        for kind in ('stdout', 'stderr'):
            row = logs[kind]; body = bytes.fromhex(row['bytes_hex'])
            io.need(len(body) == row['size'] == row['next_offset'] and row['offset'] == 0 and row['eof'] is True
                and status['log_bytes'][kind] == {'seen': len(body), 'stored': len(body)}
                and status['log_synced'][kind] is True and status['log_truncated'][kind] is False
                and status['log_errors'][kind] is None, 'Full original normal streams')
            if 'text' in row:
                io.need(body.decode('utf8') == row['text'], 'Stream text and raw bytes agree')
            io.need(body == (originals['receipt'] if kind == 'stdout' else b''), 'Exact receipt stdout and full stderr')
        path = Path(binding['archive']['path']); ap, _, stable = io.scan(path, C.ARCHIVE_CAP, guard)
        io.need(ap == {k: binding['archive'][k] for k in ('bytes', 'sha256')} ==
                {k: receipt['archive'][k] for k in ('bytes', 'sha256')} and receipt['archive']['full_readback'] is True, 'Whole ZIP SHA/EOF')
        pins = {}; small = {}; small_bytes = 0
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            io.need(len(infos) == receipt['archive']['members'] <= C.MAX_RUN_FILES and len({x.filename for x in infos}) == len(infos)
                and sum(x.file_size for x in infos) <= 656 << 20, 'Full finite archive set')
            for info in infos:
                guard(); io.relative(info.filename)
                io.need(not info.is_dir() and not stat.S_ISLNK((info.external_attr >> 16) & 0xffff)
                    and info.file_size <= C.SOURCE_CAP, 'Complete bounded non-link file')
                with z.open(info) as f:
                    body = f.read(info.file_size + 1)
                    io.need(len(body) == info.file_size and f.read(1) == b'', 'Every member CRC/EOF')
                pins[info.filename] = io.pin(body)
                if '/records/' not in info.filename:
                    small_bytes += len(body)
                    io.need(small_bytes <= C.META_TOTAL, 'Complete saved metadata cache bound')
                    small[info.filename] = body
            for i in range(2):
                prefix = 'cut%d/' % i; index = io.parse(small[prefix + 'RECORD_INDEX.json'])
                rows = index['completed']
                io.need(rows == index['attempts'] and len(rows) == 136 and sum(r['bytes'] for r in rows) == index['attempted_bytes'] <= C.RECORD_TOTAL,
                        'Two independent complete record budgets')
                for seq, row in enumerate(rows):
                    guard(); name = prefix + 'records/%03d.original' % seq
                    io.need(row['sequence'] == seq and row['file'] == name and row['bytes'] <= C.RECORD_CAP
                        and pins[name] == {k: row[k] for k in ('bytes', 'sha256')}, 'All original record order and bytes')
                    if row['label'].endswith('.return'):
                        v = io.parse(z.read(name)); prev = rows[seq - 1]
                        io.need(seq > 0 and prev['label'] == row['label'][:-7] + '.request'
                            and v['request_ack'] == dict(sequence=seq - 1, bytes=prev['bytes'], sha256=prev['sha256'], durable=True)
                            and v['complete_primitive_trace']['pending'] is None, 'Every complete request/return ACK')
                io.need(rows[0]['label'] == 'input.original.json' and rows[-1]['label'] == 'result'
                    and z.read(rows[0]['file']) == small[prefix + 'INPUT.original.json']
                    and z.read(rows[-1]['file']) == small[prefix + 'RESULT.original.json'], 'Exact input and complete result join')
        io.need(io.token(path.lstat()) == stable and small['SOURCE_BEFORE.json'] == small['SOURCE_AFTER.json'] == io.encode(before),
                'Stable archive and same complete source before/after')
        src = io.unpack(small['SOURCE_ORIGINALS.zip'], C.SOURCE_CAP, 129, C.SOURCE_CAP, guard)
        io.need({k: io.pin(v) for k, v in src.items()} == before['files'] and pins['RESULT.json'] == receipt['result'], 'All source originals and result identity')
        io.need(io.pin(small['BINDING.original.json'])['sha256'] == receipt['binding_sha256']
            and io.pin(small['REVIEW.original.json'])['sha256'] == receipt['root_review_sha256'], 'Actual original binding/review digest')
        from pc_admission import admit
        admit(a.source_sha, small['BINDING.original.json'], small['REVIEW.original.json'])
        from pc_consumer import consume
        old = {n: small['HISTORICAL_' + n + '.original.json'] for n in C.CORNERS}
        new = {n: small['cut%d/RESULT.original.json' % i] for i, n in enumerate(C.CUTS)}
        inp = {n: small['cut%d/INPUT.original.json' % i] for i, n in enumerate(C.CUTS)}
        maps = {n: io.parse(small['cut%d/DERIVATION.json' % i]) for i, n in enumerate(C.CUTS)}
        algebra = consume(old, new, inp, small['BASELINE_LITERAL5.original.json'], small['TRIAL_LITERAL5.original.json'], maps)
        io.need(io.encode(algebra) == small['EXACT_RATIONAL_CONSUMER.json'] and io.parse(small['RESULT.json'])['analysis'] == algebra,
                'Exact rational saved-algebra check, no strict evaluator replay')
        proc = io.parse(small['PROCESS.json'])
        io.need(proc['error'] is None and proc['closing_errors'] == [] and proc['work_expired'] is False
            and proc['new_strict_evaluator_calls'] == proc['completed_evaluations'] == 2, 'Original process completion')
        pages = []
        names = sorted(pins)
        for i, first in enumerate(range(0, len(names), 100)):
            name = 'MEMBERS_%03d.json' % i
            pages.append({'name': name, **io.write(output / name, io.encode({n: pins[n] for n in names[first:first + 100]}), 65536, guard)})
        io.need(io.source(ROOT, a.source_sha, guard) == before, 'Reader source unchanged')
        result = {'source_manifest_sha256': a.source_sha, 'actual_job_id': jid, 'archive': ap, 'members': len(pins),
            'member_pages': pages, 'original_records': [136, 136], 'full_CRC_EOF_SHA': True,
            'new_strict_evaluations': 0, 'exact_rational_recheck_calls': 1, 'adoption_authorized': False}
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096], 'traceback': traceback.format_exc()[-8192:]}
    finally:
        if not closing:
            closing = True; deadline = min(entry + 360, time.monotonic() + 60)
            signal.setitimer(signal.ITIMER_REAL, max(0.000001, deadline - time.monotonic()))
        guard(); final = {'schema': C.PROFILE + '.saved-readback', 'passed': result is not None and error is None, 'result': result, 'error': error}
        if output.is_dir():
            io.write(output / 'RESULT.json', io.encode(final), 65536, guard)
        guard(); sys.stdout.buffer.write(io.encode(final)); sys.stdout.buffer.flush()
        guard(); os._exit(0 if final['passed'] else 1)

if __name__ == '__main__':
    main()
