"""Post-hoc proper scores from pinned saved words; no model or target imports."""
import hashlib
import json
import math
import os
import resource
import signal
import stat
import struct
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
READ_CAP, WRITE_CAP = 1 << 20, 120 << 10
EVENT = 'wsp0b80-pocket72-saved-proper-scores-once-v1'
SOURCE_EVENT = 'wsp0b80-pocket72-parent-child-cpu-v1'
MAPPING = 'ACT=0 when original parent_correct is true; ESCALATE=1 otherwise'
ARMS = ('parent', 'child')


def need(value, message):
    if not value:
        raise ValueError(message)


def unique(raw):
    def pairs(values):
        out = {}
        for k, v in values:
            need(k not in out, 'duplicate JSON key')
            out[k] = v
        return out
    def finite(value):
        v = float(value)
        need(math.isfinite(v), 'finite JSON number')
        return v
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite,
                      parse_constant=lambda _: need(False, 'nonfinite JSON literal'))


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


class Reader:
    def __init__(self):
        self.calls = self.bytes = 0

    def read(self, ref):
        need(type(ref['bytes']) is int and 0 <= ref['bytes'] <= READ_CAP, 'input extent')
        need(os.path.isabs(ref['path']), 'absolute input path')
        n = ref['bytes']
        need(self.bytes + n + 1 <= READ_CAP, 'read budget precharge including one-byte probe')
        fd = os.open(ref['path'], os.O_RDONLY | os.O_NOFOLLOW)
        self.calls += 1
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_size == n, 'regular exact input')
            pieces, left = [], n + 1
            while left:
                part = os.read(fd, left)
                self.bytes += len(part)
                if not part:
                    break
                pieces.append(part)
                left -= len(part)
            raw = b''.join(pieces)
            after = os.fstat(fd)
            need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                 == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                 'stable same-fd input')
            need(len(raw) == n and hashlib.sha256(raw).hexdigest() == ref['sha256'], 'input full-byte pin')
            return raw
        finally:
            os.close(fd)


