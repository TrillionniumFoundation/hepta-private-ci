"""NDU native plans and actual observations; expected numbers are Rust bytes."""

import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tests'))
import ndu_original_inputs as inputs
import ndu_original_runtime as runtime
import ndu_reference_report as originals
import ndu_aggregation_sequence_reader as sequences

GUARD = bytes(range(1, 34))
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MODULES = ('ndu_aggregation', 'ndu_preference')
COUNTS = {'ndu_aggregation': 2704, 'ndu_preference': 1408}
GROUP_COUNTS = {
    'ndu_aggregation': {'valid': 2274, 'malformed': 268, 'short': 90, 'sequence': 8, 'concurrent': 64},
    'ndu_preference': {'valid': 1188, 'short': 18, 'malformed': 138, 'concurrent': 64},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def expected_calls(module, reference):
    require(module in MODULES, 'unregistered NDU ABI module')
    mode = 'aggregation' if module == 'ndu_aggregation' else 'preference'
    rows, calls = reference['ordinary'][mode], []

    def add(group, ordinal, variant, label, source, reply, capacity, workspace, fill=0xA5,
            *, expected_workspace=None, sequence=None):
        call = {'tag': f'{group}/{ordinal}/{variant}', 'group': group, 'ordinal': ordinal,
                'variant': variant, 'label': label, 'source': source, 'expected': reply,
                'capacity': capacity, 'workspace': workspace, 'fill': fill,
                'expected_workspace': expected_workspace, 'sequence': sequence}
        require(len(source) <= 1048576 and capacity <= 1048576 and workspace <= 1048576,
                'unchanged one-MiB bridge bound differs')
        calls.append(call)

    if module == 'ndu_aggregation':
        aggregation_calls(rows, reference['sequences'], add)
    else:
        preference_calls(rows, add)
    require(len(calls) == COUNTS[module] and len({call['tag'] for call in calls}) == len(calls),
            'fixed native call budget or unique tags differ')
    groups = {name: sum(call['group'] == name for call in calls) for name in GROUP_COUNTS[module]}
    require(groups == GROUP_COUNTS[module], 'fixed native coverage differs')
    return tuple(calls)


def aggregation_calls(rows, proofs, add):
    for index, row in enumerate(rows):
        for variant, fill in enumerate((0, 0xA5, 0x5A)):
            add('valid', index, variant, row.input.label, row.input.source, row.reply,
                len(row.reply) + 19, len(row.reply[48:]) + 23, fill,
                expected_workspace=row.reply[48:])
    for index, (label, raw) in enumerate(inputs.aggregation_malformed()):
        add('malformed', index, 0, label, raw, INVALID, 2048, 2048)
        add('malformed', index, 1, label, raw, INVALID, 0, 0, 0x5A)
    for index, row in enumerate(rows[:20] + rows[-3:]):
        workspace = len(row.reply[48:])
        choices = [(0, workspace), (len(row.reply) - 1, workspace)]
        if workspace:
            choices += [(len(row.reply), 0), (len(row.reply), workspace - 1)]
        for variant, (capacity, work_size) in enumerate(choices):
            add('short', index, variant, row.input.label, row.input.source, SHORT, capacity, work_size)
    for proof in proofs:
        for chunk in proof.chunks:
            add('sequence', proof.case_id, chunk.chunk_index, proof.label,
                chunk.source, chunk.expected_reply, len(chunk.expected_reply), len(chunk.expected_workspace),
                expected_workspace=chunk.expected_workspace, sequence=(proof.case_id, chunk.chunk_index))
    for index, row in enumerate(rows[1:65]):
        add('concurrent', index, 0, row.input.label, row.input.source, row.reply,
            len(row.reply) + 13, len(row.reply[48:]) + 11, expected_workspace=row.reply[48:])


def preference_calls(rows, add):
    for index, row in enumerate(rows):
        dimensions = struct.unpack_from('<Q', row.input.source, 8)[0]
        capacity, workspace = inputs.preference_sizes(dimensions)
        add('valid', index, 0, row.input.label, row.input.source, row.reply, capacity, workspace, 0)
        for variant, fill in enumerate((0xA5, 0xFF), 1):
            add('valid', index, variant, row.input.label, row.input.source, row.reply,
                capacity + 17, workspace + 17, fill)
    for ordinal, dimensions in enumerate((1, 64)):
        source = inputs.preference_frame([0] * dimensions, [4097] * dimensions, inputs.ETA_HIGH)
        capacity, workspace = inputs.preference_sizes(dimensions)
        choices = [(count, workspace) for count in (0, 1, 63, capacity - 1)]
        choices += [(capacity, count) for count in (0, 1, workspace - 1)]
        for variant, (cap, work_size) in enumerate(choices):
            add('short', ordinal, variant, f'dimensions-{dimensions}', source, SHORT, cap, work_size)
        source = inputs.preference_frame([0] * dimensions, [0] * dimensions, inputs.ETA_LOW, inputs.U64)
        add('short', ordinal, 7, f'noop-{dimensions}', source, SHORT, capacity - 1, workspace)
        add('short', ordinal, 8, f'noop-{dimensions}', source, SHORT, capacity, workspace - 1)
    for index, (label, source) in enumerate(inputs.preference_malformed()):
        for variant, (capacity, workspace) in enumerate(((0, 0), inputs.preference_sizes(64))):
            add('malformed', index, variant, label, source, INVALID, capacity, workspace)
    parallel = [row for row in rows if struct.unpack_from('<Q', row.reply, 16)[0] == 0
                and struct.unpack_from('<Q', row.reply, 24)[0] > 0]
    require(len(parallel) >= 64, 'insufficient actual Rust arithmetic concurrency cases')
    selected = [parallel[index * (len(parallel) - 1) // 63] for index in range(64)]
    require(len({row.input.label for row in selected}) == 64, 'duplicate original concurrency selection')
    for index, row in enumerate(selected):
        dimensions = struct.unpack_from('<Q', row.input.source, 8)[0]
        capacity, workspace = inputs.preference_sizes(dimensions)
        add('concurrent', index, 0, row.input.label, row.input.source, row.reply,
            capacity + 17, workspace + 17, 0x5A)


def call_identity(call):
    reply = call['expected']
    return {key: call[key] for key in ('tag', 'group', 'ordinal', 'variant', 'label', 'capacity', 'workspace', 'fill')} | {
        'source_bytes': len(call['source']), 'source_sha256': sha(call['source']),
        'return_value': len(reply) if type(reply) is bytes else reply,
        'expected_reply_sha256': sha(reply) if type(reply) is bytes else None,
        'expected_workspace_sha256': sha(call['expected_workspace'])
        if call['expected_workspace'] is not None else None,
    }


def plan_identity(calls):
    raw = json.dumps([call_identity(call) for call in calls], sort_keys=True, separators=(',', ':')).encode()
    return {'calls': len(calls), 'bytes': len(raw), 'sha256': sha(raw)}


def actual_buffers(call, buffers, returned):
    require(len(buffers) == 3, 'native buffer observation count differs')
    source, output, workspace = map(bytes, buffers)
    require(len(source) == len(call['source']) + 2 * len(GUARD)
            and len(output) == call['capacity'] + 2 * len(GUARD)
            and len(workspace) == call['workspace'] + 2 * len(GUARD), 'native observation extent differs')
    guards = {name + edge: data[:len(GUARD)].hex() if edge == '_prefix' else data[-len(GUARD):].hex()
              for name, data in (('input', source), ('output', output), ('workspace', workspace))
              for edge in ('_prefix', '_suffix')}
    if type(call['expected']) is bytes and call['expected_workspace'] is None:
        dimensions = struct.unpack_from('<Q', call['source'], 8)[0]
        _, prefix = inputs.preference_sizes(dimensions)
    elif type(call['expected']) is bytes:
        prefix = len(call['expected_workspace'])
    else:
        prefix = 0
    return {'returned_value': returned, 'input_buffer_sha256': sha(source),
            'output_buffer_sha256': sha(output), 'workspace_buffer_sha256': sha(workspace),
            'workspace_tail_offset': prefix, 'workspace_tail_sha256': sha(workspace[len(GUARD) + prefix:]),
            'guards': guards}


def check_actual(call, observed):
    require(type(observed) is dict and set(observed) == {
        'returned_value', 'input_buffer_sha256', 'output_buffer_sha256', 'workspace_buffer_sha256',
        'workspace_tail_offset', 'workspace_tail_sha256', 'guards'}, 'native observation fields differ')
    reply = call['expected']
    code = len(reply) if type(reply) is bytes else reply
    require(type(observed['returned_value']) is int and observed['returned_value'] == code,
            'native returned value differs from original/ABI refusal')
    require(observed['input_buffer_sha256'] == sha(GUARD + call['source'] + GUARD),
            'native input or its guards changed')
    output = bytes([call['fill']]) * call['capacity']
    if type(reply) is bytes:
        output = reply + output[len(reply):]
    require(observed['output_buffer_sha256'] == sha(GUARD + output + GUARD),
            'complete native output, capacity tail or guards differ')
    work = bytes([call['fill'] ^ 0xFF]) * call['workspace']
    if type(reply) is not bytes or call['expected_workspace'] is not None:
        if type(reply) is bytes:
            work = call['expected_workspace'] + work[len(call['expected_workspace']):]
        require(observed['workspace_buffer_sha256'] == sha(GUARD + work + GUARD),
                'complete native workspace or refusal preservation differs')
    expected_guard_fields = {name + edge for name in ('input', 'output', 'workspace')
                             for edge in ('_prefix', '_suffix')}
    require(set(observed['guards']) == expected_guard_fields
            and all(value == GUARD.hex() for value in observed['guards'].values()), 'native guard drift')
    if type(reply) is bytes and call['expected_workspace'] is None:
        dimensions = struct.unpack_from('<Q', call['source'], 8)[0]
        _, prefix = inputs.preference_sizes(dimensions)
    else:
        prefix = len(call['expected_workspace']) if type(reply) is bytes else 0
    require(type(observed['workspace_tail_offset']) is int and observed['workspace_tail_offset'] == prefix
            and observed['workspace_tail_sha256'] == sha(work[prefix:] + GUARD),
            'native workspace capacity tail changed')


class CallTrace:
    """Persist each actual call attempt and returned buffer observation once."""

    def __init__(self, path, symbol):
        self.path, self.symbol = Path(path), symbol
        self.stream = self.path.open('xb')
        self.lock = threading.Lock()
        self.attempts, self.completed, self.events = 0, 0, 0

    def _write(self, row):
        raw = (json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n').encode()
        require(len(raw) < 16384 and self.stream.tell() + len(raw) <= runtime.FSIZE_CAP,
                'native trace exceeds unchanged output bound')
        self.stream.write(raw)
        self.stream.flush()
        self.events += 1

    def begin(self, call):
        with self.lock:
            self._write({'event': 'attempt', 'sequence': self.events, 'symbol': self.symbol,
                         'call': call_identity(call)})
            self.attempts += 1

    def returned(self, call, buffers, returned, passed):
        observation = actual_buffers(call, buffers, returned)
        with self.lock:
            self._write({'event': 'returned', 'sequence': self.events, 'symbol': self.symbol,
                         'tag': call['tag'], 'passed': passed, 'observation': observation})
            self.completed += 1
        return observation

    def close(self):
        with self.lock:
            if not self.stream.closed:
                self.stream.flush()
                os.fsync(self.stream.fileno())
                self.stream.close()
        return {'identity': runtime.identity(self.path), 'attempts': self.attempts,
                'returned': self.completed, 'events': self.events}


def read_trace(path, calls, symbol):
    expected = {call['tag']: call for call in calls}
    attempts, returns, order, events = {}, {}, [], 0
    with Path(path).open('rb') as stream:
        for raw in stream:
            require(len(raw) <= 16384 and events < 2 * len(calls), 'native trace extent exceeds fixed call budget')
            row = json.loads(raw)
            require(type(row.get('sequence')) is int and row['sequence'] == events
                    and row.get('symbol') == symbol, 'native trace event order/symbol differs')
            events += 1
            if row.get('event') == 'attempt':
                require(set(row) == {'event', 'sequence', 'symbol', 'call'}, 'attempt trace fields differ')
                tag = row['call']['tag']
                require(all(type(row['call'].get(name)) is int for name in (
                    'ordinal', 'variant', 'capacity', 'workspace', 'fill', 'source_bytes', 'return_value')),
                    'native call integer fields differ')
                require(tag in expected and tag not in attempts and row['call'] == call_identity(expected[tag]),
                        'missing/duplicate/altered native input plan')
                attempts[tag] = row
                order.append(tag)
                if expected[tag]['group'] != 'concurrent':
                    require(len(attempts) == len(returns) + 1, 'sequential native call overlapped')
            else:
                require(set(row) == {'event', 'sequence', 'symbol', 'tag', 'passed', 'observation'}
                        and row.get('event') == 'returned', 'returned trace fields differ')
                tag = row['tag']
                require(tag in attempts and tag not in returns and row.get('passed') is True,
                        'native return lacks its unique successful attempt')
                check_actual(expected[tag], row['observation'])
                returns[tag] = row
    require(set(attempts) == set(returns) == set(expected) and events == 2 * len(calls),
            'native trace is incomplete or contains extra calls')
    sequential = [call['tag'] for call in calls if call['group'] != 'concurrent']
    require(order[:len(sequential)] == sequential
            and set(order[len(sequential):]) == {call['tag'] for call in calls if call['group'] == 'concurrent'},
            'native sequential ordering or concurrent selection changed')
    return {'calls': len(calls), 'events': events, 'call_plan': plan_identity(calls)}


def admit_report(path, *, library_dir=None, live=True, require_current=True):
    path = Path(path)
    info, report = originals.read_json(path)
    module = report.get('module')
    require(module in MODULES and report.get('schema') == 'codex.hia.' + module.replace('_', '-') + '-abi.v2',
            'NDU raw report is not the current original-Rust schema')
    require(report.get('passed') is True and report.get('failed') == 0 and report.get('skipped') == 0
            and report.get('postflight_errors') == [] and report.get('retained_inputs_unchanged') is True,
            'NDU raw comparison or postcheck did not pass')
    for name, value in (('native_calls', COUNTS[module]), ('native_attempts', COUNTS[module]),
                        ('reference_cases', 758 if module == 'ndu_aggregation' else 396),
                        ('malformed_cases', 134 if module == 'ndu_aggregation' else 69),
                        ('short_calls', 90 if module == 'ndu_aggregation' else 18),
                        ('concurrent_calls', 64), ('chunked_sequences', 3 if module == 'ndu_aggregation' else 0),
                        ('original_Rust_processes_in_this_gate', 0)):
        require(type(report.get(name)) is int and report[name] == value, 'NDU actual coverage differs: ' + name)
    require(report.get('whole_product_qualified') is False and report.get('typed_Rust_consumer_qualified') is False
            and report.get('product_caller_proved') is False and report.get('numerical_outputs_equal') is True
            and report.get('original_Rust_differential_executed') is True
            and report.get('reference_scope') == 'shared-current-original-Rust', 'NDU qualification scope differs')
    require(report['limits'] == {'native_calls': COUNTS[module], 'wall_seconds_required': 60,
                                 'file_bytes': runtime.FSIZE_CAP, 'threads': 8, 'automatic_retries': 0},
            'NDU native budget changed')
    if require_current:
        require(report.get('production_admission') is True and report.get('build_profile') == 'current-locked',
                'isolated f0 evidence does not admit a current production component')
    symbol = 'codex_hia_' + module if report['build_profile'] == 'current-locked' else 'f0'
    require(report.get('symbol') == symbol, 'NDU selected symbol differs')
    root = path.parent.parent
    reference_path = Path(report['original_reference']['path']) if live else root / 'reports/ndu-original-reference.json'
    reference = originals.admit_reference(reference_path,
        expected_sha256=report['original_reference']['sha256'], artifact_root=None if live else root, live=live)
    require(originals.info_equal(reference['report'], report['original_reference'])
            and originals.info_equal(reference['dependency_report'], report['original_dependency_report']),
            'NDU shared original/dependency report binding differs')
    require(reference['report_value']['candidate'] == report['candidate'],
            'NDU native and shared original stages belong to different candidates')
    originals.admit_candidate(report['candidate'], artifact_root=root, live=live)
    calls = expected_calls(module, reference)
    require(report['call_plan'] == plan_identity(calls) and report['group_counts'] == GROUP_COUNTS[module],
            'NDU fixed call plan differs')
    original_work = Path(report['work_root'])
    actual_work = original_work if live else path.parent / (path.stem + '-work')
    require(original_work.name == actual_work.name == path.stem + '-work', 'NDU private evidence owner differs')
    trace = report['trace']
    require(trace['attempts'] == trace['returned'] == COUNTS[module] and trace['events'] == 2 * COUNTS[module],
            'NDU actual trace counters differ')
    observed_trace = originals.local_file(trace['identity'], original_work, actual_work)
    require(report['trace_admission'] == read_trace(observed_trace['path'], calls, symbol),
            'NDU trace does not re-admit its complete actual calls')
    mode = 'aggregation' if module == 'ndu_aggregation' else 'preference'
    rows = reference['ordinary'][mode]
    expected_bytes = b''.join(struct.pack('<Q', len(row.reply)) + row.reply for row in rows)
    for name in ('original', 'native'):
        _, raw = originals.local_file(report['complete_outputs'][name], original_work, actual_work, collect=True)
        require(raw == expected_bytes, 'complete NDU raw result bytes differ from actual original Rust')
    _, sequence_raw = originals.local_file(report['sequence_observations'], original_work, actual_work, collect=True)
    require(len(sequence_raw) <= 8 * 1024 * 1024, 'native sequence observation budget exceeded')
    serialized = json.loads(sequence_raw)
    require(type(serialized) is list and len(serialized) == (8 if module == 'ndu_aggregation' else 0),
            'native sequence observations missing or extra')
    observations = {}
    fields = set(sequences.NativeChunkObservation.__dataclass_fields__)
    for row in serialized:
        require(type(row) is dict and set(row) == fields, 'native sequence observation fields differ')
        restored = dict(row)
        for name in ('source', 'reply', 'workspace_prefix'):
            require(type(row[name]) is str and len(row[name]) <= 2 * 1048576, 'native sequence byte field exceeds bound')
            restored[name] = bytes.fromhex(row[name])
        item = sequences.NativeChunkObservation(**restored)
        observations.setdefault(item.case_id, []).append(item)
    comparisons = [sequences.compare_native_sequence(proof, tuple(observations[proof.case_id]), required_symbol=symbol)
                   for proof in reference['sequences']] if module == 'ndu_aggregation' else []
    require(comparisons == report['whole_sequence_comparisons'], 'complete native whole-sequence evidence differs')
    contract = json.loads((runtime.ROOT / 'hia' / (module + '.buffer_contract.json')).read_bytes())
    require(report['current_qualification_sources'] == contract['qualification_sources'], 'current qualification rows differ')
    for row in contract['qualification_sources']:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification row fields differ")
        require(originals.info_equal(row, runtime.identity(runtime.ROOT / row['path'])), 'current qualification file changed')
        if "git_blob" in row:
            raw = (runtime.ROOT / row["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(hashlib.sha256(raw).hexdigest() == row["sha256"] and blob == row["git_blob"],
                    "qualification Git blob differs: " + row["path"])
    if require_current:
        directory = Path(library_dir) if library_dir is not None else (Path(report['library']['path']).parent if live else root / 'native')
        library = directory / ('libcodex_hia_' + module + '.so')
        require(originals.info_equal(report['library'], runtime.identity(library)), 'actual native library changed')
        require(originals.info_equal(report['build_receipt'], runtime.identity(directory / 'build.json')), 'native build receipt changed')
        build = json.loads((directory / 'build.json').read_bytes())
        component = build['modules'][module]
        require(component['codex_link_abi']['library_sha256'] == report['library']['sha256']
                and component['source_sha256'] == contract['source_sha256'], 'native module/source build binding differs')
    return {'report': str(path), 'sha256': info['sha256'], 'native_calls': COUNTS[module]}
