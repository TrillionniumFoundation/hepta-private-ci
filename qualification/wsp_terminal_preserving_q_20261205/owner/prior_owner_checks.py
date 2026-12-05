"""Readback helpers for one isolated all-C owner qualification.

These functions authenticate files and already returned receipts. They do not
publish, restore, train, select a model, or execute a second mathematical reader.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import stat
import struct

PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-all-cost-ndu-guard.v1'
TRAINED_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
CANDIDATE_SHA = '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'
PACKET_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
OWNER_SHA = '3e9105a2d6ecd7995c7d57dc8e8ed3da2912366b9a5360122b5e20842d2bfcee'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pinned(path, expected, limit):
    """Read the actual descriptor and recheck the path, with no symlink final hop."""
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= limit
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read(limit + 1)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert identity(before) == identity(os.fstat(fd)) == identity(path.lstat())
        assert len(raw) == before.st_size and sha(raw) == expected, str(path)
        return raw
    finally:
        os.close(fd)


def words(raw):
    n = json.loads(raw)['network']
    values = [v for row in n['w1'] for v in row] + n['b1']
    values += [v for row in n['w2'] for v in row] + n['b2']
    assert len(values) == 4324
    return struct.pack('<4324d', *values)


def overlay(raw):
    body = words(raw)
    header = encoded({'__metadata__': {
        'schema': 'hepta.fit53.lossless-network-overlay.v1',
        'original_checkpoint_json': raw.decode(), 'original_checkpoint_sha256': sha(raw)},
        'network.f64': {'dtype': 'F64', 'shape': [4324], 'data_offsets': [0, len(body)]}})
    header += b' ' * ((-len(header)) % 8)
    return struct.pack('<Q', len(header)) + header + body


def implementation(source):
    text = (source / 'src/mcp/weight_policy.rs').read_text()
    block = text.split('const SOURCES:', 1)[1].split('\n];', 1)[0]
    names = re.findall(r'"((?:src/|qualification/)[^"]+|Cargo\.lock)"', block)
    assert len(names) == len(set(names)) == 30
    digest = hashlib.sha256(b'hepta.policy-delta-guard-source.v1\0')
    for name in names:
        raw, label = (source / name).read_bytes(), name.encode()
        digest.update(struct.pack('<Q', len(label)) + label + struct.pack('<Q', len(raw)) + raw)
    return digest.hexdigest()


def owner_files(state):
    """The statement is confined to these two task-owned stores."""
    result = {}
    for name in ('weight-artifacts-v1', 'weight-guard-journal-v1'):
        root = state / name
        if root.exists():
            for path in sorted(root.rglob('*')):
                assert not path.is_symlink()
                if path.is_file():
                    result[str(path.relative_to(state))] = sha(path.read_bytes())
    return result


def top_raw(raw, wanted):
    """Retain serde's exact serialized semantic bytes; do not re-encode floats."""
    text, position, seen, found = raw.decode(), 1, set(), None
    decoder = json.JSONDecoder()
    assert text.startswith('{')
    while True:
        while text[position].isspace():
            position += 1
        if text[position] == '}':
            break
        key, position = decoder.raw_decode(text, position)
        assert isinstance(key, str) and key not in seen
        seen.add(key)
        while text[position].isspace():
            position += 1
        assert text[position] == ':'
        position += 1
        while text[position].isspace():
            position += 1
        start = position
        _, position = decoder.raw_decode(text, position)
        if key == wanted:
            found = text[start:position].encode()
        while text[position].isspace():
            position += 1
        if text[position] == '}':
            break
        assert text[position] == ','
        position += 1
    assert found is not None
    return found


def journal_readback(result, state, arguments, output, label, check):
    jid = result['journal_id']
    check(label + '_journal_content_address', jid == 'wgj1_' + result['intent_sha256'])
    root = state / 'weight-guard-journal-v1' / jid
    records = {}
    for name, field in (('intent', 'intent_sha256'), ('completion', 'completion_sha256'),
                        ('first_failure', 'first_failure_sha256')):
        raw = pinned(root / (name + '.json'), result[field], 1024**2)
        records[name] = json.loads(raw)
        (output / (label + '.' + name + '.json')).write_bytes(raw)
    intent, completion = records['intent'], records['completion']
    check(label + '_intent_exact_bindings', all(intent[k] == value for k, value in {
        'profile': PROFILE, 'implementation_sha256': OWNER_SHA,
        'original_complete_checkpoint_sha256': TRAINED_SHA,
        'candidate_complete_checkpoint_sha256': CANDIDATE_SHA,
        'original_complete_overlay_sha256': arguments['expected_sha256'],
        'environment_reference_sha256': PACKET_SHA,
        'request_sha256': result['request_sha256'],
    }.items()))
    check(label + '_completion_bindings', completion['journal_id'] == jid
          and completion['intent_sha256'] == result['intent_sha256']
          and completion['semantic_sha256'] == result['semantic_sha256'])
    completion_raw = (output / (label + '.completion.json')).read_bytes()
    check(label + '_actual_semantic_bytes', sha(top_raw(completion_raw, 'semantic_result'))
          == result['semantic_sha256'])
    semantic = completion['semantic_result']
    for name in ('quality', 'candidate', 'restoration', 'accepted', 'outcome',
                 'restored_original_bytes', 'quality_error', 'restoration_error',
                 'candidate_record_error', 'candidate_revalidation_error', 'source_revalidation_error'):
        check(label + '_semantic_' + name, semantic[name] == result[name])
    check(label + '_semantic_owner_errors_absent', semantic['publication_error'] is None
          and semantic['owner_phase_error'] is None)
    first = records['first_failure']
    check(label + '_first_rejection_retained', first['journal_id'] == jid
          and first['intent_sha256'] == result['intent_sha256']
          and first['report']['accepted'] is False
          and first['report']['restored_original_bytes'] is True)
    return {name: sha((output / (label + '.' + name + '.json')).read_bytes()) for name in records}