class Writer:
    def __init__(self, path):
        os.mkdir(path, 0o700)
        self.root, self.bytes, self.files = path, 0, []

    def put(self, name, raw):
        need(name in ('ONCE.lock', 'START.json', 'RESULT.private.json', 'END.json', 'FAILURE.json'), 'output role')
        need(self.bytes + len(raw) <= WRITE_CAP, 'whole output byte cap before write')
        self.bytes += len(raw)
        fd = os.open(os.path.join(self.root, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                size = os.write(fd, view)
                need(size > 0, 'write progress')
                view = view[size:]
            os.fsync(fd)
        finally:
            os.close(fd)
        pin = dict(name=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.files.append(pin)
        return pin

    def sync(self):
        for p in (self.root, ROOT):
            fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def words(raw, size):
    need(len(raw) == 4 * size, 'F32 exact extent')
    v = struct.unpack('<' + 'f' * size, raw)
    need(all(math.isfinite(x) for x in v), 'finite saved F32 words')
    return v


def probabilities_and_scores(logits, target, binary):
    need(type(target) is int and 0 <= target < len(logits), 'fixed target range')
    peak = max(logits)
    exps = tuple(math.exp(z - peak) for z in logits)
    total = math.fsum(exps)
    probs = tuple(x / total for x in exps)
    nll = (peak - logits[target]) + math.log(total)
    brier = ((probs[1] - target) ** 2 if binary else
             math.fsum((p - int(i == target)) ** 2 for i, p in enumerate(probs)))
    need(math.isfinite(nll) and math.isfinite(brier), 'finite stable scores')
    return probs, dict(NLL=nll, Brier=brier)


def norms(values):
    return dict(L1=math.fsum(abs(x) for x in values),
                L2=math.sqrt(math.fsum(x*x for x in values)), Linf=max(map(abs, values)))


def delta_norms(left, right):
    need(len(left) == len(right), 'paired vector width')
    return norms(tuple(b-a for a, b in zip(left, right)))


def group_summary(rows):
    out = dict(rows=len(rows), metrics={}, changes={})
    for metric in ('NLL', 'Brier'):
        delta = [r['child_minus_parent'][metric] for r in rows]
        out['metrics'][metric] = dict(parent_mean=math.fsum(r['parent'][metric] for r in rows)/len(rows),
            child_mean=math.fsum(r['child'][metric] for r in rows)/len(rows),
            paired_mean_child_minus_parent=math.fsum(delta)/len(rows),
            paired_min=min(delta), paired_max=max(delta),
            lower=sum(x < 0 for x in delta), equal=sum(x == 0 for x in delta), higher=sum(x > 0 for x in delta))
    for channel in ('logits', 'stable_probabilities'):
        out['changes'][channel] = {k: math.fsum(r['change_norms'][channel][k] for r in rows)/len(rows)
                                    for k in ('L1', 'L2', 'Linf')}
        out['changes'][channel]['pooled_L2'] = math.sqrt(math.fsum(r['change_norms'][channel]['L2']**2 for r in rows))
        out['changes'][channel]['max_Linf'] = max(r['change_norms'][channel]['Linf'] for r in rows)
    return out


def main(expected):
    began, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (WRITE_CAP, WRITE_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('four-second internal alarm')))
    signal.alarm(4)
    reader = Reader()
    ppath = os.path.join(ROOT, 'PROTOCOL_FROZEN.json')
    psize = os.stat(ppath, follow_symlinks=False).st_size
    protocol = unique(reader.read(dict(path=ppath, bytes=psize, sha256=expected)))
    need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_REVIEWED_ONCE', 'fixed event freeze')
    need(protocol['source']['path'] == os.path.join(ROOT, 'run_once.py'), 'this reviewed source path')
    reader.read(protocol['source'])
    output = os.path.join(ROOT, 'output_once')
    writer = Writer(output)
    writer.put('ONCE.lock', (EVENT + '\n').encode())
    read_paths = {p['path'] for p in protocol['inputs'].values()}
    read_paths.update(p['path'] for p in protocol['selected_words'])
    output_paths = {os.path.join(output, n) for n in ('START.json', 'RESULT.private.json', 'END.json', 'FAILURE.json')}
    denied = []
    def hook(event, args):
        bad = False
        if event == 'open':
            path, mode, flags = args
            write = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            bad = type(path) is not str or (path not in output_paths if write else path not in read_paths | {output, ROOT})
        elif event == 'import' or event.startswith(('socket.', 'subprocess.')) or event in ('os.system', 'os.fork', 'os.posix_spawn', 'os.exec'):
            bad = True
        if bad:
            denied.append(event)
            raise PermissionError('closed saved-output diagnostic: ' + event)
    sys.addaudithook(hook)
    progress = dict(selected_files_read=0, rows_completed=0, score_evaluations=0)
    try:
        writer.put('START.json', encoded(dict(event=EVENT, protocol_sha256=expected, python=sys.version,
            limits=protocol['resources'], before_source_input_metrics=True)))
        science = unique(reader.read(protocol['inputs']['science_result']))
        labels = unique(reader.read(protocol['inputs']['labels']))
        original = unique(reader.read(protocol['inputs']['original_event_result']))
        need(science['event'] == original['event'] == SOURCE_EVENT and science['science_completed'] is True
             and science['failure'] is None and original['passed'] is True and original['failure'] is None
             and original['science_report_sha256'] == protocol['inputs']['science_result']['sha256'], 'completed original event')
        need(science['ledger']['raw_outputs_sealed'] is True and science['result']['raw_seal']['full_model_returns'] == 144,
             'original complete 144-forward raw seal')
        need(labels['schema'] == 'original72-frozen-labels-v1' and labels['mapping'] == MAPPING
             and labels['labels_recomputed_from_new_parent'] is False, 'original independent labels')
        need(labels['original_index_sha256'] == protocol['label_identity']['original_index_sha256']
             and labels['capture_manifest_sha256'] == protocol['label_identity']['capture_manifest_sha256'], 'original label source identity')
        label_rows = labels['rows']
        need([r['index'] for r in label_rows] == list(range(72)), 'all fixed labels in original order')
        expected_axis = []
        for arm in ARMS:
            records = science['result']['arms'][arm]['capture']['records']
            need([r['index'] for r in records] == list(range(72)), 'original arm row axis')
            for i in range(72):
                for channel in (('price_logits', 'raw_price_probs') if i < 32 else ('action_logits',)):
                    expected_axis.append((arm, i, channel, records[i]['artifacts'][channel]))
        need(len(expected_axis) == len(protocol['selected_words']) == 208, 'exact selected word-file count')
        saved = {}
        for (arm, i, channel, pin), ref in zip(expected_axis, protocol['selected_words']):
            need((ref['arm'], ref['index'], ref['channel']) == (arm, i, channel)
                 and ref['name'] == pin['name'] == f'{arm}_{i:03d}_{channel}.f32le.bin'
                 and (ref['bytes'], ref['sha256']) == (pin['bytes'], pin['sha256']), 'raw artifact complete pin binding')
            saved[arm, i, channel] = reader.read(ref)
            progress['selected_files_read'] += 1
        need(sum(map(len, saved.values())) == 4224, 'only selected small outputs')
        rows = []
        for i, label in enumerate(label_rows):
            need(time.monotonic()-began < 4, 'row wall gate')
            binary = i >= 32
            need(label['role'] == ('ACT' if binary else 'PRICE') and type(label['parent_correct']) is bool,
                 'original fixed role and parent correctness type')
            target = int(not label['parent_correct']) if binary else label['target_class']
            channel, width = ('action_logits', 2) if binary else ('price_logits', 7)
            row = dict(index=i, group='ACT40' if binary else 'PRICE32', fixed_target=target)
            z, p, raw_torch = {}, {}, {}
            for arm in ARMS:
                z[arm] = words(saved[arm, i, channel], width)
                p[arm], row[arm] = probabilities_and_scores(z[arm], target, binary)
                progress['score_evaluations'] += 1
                recorded = science['result']['quality']['rows'][i]['arms'][arm]['raw_ACT_top1' if binary else 'raw_PRICE_top1']
                need(max(range(width), key=z[arm].__getitem__) == recorded, 'saved selected top1 identity')
                if not binary:
                    raw_torch[arm] = words(saved[arm, i, 'raw_price_probs'], 7)
                    need(all(0 <= x <= 1 for x in raw_torch[arm]), 'raw Torch probability domain without renormalization')
            row['child_minus_parent'] = {k: row['child'][k]-row['parent'][k] for k in ('NLL', 'Brier')}
            row['change_norms'] = dict(logits=delta_norms(z['parent'], z['child']),
                stable_probabilities=delta_norms(p['parent'], p['child']))
            if not binary:
                row['raw_torch_PRICE_probability_diagnostic'] = {
                    'child_minus_parent_norms': delta_norms(raw_torch['parent'], raw_torch['child']),
                    'arms': {arm: dict(stable_vs_raw_norms=delta_norms(p[arm], raw_torch[arm]),
                        raw_sum_minus_one=math.fsum(raw_torch[arm])-1) for arm in ARMS}}
            rows.append(row)
            progress['rows_completed'] += 1
        need(progress == dict(selected_files_read=208, rows_completed=72, score_evaluations=144), 'complete diagnostic axis')
        need(sum(label_rows[i]['parent_correct'] for i in range(32, 72)) == 20, 'original ACT20/20 labels')
        result = dict(schema='hepta-pocket72-posthoc-proper-scores-v1', event=EVENT, complete=True,
            original_science_result=protocol['inputs']['science_result'], original_labels=protocol['inputs']['labels'],
            metrics=protocol['metrics'], groups={g: group_summary([r for r in rows if r['group'] == g]) for g in ('PRICE32', 'ACT40')},
            rows=rows, work=progress, input_reads=dict(calls=reader.calls, bytes=reader.bytes),
            posthoc_previously_exposed_diagnostic=True, original_primary_conclusions_changed=False,
            V3_or_runtime_gate_or_PnL_or_NDU=False, new_forward=0, optimization=0, fitting=0,
            CPU_before_RESULT=time.process_time()-cpu, wall_before_RESULT=time.monotonic()-began)
        pin = writer.put('RESULT.private.json', encoded(result))
        writer.put('END.json', encoded(dict(event=EVENT, complete=True, result=pin, work=progress,
            input_reads=dict(calls=reader.calls, bytes=reader.bytes), denied_events=denied,
            output_bytes_before_END=writer.bytes, CPU_after_RESULT_fsync=time.process_time()-cpu,
            wall_after_RESULT_fsync=time.monotonic()-began)))
        writer.sync()
        need(time.monotonic()-began < 4 and time.process_time() <= 2, 'final resource acceptance')
        print(json.dumps(dict(event=EVENT, complete=True, result=pin, output_bytes=writer.bytes,
            CPU_after_fsync_before_stdout=time.process_time()-cpu,
            wall_after_fsync_before_stdout=time.monotonic()-began)), flush=True)
        signal.alarm(0)
        return 0
    except Exception as exc:
        writer.put('FAILURE.json', encoded(dict(event=EVENT, complete=False, error=type(exc).__name__,
            message=str(exc), work=progress, input_reads=dict(calls=reader.calls, bytes=reader.bytes),
            denied_events=denied, CPU=time.process_time()-cpu, wall=time.monotonic()-began)))
        writer.sync()
        print(json.dumps(dict(event=EVENT, complete=False, error=type(exc).__name__, message=str(exc))), file=sys.stderr, flush=True)
        signal.alarm(0)
        return 1


if __name__ == '__main__':
    need(len(sys.argv) == 2 and len(sys.argv[1]) == 64, 'one fixed protocol SHA256')
    sys.exit(main(sys.argv[1]))
