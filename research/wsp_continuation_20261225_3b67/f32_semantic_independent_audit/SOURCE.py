"""Independent stdlib audit of saved semantic q1/q2 evidence; no execution replay."""
from pathlib import Path, PurePosixPath
from collections import Counter
import base64
import hashlib
import json
import math
import os
import resource
import signal
import sqlite3
import stat
import struct
import sys
import time
import traceback
import zipfile


class AuditError(RuntimeError):
    pass


def require(value, label):
    if not value:
        raise AuditError(label)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def strict_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def bad_constant(value):
        raise AuditError('nonfinite JSON constant ' + value)
    return json.loads(data, object_pairs_hook=unique, parse_constant=bad_constant)


def save_new(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(data)


class Evidence:
    def __init__(self, path, expected, manifest_pin):
        self.path = path
        self.before = pin(path.read_bytes())
        require(self.before == expected, 'original archive identity')
        self.zip = zipfile.ZipFile(path)
        entries = self.zip.infolist()
        names = [info.filename for info in entries]
        require(len(names) == len(set(names)) == 575, 'exact unique archive members')
        require(sum(info.file_size for info in entries) <= 16777216, 'expanded archive bound')
        for info in entries:
            name = PurePosixPath(info.filename)
            require(not name.is_absolute() and '..' not in name.parts and
                    '\\' not in info.filename and not info.is_dir(), 'safe archive member')
            require(not stat.S_ISLNK(info.external_attr >> 16), 'no archived symlink')
        raw = self.zip.read('ORIGINAL_FILE_MANIFEST.json')
        require(pin(raw) == manifest_pin, 'original file manifest identity')
        self.manifest = strict_json(raw)
        self.files = self.manifest['payloads']
        require(set(names) == set(self.files) | {'ORIGINAL_FILE_MANIFEST.json'} and
                len(self.files) == 574, 'manifest covers all payloads')
        for name, expected_file in self.files.items():
            require(pin(self.zip.read(name)) == {k: expected_file[k] for k in ('bytes', 'sha256')},
                    'archived payload: ' + name)

    def read(self, name):
        require(name in self.files, 'unlisted evidence read')
        return self.zip.read(name)

    def obj(self, name):
        return strict_json(self.read(name))

    def wrap(self, name):
        obj = self.obj(name)
        require(set(obj) == {'payload', 'sha256'} and digest(obj['payload']) == obj['sha256'],
                'canonical journal envelope: ' + name)
        return obj['payload'], obj['sha256']

    def after(self):
        self.zip.close()
        require(pin(self.path.read_bytes()) == self.before, 'original archive unchanged after audit')


def audit_pins(e, report):
    protocol = e.obj('q2/PROTOCOL.json')
    freeze = e.obj('q2/FREEZE.json')
    for name, identity in freeze['files'].items():
        require(pin(e.read('q2/' + name)) == identity, 'q2 frozen source: ' + name)
    for name, identity in protocol['new_sources'].items():
        require(pin(e.read('q2/' + name)) == identity, 'protocol source: ' + name)
    require(e.read('q1/RUN_LOOP.py') == e.read('q2/RUN_LOOP.py') and
            e.read('q1/SEMANTIC_HEAD.py') == e.read('q2/SEMANTIC_HEAD.py'),
            'q2 preserves reviewed q1 scientific source bytes')
    for name, identity in protocol['route_sources'].items():
        require(pin(e.read('runtime_source/' + name)) == identity, 'fixed Runtime source: ' + name)
    for key, identity in protocol['semantic_inputs'].items():
        matches = [n for n in e.files if n.startswith('semantic_inputs/' + key + '/')]
        require(len(matches) == 1, 'unique semantic input ' + key)
        require(pin(e.read(matches[0])) == {k: identity[k] for k in ('bytes', 'sha256')},
                'semantic input pin ' + key)
    require(pin(e.read('mechanism_source/f32_kernel.hia')) == protocol['kernel'], 'kernel identity')
    require(pin(e.read('mechanism_source/qualify_f32_route.py')) == protocol['f32_helper'], 'helper identity')
    require(protocol['runtime_source_commit'] == '73e12d840c9c9a8c47661c0432483d820b01d010' and
            protocol['newer_documentary_commit'] == '05e4420d26772f6e0a9f8270868f83be6b3b0923',
            'execution and documentary identities remain distinct')
    require(e.manifest['runtime_binary_source_commit'] == protocol['runtime_source_commit'],
            'archive execution commit')
    require(e.manifest['external_binary_archive']['runtime_binary_sha256'] == protocol['runtime_binary']['sha256'],
            'external binary reference identity')
    report['source_binding'] = {'protocol': pin(e.read('q2/PROTOCOL.json')),
                              'frozen_files': len(freeze['files']),
                              'runtime_sources': len(protocol['route_sources']),
                              'semantic_inputs': len(protocol['semantic_inputs']),
                              'runtime_execution_commit': protocol['runtime_source_commit'],
                              'documentary_commit': protocol['newer_documentary_commit'],
                              'external_binary_archive_not_reexecuted': True}
    return protocol


def terminal(e, prefix, job_id, expected_exit):
    raw = e.read(prefix + '/exit.json')
    outcome, witness = strict_json(raw), e.obj(prefix + '/exit.witness.json')
    request = e.obj(prefix + '/request.json')
    require(witness['exit_sha256'] == pin(raw)['sha256'], 'terminal witness hashes original exit bytes')
    require(outcome['job_id'] == witness['job_id'] == request['job_id'] == job_id, 'terminal job binding')
    require(outcome['launch_nonce'] == witness['launch_nonce'] == request['launch_nonce'], 'launch nonce binding')
    require(outcome['exit_code'] == expected_exit and not outcome['cancelled'] and not outcome['timed_out'],
            'expected original terminal outcome')
    require(outcome['output_complete'] and outcome['output_durable'] and
            outcome['terminal_publication_protocol'] == witness['terminal_publication_protocol'] == 1,
            'durable original terminal publication')
    for stream in ('stdout', 'stderr'):
        data = e.read(prefix + '/' + stream + '.log')
        require(outcome['log_bytes'][stream] == {'seen': len(data), 'stored': len(data)} and
                outcome['log_synced'][stream] and not outcome['log_truncated'][stream] and
                outcome['log_errors'][stream] is None, 'complete original terminal logs')
    return outcome, request


def open_readonly_db(e, name, output):
    raw = e.read(name)
    destination = output / ('q1.sqlite3' if name.startswith('q1/') else 'q2.sqlite3')
    with destination.open('xb') as stream:
        stream.write(raw)
    destination.chmod(0o400)
    connection = sqlite3.connect(destination.as_uri() + '?mode=ro&immutable=1', uri=True)
    connection.row_factory = sqlite3.Row
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    def authorize(action, arg1, arg2, database, source):
        if action in allowed or (action == sqlite3.SQLITE_PRAGMA and arg1 == 'integrity_check'):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    connection.set_authorizer(authorize)
    require([tuple(row) for row in connection.execute('PRAGMA integrity_check')] == [('ok',)],
            'read-only SQLite integrity')
    return connection, destination, pin(raw)


def audit_q1(e, output, report):
    old = e.obj('q1/run_q1/RESULT.private.json')
    require(old['passed'] is False and any(r.get('type') == 'ModuleNotFoundError' and
            'jsonschema' in r.get('message', '') for r in old['failure_records']), 'q1 preparation failure retained')
    require(e.read('q1/run_q1/services/compile_admission.jsonl') == b'', 'q1 no compile dispatch')
    require(not any(n.startswith(('q1/run_q1/stage_evaluation/', 'q1/run_q1/restored_evaluation/'))
                    for n in e.files), 'q1 has no evaluator outputs')
    db, path, original = open_readonly_db(e, 'q1/run_q1/services/patch/state.sqlite3', output)
    try:
        names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        counts = {t: db.execute('SELECT count(*) FROM "' + t + '"').fetchone()[0]
                  for t in ('contexts', 'requests', 'costs', 'execution_budgets', 'slots', 'leases', 'artifacts', 'profiles')}
        require(all(counts[t] == 0 for t in ('contexts', 'requests', 'costs', 'execution_budgets', 'slots', 'leases')),
                'q1 zero execution state')
        require(counts['artifacts'] == 41 and counts['profiles'] == 8, 'q1 service initialization only')
        require(not any(t.startswith('hia_owned_') for t in names), 'q1 no owned owner/invocation tables')
    finally:
        db.close()
    require(pin(path.read_bytes()) == original, 'q1 private DB copy unchanged')
    previous = e.obj('q2/PREPARE_RESULT.json')['previous_zero_state']
    require(previous['database'] == original and previous['result'] == pin(e.read('q1/run_q1/RESULT.private.json')),
            'recovery receipt binds retained original q1 files')
    require(previous['compile_journal_bytes'] == 0 and
            previous['counts'] == {k: counts[k] for k in previous['counts']}, 'recovery zero-state receipt')
    outcome, request = terminal(e, 'host_jobs/1a2ae9e1a98-d253-28f73', '1a2ae9e1a98-d253-28f73', 1)
    report['q1_failure'] = {'status': 'retained_failed', 'database': original, 'counts': counts,
                           'exit_code': outcome['exit_code'], 'owned_execution_evidence': 0,
                           'new_evaluator_artifacts': 0}


def read_safetensors(data):
    require(len(data) == 9988, 'adapter full extent')
    length = struct.unpack_from('<Q', data)[0]
    require(length == 464 and 8 + length == 472, 'original adapter header extent')
    header = strict_json(data[8:8 + length])
    payload = data[8 + length:]
    require(len(payload) == 9516, 'payload extent')
    spans = []
    for name, descriptor in header.items():
        if name == '__metadata__':
            continue
        a, b = descriptor['data_offsets']
        require(descriptor['dtype'] == 'F32' and all(type(s) is int and s >= 0 for s in descriptor['shape']),
                'F32 tensor descriptors')
        require(type(a) is int and type(b) is int and a >= 0 and b - a == 4 * math.prod(descriptor['shape']),
                'tensor extent matches shape')
        spans.append((a, b))
    require(sorted(spans)[0][0] == 0 and sorted(spans)[-1][1] == len(payload) and
            all(a[1] == b[0] for a, b in zip(sorted(spans), sorted(spans)[1:])), 'complete nonoverlapping F32 layout')
    require(all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', payload)), 'saved payload finite')
    support = header['model.act_head.2.B']
    require(support == {'dtype': 'F32', 'shape': [2, 1], 'data_offsets': [256, 264]}, 'actual B support descriptor')
    return data[:8 + length], payload


def audit_adapter(e, p, report):
    source = e.read('q2/run_q2/source.private.safetensors')
    stage = e.read('q2/run_q2/stage.private.safetensors')
    restored = e.read('q2/run_q2/restored.private.safetensors')
    h, original = read_safetensors(source)
    hs, modified = read_safetensors(stage)
    hr, inverse = read_safetensors(restored)
    require(h == hs == hr and restored == source, 'complete header and inverse byte restoration')
    require(source == e.read('mechanism_source/source.private.safetensors') == e.read('q1/run_q1/source.private.safetensors'),
            'archived source copies equal')
    require(pin(restored) == p['expected_adapters']['restored'] and pin(stage) == p['expected_adapters']['stage'],
            'frozen candidate and inverse identities')
    mismatches = [i for i in range(2379) if original[4*i:4*i+4] != modified[4*i:4*i+4]]
    require(mismatches == [64, 65] and modified[256:264] == b'\0' * 8, 'only two fixed B words become positive zero')
    patches = {}
    for label, before, after in [('stage', original, modified), ('inverse', modified, original)]:
        patch = e.read('q2/run_q2/' + label + '.private.patch')
        require(len(patch) == 36 and patch[:4] == b'P321' and
                struct.unpack_from('<II', patch, 4) == (2, 2379), 'fixed patch header')
        records = [struct.unpack_from('<III', patch, 12 + 12*i) for i in range(2)]
        require([r[0] for r in records] == [64, 65], 'sorted unique declared support')
        for index, old, new in records:
            require(struct.pack('<I', old) == before[4*index:4*index+4] and
                    struct.pack('<I', new) == after[4*index:4*index+4], 'patch old/new bits bind saved payload')
        patches[label] = patch
    report['adapter_bytes'] = {'source': pin(source), 'stage': pin(stage), 'restored': pin(restored),
                               'changed_word_indices': mismatches, 'other_words_preserved': 2377,
                               'whole_9988_bytes_restored': True, 'header_bytes_preserved': 472}
    return {'stage': (patches['stage'], original, modified), 'inverse': (patches['inverse'], modified, inverse)}


def wire_pairs(e):
    pending, pairs = {}, []
    for line in e.read('q2/run_q2/semantic-controller.jsonl').splitlines():
        row = strict_json(line)
        value = row['value']
        if row['direction'] == 'request':
            if 'id' not in value:
                require(value['method'] == 'notifications/initialized', 'known one-way message')
                continue
            require(value['id'] not in pending, 'unique JSON-RPC request')
            pending[value['id']] = value
        else:
            require(row['direction'] == 'response' and value['id'] in pending, 'paired JSON-RPC response')
            request = pending.pop(value['id'])
            require('error' not in value, 'no ignored transport error')
            if request['method'] == 'initialize':
                continue
            require(request['method'] == 'tools/call' and not value['result'].get('isError', False), 'successful tool response')
            content = value['result']['content']
            require(len(content) == 1 and content[0]['type'] == 'text', 'single structured tool result')
            pairs.append((request['params']['name'], request['params']['arguments'], strict_json(content[0]['text'])))
    require(not pending, 'no unmatched JSON-RPC request')
    return pairs


def audit_wire(e, p, payloads, report):
    pairs = wire_pairs(e)
    pages, groups = [], {}
    for tool, request, response in pairs:
        if tool != 'binary_read':
            continue
        raw = base64.b64decode(response['data_base64'], validate=True)
        require(pin(raw)['sha256'] == response['chunk_sha256'] and response['path'] == request['path'], 'actual binary page identity')
        require(response['offset'] == request['offset'] and len(raw) <= request['limit'] and
                response['next_offset'] == response['offset'] + len(raw), 'lossless actual page cursors')
        require(response['eof'] == (response['next_offset'] == response['size']), 'actual EOF extent')
        if response['offset']:
            require(request['expected_version'] == response['version'], 'subsequent page version binding')
        groups.setdefault(response['path'], []).append((response, raw))
        pages.append(response)
    require(len(pages) == 8 and len(groups) == 4, 'exact four buffers/eight pages')
    buffers = {}
    for path, chunks in groups.items():
        chunks.sort(key=lambda item: item[0]['offset'])
        cursor = 0
        for meta, raw in chunks:
            require(meta['offset'] == cursor and meta['version'] == chunks[0][0]['version'] and
                    meta['size'] == chunks[0][0]['size'], 'contiguous same-version pages')
            cursor = meta['next_offset']
        require(cursor == chunks[-1][0]['size'] and chunks[-1][0]['eof'], 'complete actual buffer')
        raw = b''.join(value for _, value in chunks)
        require(PurePosixPath(path).name == pin(raw)['sha256'], 'artifact path is actual buffer digest')
        member = 'q2/run_q2/services/patch/artifacts/' + PurePosixPath(path).name
        require(e.read(member) == raw, 'wire bytes equal independently archived artifact')
        buffers[pin(raw)['sha256']] = (raw, path, [dict(m, data_base64=None) for m, _ in chunks])
    calls, replies = {}, {}
    for label, (patch, before, after) in payloads.items():
        request_id = 'semantic-' + label
        request = e.obj('q2/run_q2/' + label + '.REQUEST.private.json')
        require(request['op'] == 'probe' and request['request_id'] == request_id and
                request['params']['role'] == 'patch' and request['params']['function'] == 'patch_f32' and
                request['params']['timeout_ms'] == 30000, 'typed fixed patch request')
        require(request['params']['arguments'] == [{'bytes_hex': patch.hex()}, {'bytes_hex': before.hex()}],
                'inverse consumes actual stage output bytes')
        repeated = [(q, r) for t, q, r in pairs if t == 'weight_call' and q.get('request_id') == request_id]
        require(len(repeated) == 2 and all(q == request for q, _ in repeated), 'exact same-key wire replay')
        require(repeated[0][1] == repeated[1][1], 'replay same original job/receipt identity')
        job = repeated[0][1]
        read_replies = []
        for tool, q, r in pairs:
            if tool != 'weight_read' or q.get('request_id') != request_id:
                continue
            require(r['job_id'] == job['job_id'], 'read original admitted job')
            for stream in ('stdout', 'stderr'):
                value = r[stream]
                raw = bytes.fromhex(value['bytes_hex'])
                require(raw.decode('utf-8') == value['text'] and value['offset'] == 0 and
                        value['next_offset'] == len(raw) == value['size'] and value['eof'], 'wire reply byte cursors')
                if stream == 'stderr':
                    require(not raw, 'no hidden worker reply error')
                else:
                    read_replies.extend(strict_json(line) for line in raw.splitlines() if line)
        require(len(read_replies) == 2 and read_replies[0] == read_replies[1] and
                read_replies[0]['id'] == request_id and read_replies[0]['ok'] is True, 'replay same complete worker return')
        body = read_replies[0]['result']
        require(body['status'] == 'returned' and body['termination_confirmed'] and body['values'] == [0], 'native return success')
        expected_bytes = [patch, after]
        require(len(body['buffers']) == 2, 'two native buffer results')
        for index, value in enumerate(body['buffers']):
            identity = pin(expected_bytes[index])
            require(value['argument'] == index and value['kind'] == ('readbuf' if index == 0 else 'mutbuf') and
                    value['byte_length'] == identity['bytes'] and value['sha256'] == identity['sha256'] and
                    value['artifact']['sha256'] == identity['sha256'], 'native buffer descriptor')
            require(buffers[identity['sha256']][0] == expected_bytes[index], 'actual native output bytes')
        calls[label] = {'request': request, 'job': job}
        replies[label] = read_replies[0]
    require(len([1 for t, _, _ in pairs if t == 'weight_call']) == 4, 'only two logical calls plus two known replays')
    report['wire'] = {'jsonrpc_tool_pairs': len(pairs), 'binary_pages': len(pages), 'buffers': len(buffers),
                      'same_key_replays': 2, 'complete_return_equalities': 2,
                      'buffer_identities': [pin(b[0]) for b in buffers.values()],
                      'inverse_input_is_actual_stage_return': True}
    return pairs, calls, replies, buffers


def semantic_metrics(raw, saved, labels, protocol, reference_raw, baseline=False):
    require(len(raw) == len(reference_raw) == 576 and len(saved['rows']) == len(saved['v2_observations']) == 72,
            'exact 72-row logits and observation extents')
    observations = saved['v2_observations']
    correct = coverage = half_cost = 0
    mismatches = []
    for index in range(72):
        value = raw[index*8:index*8+8]
        reference = reference_raw[index*8:index*8+8]
        z0, z1 = struct.unpack('<ff', value)
        require(math.isfinite(z0) and math.isfinite(z1), 'finite saved F32 logits')
        raw_action = int(z0 < z1)
        role = 'PRICE_KEEP' if index < 32 else 'ACT_EXPOSED'
        row, observed = saved['rows'][index], observations[index]
        require(row['index'] == observed['index'] == index and row['role'] == observed['role'] == role,
                'fixed row identity and roles')
        require(row['replay_logits' if baseline else 'actual_logits'] == pin(value), 'row logits bytes pin')
        require(row['saved_logits' if baseline else 'reference_logits'] == pin(reference), 'row reference bytes pin')
        require(row['byte_equal'] == (value == reference) and
                row['word_mismatches'] == sum(value[i:i+4] != reference[i:i+4] for i in (0, 4)),
                'row comparison from actual bytes')
        if value != reference:
            mismatches.append(index)
        require(observed['raw_action'] == raw_action, 'raw action from F32 argmax with tie zero')
        inference = observed['inference_report']
        require(inference['schema'] == 'heptatrader.laya-action-v2-inference-research.v1' and
                inference['status'] == 'FROZEN_TRAIN_TEMPERATURE_RESEARCH_ONLY' and
                inference['frozen_profile_id'] == protocol['action_profile_id'] and
                inference['training_only_temperature'] == protocol['temperature'] and
                inference['model_or_trade_permission'] is False and
                inference['temperature_scaling_does_not_prove_calibration'] is True,
                'bound research-only original inference contract')
        support = inference['action_support_diagnostic']
        require(support['action_optimizer_admitted'] is True and support['diagnostic_only'] is True and
                support['frozen_profile_id'] == protocol['action_profile_id'], 'bound admitted support profile')
        values = inference['action_correct_probs']
        require(type(values) is list and len(values) == 1, 'admitted contract rejects whole None')
        probability = values[0]
        ood = abs(z0-z1) > 10 * protocol['temperature']
        require(type(inference['ood_abstentions']) is int and inference['ood_abstentions'] == int(ood),
                'original F64 OOD predicate')
        if ood:
            require(probability is None, 'OOD is singleton None')
            recommendation = 'ESCALATE_OOD_ACTION_LOGIT_SHIFT'
        else:
            require(type(probability) in (int, float) and math.isfinite(probability) and 0 <= probability <= 1,
                    'finite bounded actual v2 probability')
            recommendation = 'RESEARCH_ONLY_ACT_CANDIDATE' if probability >= 5/6 else 'ESCALATE_RESEARCH_ONLY'
        require(observed['v2_ACT_probability'] == probability and observed['recommendation'] == recommendation and
                inference['recommendations'] == [recommendation], 'original threshold and returned probability binding')
        if index >= 32:
            label = labels['rows'][index]
            require(label['index'] == index and label['role'] == 'ACT' and type(label['parent_correct']) is bool,
                    'original ACT40 label identity')
            target = int(not label['parent_correct'])
            require(observed['parent_correct'] == label['parent_correct'] and observed['target'] == target and
                    observed['raw_correct'] == (raw_action == target), 'original ACT40 target binding')
            correct += int(raw_action == target)
            coverage += probability is not None
            half_cost += (0 if label['parent_correct'] else 6) if recommendation == 'RESEARCH_ONLY_ACT_CANDIDATE' else 1
        else:
            require(labels['rows'][index]['role'] == 'PRICE', 'PRICE32 is not an ACT label set')
    return {'raw_correct': correct, 'coverage': coverage, 'cost_half_units': half_cost,
            'mismatched_logit_rows': mismatches, 'all_72_logits_equal': not mismatches}


def audit_semantics(e, p, main, report):
    require(p['action_optimizer_admitted'] is True, 'fixed admitted profile')
    labels = e.obj('semantic_inputs/labels/LABELS.private.json')
    require(labels['capture_manifest_sha256'] == p['label_binding']['capture_manifest_sha256'] and
            labels['original_index_sha256'] == p['label_binding']['original_index_sha256'] and
            len(labels['rows']) == 72, 'original exposed labels binding')
    baseline = e.obj('semantic_inputs/baseline_result/RESULT.json')
    raw_baseline = e.read('semantic_inputs/baseline_logits/REPLAY_LOGITS.private.f32le')
    original = semantic_metrics(raw_baseline, baseline, labels, p, raw_baseline, baseline=True)
    saved_original = baseline['diagnostic_ACT40']
    require(original['raw_correct'] == saved_original['raw_correct'] == 20 and
            original['coverage'] == saved_original['v2_covered'] == 40 and
            original['cost_half_units']/80 == saved_original['recommendation_diagnostic_cost_mean'] == 0.5,
            'baseline gates independently derived from original bytes/labels/inference')
    derived = {}
    totals = Counter()
    for phase in ('stage', 'restored'):
        base = 'q2/run_q2/' + phase + '_evaluation/'
        raw = e.read(base + 'ACT2_LOGITS.private.f32le')
        saved = e.obj(base + 'RESULT.json')
        result = semantic_metrics(raw, saved, labels, p, raw_baseline)
        gates = {'PRICE32_ACT2_logits_byte_preserved': not any(i < 32 for i in result['mismatched_logit_rows']),
                 'ACT40_raw_correct_not_lower': result['raw_correct'] >= original['raw_correct'],
                 'ACT40_recommendation_cost_not_higher': result['cost_half_units'] <= original['cost_half_units'],
                 'ACT40_coverage_not_lower': result['coverage'] >= original['coverage']}
        decision = 'ACCEPT' if all(gates.values()) else 'REJECT'
        require(saved['gates'] == gates and saved['decision'] == decision and saved['logits_artifact'] == pin(raw),
                'evaluator gate claims agree with independent derivation')
        main_gate = main['candidate_gate' if phase == 'stage' else 'restored_gate']
        require(main_gate['gates'] == gates and main_gate['decision'] == decision and
                main_gate['raw_correct'] == result['raw_correct'] and main_gate['v2_coverage'] == result['coverage'] and
                main_gate['recommendation_cost_half_units'] == result['cost_half_units'] and
                main_gate['mismatched_logit_rows'] == result['mismatched_logit_rows'], 'coordinator gate claims independently checked')
        process = e.obj('q2/run_q2/' + phase + '.process.json')
        require(process['exit_code'] == process['observed_returncode'] == 0 and process['child_termination_confirmed'] and
                process['result'] == pin(e.read(base + 'RESULT.json')), 'evaluator process return binds original output')
        counts = saved['counts']
        require(counts == process['counts'] and all(counts[k] == 72 for k in
                ('head_intents', 'head_returned', 'base_hook_returns', 'versioned_inference_calls')) and
                all(counts[k] == 0 for k in ('backward', 'optimizer', 'full_encoder', 'broker')), 'saved evaluator counters and row extents')
        totals.update(counts)
        equal_v2 = saved['v2_observations'] == baseline['v2_observations']
        require(main_gate['all_72_logits_equal'] == result['all_72_logits_equal'] and
                main_gate['all_72_v2_equal'] == equal_v2, 'whole restoration claims')
        if phase == 'stage':
            require(gates == {k: k != 'PRICE32_ACT2_logits_byte_preserved' for k in gates} and decision == 'REJECT',
                    'fixed negative control rejects only PRICE32 keep gate')
            require(e.obj('q2/run_q2/CANDIDATE_DECISION.json') == main_gate, 'persisted rejection decision')
        else:
            require(raw == raw_baseline and equal_v2 and all(gates.values()), 'all 72 restored bytes and v2 objects equal')
        derived[phase] = dict(result, gates=gates, decision=decision, all_72_v2_equal=equal_v2,
                              original_evaluation=pin(e.read(base + 'RESULT.json')))
    require(dict(totals) == main['total_semantic_counts'] and totals['head_returned'] == 144, 'two actual saved evaluation ledgers')
    report['semantics'] = {'baseline': original, 'phases': derived, 'saved_counts': dict(totals),
                           'head_returns_and_internal_hooks_not_added': True,
                           'probability_softmax_not_reexecuted': True,
                           'Brier_NLL_not_acceptance_gates': True}


def audit_ledger(e, output, pairs, calls, replies, buffers, main, report):
    session = calls['stage']['request']['session_id']
    require(calls['inverse']['request']['session_id'] == session, 'shared original session')
    prefix = 'session/' + session + '/artifacts/native/'
    plan, plan_sha = e.wrap(prefix + 'role-plan.json')
    require(plan['session_id'] == session and digest(plan['profile']) == plan['profile_sha256'], 'immutable original role plan')
    require(set(plan['profile']['roles']) == {'affine', 'patch', 'quality'} and set(plan['owners']) == {'patch'}, 'three roles one official owner')
    db, path, original = open_readonly_db(e, 'q2/run_q2/services/patch/state.sqlite3', output)
    try:
        owners = [dict(r) for r in db.execute('SELECT * FROM hia_owned_lease_owners_v1')]
        acquisitions = [dict(r) for r in db.execute('SELECT * FROM hia_owned_leases_v1')]
        invocations = [dict(r) for r in db.execute('SELECT * FROM hia_owned_lease_calls_v1')]
        leases = [dict(r) for r in db.execute('SELECT * FROM leases')]
        require(len(owners) == 1 and owners[0]['state'] == 'closed', 'one official closed owner')
        owner = owners[0]['owner']
        binding = strict_json(owners[0]['binding'])
        require(owner == plan['owners']['patch']['owner'] and binding['owner'] == owner and
                binding['session'] == plan['owners']['patch']['binding'] and
                binding['implementation'] == plan['profile']['services']['patch']['implementation'], 'owner boot/profile/implementation binding')
        require(len(acquisitions) == len(leases) == 3 and all(a['state'] == 'released' for a in acquisitions) and
                all(a['active'] == 0 for a in leases), 'three released leases and zero active')
        acq_by_key = {a['request_id']: a for a in acquisitions}
        core_by_id = {a['id']: a for a in leases}
        require(set(acq_by_key) == set(plan['acquisition_keys'].values()), 'original acquisition keys')
        for role in ('affine', 'patch', 'quality'):
            key = plan['acquisition_keys'][role]
            row = acq_by_key[key]
            lease = strict_json(row['lease'])
            intent, intent_sha = e.wrap(prefix + 'role-' + role + '.intent.json')
            done, _ = e.wrap(prefix + 'role-' + role + '.done.json')
            spec = plan['profile']['roles'][role]
            require(intent['plan_sha256'] == plan_sha and intent['role'] == role and intent['acquisition_key'] == key and
                    intent['request'] == spec and done['request_sha256'] == intent_sha and done['lease'] == lease,
                    'role intent/done to actual acquisition')
            require(row['owner'] == owner and row['lease_id'] == lease['id'] and
                    strict_json(row['request']) == {k: spec[k] for k in ('target_slot', 'expected_generation', 'expected_artifact')},
                    'official acquisition request binding')
            require(lease['slot'] == spec['target_slot'] and lease['generation'] == spec['expected_generation'] and
                    lease['artifact'] == spec['expected_artifact'], 'actual slot generation artifact binding')
            core = core_by_id[lease['id']]
            require(core['slot'] == lease['slot'] and core['generation'] == lease['generation'] and
                    strict_json(core['artifact']) == lease['artifact'] and core['active'] == 0, 'core lease identity')
            require(strict_json(row['release_result']) == {'artifact_retained': True, 'generation': lease['generation'], 'released': True}
                    and row['released_ns'] is not None, 'durable release result')
        require(len(invocations) == 2 and all(r['state'] == 'complete' for r in invocations), 'two complete owned calls no UNKNOWN')
        by_request = {r['request_id']: r for r in invocations}
        for label, entry in calls.items():
            request = entry['request']
            key = digest(request['request_id'])
            row = by_request['runtime/' + key]
            intent, intent_sha = e.wrap(prefix + 'call-' + key + '.intent.json')
            done, _ = e.wrap(prefix + 'call-' + key + '.done.json')
            typed = {k: request['params'][k] for k in ('role', 'function', 'arguments')}
            require(intent == {'request_id': request['request_id'], 'session_id': session,
                               'plan_sha256': plan_sha, 'params': typed} and done['request_sha256'] == intent_sha,
                    'native intent binds actual typed wire request')
            recorded = strict_json(row['request'])
            require(row['owner'] == owner and row['acquire_request_id'] == 'acquire/patch' and
                    recorded == {'acquire_request_id': 'acquire/patch', 'arguments': typed['arguments'],
                                 'function': 'patch_f32', 'lease': strict_json(acq_by_key['acquire/patch']['lease'])},
                    'owned invoke arguments and original lease binding')
            result = strict_json(row['result'])
            require(done['result'] == result and row['completed_ns'] is not None and
                    int(row['started_ns']) <= int(row['completed_ns']), 'durable original owned result')
            wire_result = dict(replies[label]['result'])
            wire_result.pop('cost'); require(wire_result.pop('session_id') == session, 'wire session result')
            require(wire_result == result, 'wire reply exactly the recorded native result plus measured cost/session')
            for buffer in result['buffers']:
                ref = buffer['artifact']
                artifact = db.execute('SELECT * FROM artifacts WHERE id=?', (ref['id'],)).fetchone()
                require(artifact is not None and artifact['sha256'] == ref['sha256'] and artifact['uri'] == ref['uri'] and
                        artifact['kind'] == 'invocation-buffer', 'official artifact ref independently resolved')
                meta = strict_json(artifact['metadata'])
                require(meta['argument'] == buffer['argument'] and meta['function'] == 'patch_f32' and
                        meta['lease'] == recorded['lease']['id'] and meta['generation'] == recorded['lease']['generation'] and
                        meta['artifact'] == result['artifact'] and meta['termination_confirmed'] is True,
                        'buffer artifact metadata binds original invocation')
                require(pin(buffers[ref['sha256']][0]) == {'bytes': buffer['byte_length'], 'sha256': ref['sha256']},
                        'SQL artifact binds actual wire buffer bytes')
        require(len([n for n in e.files if n.startswith(prefix+'call-') and n.endswith('.intent.json')]) == 2,
                'two durable native intents total')
        pending_requests = db.execute("SELECT count(*) FROM requests WHERE state != 'completed'").fetchone()[0]
        require(pending_requests == 0, 'no incomplete original service request')
    finally:
        db.close()
    require(pin(path.read_bytes()) == original, 'q2 private read-only DB copy unchanged')
    close, close_sha = e.wrap(prefix + 'close.intent.json')
    ack, _ = e.wrap(prefix + 'close.ack.json')
    cleanup, _ = e.wrap(prefix + 'cleanup-attempt-0.done.json')
    require(close['plan_sha256'] == plan_sha and close['profile_sha256'] == plan['profile_sha256'] and
            close['session_id'] == session and close['request_id'] == 'close', 'close original intent identity')
    require(ack['close_intent_sha256'] == cleanup['close_intent_sha256'] == close_sha and
            ack['closed'] and ack['cleanup_confirmed'] and cleanup['closed'] and
            cleanup['native_execution_performed'] is False, 'bound close cleanup evidence')
    require(cleanup['owners']['patch']['released'] == sorted(acq_by_key) and
            cleanup['owners']['patch']['active'] == cleanup['owners']['patch']['blocked'] == [], 'close releases original three acquisitions')
    report['owned_ledger'] = {'database': original, 'complete_owned_calls': 2, 'native_intents': 2,
                              'released_leases': 3, 'active_leases': 0, 'closed_owners': 1,
                              'pending_service_requests': pending_requests,
                              'quality_and_affine_calls': 0, 'private_sqlite_copy_unchanged': True,
                              'read_mode': 'mode=ro&immutable=1; authorizer read allowlist; no deserialize'}
    return session, plan, plan_sha


def audit_admission_and_terminal(e, p, main, pairs, calls, session, plan, report):
    journal = [strict_json(line) for line in e.read('q2/run_q2/services/compile_admission.jsonl').splitlines()]
    require(len(journal) == 28, 'compile journal exact saved 14 request/response pairs')
    sequence_tools = []
    workloads = []
    for index in range(0, len(journal), 2):
        first, second = journal[index:index+2]
        require(first['phase'] == 'intent' and second['phase'] == 'response' and
                first['sequence'] == second['sequence'] and first['tool'] == second['tool'] and
                first['arguments'] == second['arguments'], 'compile/admission paired original records')
        sequence_tools.append(first['tool'])
        if first['tool'] == 'hia_context':
            workloads.append(first['arguments']['workload'])
    require(len(workloads) == 1, 'one actual admitted workload artifact')
    workload_ref = workloads[0]
    workload_raw = e.read('q2/run_q2/services/patch/artifacts/' + workload_ref['sha256'])
    require(pin(workload_raw)['sha256'] == workload_ref['sha256'], 'actual workload artifact bytes')
    creators = [row for row in journal if row['phase'] == 'response' and row['tool'] == 'hia_artifact'
                and row['response']['result']['artifact'] == workload_ref]
    require(len(creators) == 1 and creators[0]['response']['status'] == 'completed' and
            creators[0]['arguments']['source']['text'].encode('utf-8') == workload_raw and
            int(creators[0]['response']['result']['byte_length']) == len(workload_raw),
            'workload creator response binds its context artifact reference')
    workload = strict_json(workload_raw)
    require(workload == main['compile_admission']['workload'], 'actual admitted workload matches saved description')
    require(workload['repetitions'] == 1 and workload['warmup_iterations'] == 0 and len(workload['cases']) == 1,
            'one independent compile admission case')
    case = workload['cases'][0]
    require(case['function'] == 'patch_f32' and case['expected'] == {'status': 'returned', 'values': [0]} and
            bytes.fromhex(case['arguments'][0]['bytes_hex']) == b'P321'+struct.pack('<II', 0, 4) and
            bytes.fromhex(case['arguments'][1]['bytes_hex']) == b'\0'*16, 'admission uses zero-record synthetic patch')
    worker_status = [r for t, _, r in pairs if t == 'weight_status']
    require(len(worker_status) == 1, 'one saved authoritative worker terminal')
    worker_status = worker_status[0]
    worker_id = main['open']['admission']['job_id']
    require(worker_status == main['worker_terminal'] and worker_status['job_id'] == worker_id and
            worker_status['state'] == 'succeeded' and worker_status['terminal_publication_confirmed'] is True,
            'worker terminal is authoritative, not inferred from ACK')
    outcome, worker_request = terminal(e, 'q2/run_q2/jobs/jobs/'+worker_id, worker_id, 0)
    require(all(worker_status[k] == value for k, value in outcome.items()), 'worker status binds exit/witness')
    argv = worker_request['args']
    for option, expected in [('--session-id', session),
                             ('--native-manifest-sha256', pin(e.read('q2/run_q2/services/manifest.json'))['sha256']),
                             ('--hepta-source-sha256', p['hepta_package_sha256']),
                             ('--expected-package-sha256', plan['profile']['worker_package_sha256'])]:
        require(argv.count(option) == 1 and argv[argv.index(option)+1] == expected, 'original worker launch binding '+option)
    for label, entry in calls.items():
        terminal(e, 'q2/run_q2/jobs/jobs/'+entry['job']['job_id'], entry['job']['job_id'], 0)
    close_rows = [(q, r) for t, q, r in pairs if t == 'weight_close']
    require(len(close_rows) == 1 and close_rows[0][0] == {'session_id': session}, 'original close route')
    close = close_rows[0][1]
    require(close == main['close'] and close['closed'] and close['cleanup_confirmed'] and
            close['worker_termination_confirmed'] and close['worker_job_id'] == worker_id,
            'separate cleanup and worker termination receipt')
    terminal(e, 'q2/run_q2/jobs/jobs/'+close['close_job_id'], close['close_job_id'], 0)
    controller = 'q2/run_q2/controller/weight-sessions-v1/'+session
    cleanup, _ = e.wrap(controller+'.close-cleanup.json')
    complete, _ = e.wrap(controller+'.close-complete.json')
    require(cleanup['request_sha256'] == complete['request_sha256'] and
            cleanup['session_id'] == complete['session_id'] == session and
            cleanup['worker_job_id'] == complete['worker_job_id'] == worker_id and
            cleanup['client_job_id'] == complete['client_job_id'] == close['close_job_id'], 'coordinator close intent binding')
    require(cleanup['ack'] == {'id': 'close', 'ok': True, 'result': {'closed': True, 'session_id': session}} and
            all(worker_status[k] == v for k, v in complete['worker_terminal'].items()), 'cleanup ACK and independent terminal agree')
    outer_id = '1a2aead9cec-d253-29155'
    outer, outer_request = terminal(e, 'host_jobs/'+outer_id, outer_id, 0)
    status = e.obj('local_observations/q2_local/results_collected/DURABLE_TERMINAL.json')
    require(status['state'] == 'succeeded' and status['terminal_publication_confirmed'] and
            all(status[k] == v for k, v in outer.items()), 'outer trusted terminal agrees with original witness')
    require(outer_request['cpu_quota_percent'] == 200 and outer_request['memory_max_bytes'] == 4294967296 and
            outer_request['timeout_seconds'] == 600 and outer_request['nice'] == 19, 'original requested resource scope')
    report['admission_and_terminal'] = {'compile_tool_counts': dict(Counter(sequence_tools)),
        'separate_compile_admission_cases': 1, 'admission_zero_record_patch': True,
        'two_owned_calls_do_not_count_all_compile_evaluation_native_entries': True,
        'outer_exit_code': outer['exit_code'], 'worker_exit_code': outcome['exit_code'],
        'both_terminal_witnesses_verified': True, 'two_call_clients_and_close_client_exit_zero': True,
        'cleanup_ack_not_used_as_terminal_proof': True, 'runtime_execution_commit': p['runtime_source_commit'],
        'original_resource_limits_are_persisted_requests_not_live_cgroup_observation': True}


def main():
    protocol_path = Path(sys.argv[1]).resolve()
    protocol_raw = protocol_path.read_bytes()
    protocol = strict_json(protocol_raw)
    require(protocol['schema'] == 'hepta.semantic-q2-independent-readonly-audit-protocol.v1' and
            protocol['status'] == 'frozen_not_run', 'audit protocol identity')
    require(pin(Path(__file__).read_bytes()) == protocol['source'], 'frozen audit source identity')
    output = Path(protocol['output_directory'])
    require(output.is_absolute() and output.parent == Path('/tmp'), 'private audit output boundary')
    output.mkdir(mode=0o700, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    report = {'schema': 'hepta.semantic-q2-independent-readonly-audit-result.v1', 'status': 'running',
              'source': protocol['source'], 'protocol': pin(protocol_raw),
              'new_native_calls': 0, 'new_model_calls': 0, 'checkpoint_parameter_edits': 0,
              'backward_steps': 0, 'original_bytes_modified': False,
              'sqlite_access': 'private copied files; mode=ro&immutable=1',
              'scope': 'archived fixed negative-control rollback evidence, not quality improvement or production adoption'}
    start, cpu, evidence = time.monotonic(), time.process_time(), None
    def timeout(signum, frame):
        report['timeout_signal'] = signum
        raise TimeoutError('frozen audit resource bound')
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(60)
    try:
        report['resources_observed'] = {'cpu_soft_hard_seconds': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'address_space_soft_hard_bytes': list(resource.getrlimit(resource.RLIMIT_AS)),
            'affinity': sorted(os.sched_getaffinity(0))}
        evidence = Evidence(Path(protocol['archive']['path']),
                            {k: protocol['archive'][k] for k in ('bytes', 'sha256')}, protocol['archive_manifest'])
        report['archive'] = evidence.before
        report['payloads_verified'] = len(evidence.files)
        p = audit_pins(evidence, report)
        original = evidence.obj('q2/run_q2/RESULT.private.json')
        require(original['protocol'] == pin(evidence.read('q2/PROTOCOL.json')), 'original result protocol binding')
        audit_q1(evidence, output, report)
        payloads = audit_adapter(evidence, p, report)
        pairs, calls, replies, buffers = audit_wire(evidence, p, payloads, report)
        audit_semantics(evidence, p, original, report)
        session, plan, plan_sha = audit_ledger(evidence, output, pairs, calls, replies, buffers, original, report)
        audit_admission_and_terminal(evidence, p, original, pairs, calls, session, plan, report)
        require(pin(protocol_path.read_bytes()) == pin(protocol_raw) and
                pin(Path(__file__).read_bytes()) == protocol['source'], 'audit source/protocol unchanged')
        evidence.after(); evidence = None
        report['status'] = 'passed'
        report['original_archive_unchanged_after'] = True
    except BaseException as exc:
        report.update(status='failed', error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
        raise
    finally:
        signal.alarm(0)
        if evidence is not None:
            evidence.zip.close()
        report['wall_seconds'] = time.monotonic()-start
        report['cpu_seconds'] = time.process_time()-cpu
        report['max_rss_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        save_new(output/'RESULT.json', report)
        print(json.dumps({'status': report['status'], 'wall_seconds': report['wall_seconds'],
                          'new_native_calls': 0, 'new_model_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
