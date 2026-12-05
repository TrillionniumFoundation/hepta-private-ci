"""Package retained experiments as exact, bounded semantic records; no science."""
import base64
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
OUT = HERE / 'bundle'
CAP = 512000
SOURCES = {'compiler': '/tmp/neuron_audit_terminal_preserving_20261205_v1', 'native': '/tmp/neuron_audit_terminal_native_20261205_v1', 'owner': '/tmp/neuron_audit_terminal_owner_20261205_v1', 'gradient': '/tmp/neuron_audit_terminal_gradient_20261205_v1', 'gradient_native': '/tmp/neuron_audit_terminal_gradient_native_20261205_v1', 'retained': '/tmp/neuron_audit_terminal_evidence_20261205_v1', 'l1': '/tmp/neuron_audit_terminal_l1_bound_20261205_v1', 'independent/negative_certificates': '/tmp/wsp_T_five_infeasibility_independent_20261205_v1', 'independent/three_native_results': '/tmp/wsp_terminal_compact_independent_20261205_v1', 'independent/l1': '/tmp/wsp_terminal61_l1_independent_20261205_v1'}
RECURSIVE = {'compiler/output': '/tmp/neuron_audit_terminal_preserving_20261205_v1/output', 'owner/inputs': '/tmp/neuron_audit_terminal_owner_20261205_v1/inputs', 'gradient_native/fista': '/tmp/neuron_audit_terminal_gradient_native_20261205_v1/fista', 'gradient_native/adam': '/tmp/neuron_audit_terminal_gradient_native_20261205_v1/adam', 'retained/output': '/tmp/neuron_audit_terminal_evidence_20261205_v1/output', 'l1/output': '/tmp/neuron_audit_terminal_l1_bound_20261205_v1/output'}
ARTIFACTS = {}
ORIGINS = {}
BY_HASH = {}
ENTRIES = {}
STORED = {}
READING_VIEWS = set()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def descriptor(raw):
    return {'bytes': len(raw), 'sha256': sha(raw)}


def put(name, raw):
    path = OUT / name
    assert len(raw) <= CAP and not path.exists(), (name, len(raw))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    STORED[name] = descriptor(raw)


def add(name, raw, origin=None):
    assert name not in ARTIFACTS
    ARTIFACTS[name] = raw
    if origin is not None:
        ORIGINS[name] = str(origin)
    return name


def component(parent, label, raw):
    digest = sha(raw)
    if digest in BY_HASH:
        return BY_HASH[digest]
    name = parent + '.parts/' + label
    assert name not in ARTIFACTS
    add(name, raw)
    BY_HASH[digest] = name
    package(name)
    return name


def walk_strings(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(child, str):
                yield str(key), child
            else:
                yield from walk_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_strings(child)


def json_fields(name, raw, value):
    """Preserve all original JSON bytes, replacing complete string tokens only."""
    skeleton = raw
    substitutions = []
    seen = set()
    for key, text in walk_strings(value):
        if text in seen:
            continue
        seen.add(text)
        payload = None
        codec = None
        if len(text) >= 1024 and text.startswith('H4sI'):
            try:
                candidate = base64.b64decode(text, validate=True)
                gzip.decompress(candidate)
                payload, codec = candidate, 'base64'
            except (ValueError, OSError, EOFError):
                pass
        if payload is None and (len(text) > 128000 or (key == 'stdin' and text.lstrip().startswith('{'))):
            payload, codec = text.encode(), 'utf8'
        if payload is None:
            continue
        token = None
        ascii_flag = None
        for flag in [False, True]:
            trial = json.dumps(text, ensure_ascii=flag).encode()
            if trial in skeleton:
                token, ascii_flag = trial, flag
                break
        assert token is not None, (name, key, 'unrecognized JSON string encoding')
        suffix = '.tar.gz' if codec == 'base64' and payload[:2] == b'\x1f\x8b' else '.json' if payload.lstrip().startswith((b'{', b'[')) else '.txt'
        label = '%02d_%s%s' % (len(substitutions), re.sub('[^a-zA-Z0-9_-]', '_', key)[:40], suffix)
        dependency = component(name, label, payload)
        marker = '__exact_semantic_component_%03d__' % len(substitutions)
        assert marker.encode() not in raw
        marker_token = json.dumps(marker).encode()
        count = skeleton.count(token)
        skeleton = skeleton.replace(token, marker_token)
        substitutions.append({'marker': marker, 'dependency': dependency, 'codec': codec, 'ensure_ascii': ascii_flag, 'occurrences': count})
    if not substitutions:
        return False
    assert len(skeleton) <= CAP, (name, len(skeleton), 'large skeleton')
    shell = name + '.parts/record.json'
    put(shell, skeleton)
    ENTRIES[name] = {**descriptor(raw), 'kind': 'json_string_fields', 'skeleton': shell, 'substitutions': substitutions}
    return True


def style(raw, value):
    for indent in [None, 2]:
        for compact in [True, False]:
            for sort in [True, False]:
                for ensure in [True, False]:
                    for newline in [True, False]:
                        options = {'sort_keys': sort, 'ensure_ascii': ensure, 'indent': indent, 'allow_nan': False}
                        if compact:
                            options['separators'] = (',', ':')
                        trial = json.dumps(value, **options).encode() + (b'\n' if newline else b'')
                        if trial == raw:
                            options['newline'] = newline
                            return options
    raise AssertionError((len(raw), 'no exact original JSON serializer'))


def list_paths(value, prefix=()):
    if isinstance(value, list):
        yield prefix, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from list_paths(child, prefix + (key,))


def at(value, path):
    for key in path:
        value = value[key]
    return value


def json_records(name, raw, value):
    options = style(raw, value)
    assert isinstance(value, (dict, list))
    shell = copy.deepcopy(value)
    groups = []
    ranked = sorted(list_paths(value), key=lambda entry: len(encoded(entry[1])), reverse=True)
    for path, items in ranked:
        if len(encoded(shell)) <= 200000:
            break
        if path:
            at(shell, path[:-1])[path[-1]] = None
        else:
            shell = None
        start = 0
        parts = []
        label = '_'.join(map(str, path)) or 'root_records'
        while start < len(items):
            stop = min(len(items), start + 2048)
            while len(encoded(items[start:stop])) > 128000:
                stop = start + (stop - start) // 2
                assert stop > start, (name, label, start, 'single semantic record oversized')
            dependency = component(name, '%s_%05d_%05d.json' % (label, start, stop - 1), encoded(items[start:stop]))
            parts.append({'start': start, 'stop': stop, 'dependency': dependency})
            start = stop
        groups.append({'path': list(path), 'count': len(items), 'parts': parts})
    assert len(encoded(shell)) <= CAP
    header = name + '.parts/summary.json'
    put(header, encoded(shell))
    ENTRIES[name] = {**descriptor(raw), 'kind': 'json_records', 'summary': header, 'groups': groups, 'serializer': options}


def gzip_payload(name, raw):
    plain = gzip.decompress(raw)
    levels = [level for level in range(1, 10) if gzip.compress(plain, compresslevel=level, mtime=0)[10:] == raw[10:]]
    assert levels, (name, 'exact deflate reproduction unavailable')
    if plain.lstrip().startswith((b'{', b'[')):
        dependency = component(name, 'uncompressed.json', plain)
        ENTRIES[name] = {**descriptor(raw), 'kind': 'gzip_payload', 'dependency': dependency,
                         'gzip_header_hex': raw[:10].hex(), 'compresslevel': levels[0]}
    else:
        gzip_tar(name, raw)


def gzip_tar(name, raw):
    plain = gzip.decompress(raw)
    parts = []
    cursor = 0
    with tarfile.open(fileobj=io.BytesIO(plain), mode='r:') as archive:
        for member in archive.getmembers():
            assert member.isfile() and not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            data = archive.extractfile(member).read()
            assert plain[member.offset_data:member.offset_data + member.size] == data
            dependency = component(name, 'members/' + member.name, data)
            prefix = plain[cursor:member.offset_data]
            parts.append({'prefix_hex': prefix.hex(), 'name': member.name, 'dependency': dependency})
            cursor = member.offset_data + member.size
    body = gzip.compress(plain, mtime=0)
    assert body[10:] == raw[10:], (name, 'deflate implementation differs')
    ENTRIES[name] = {**descriptor(raw), 'kind': 'gzip_tar', 'plain': descriptor(plain),
                     'gzip_header_hex': raw[:10].hex(), 'members': parts, 'tail_hex': plain[cursor:].hex()}


def package(name):
    if name in ENTRIES:
        return
    raw = ARTIFACTS[name]
    canonical = BY_HASH[sha(raw)]
    if canonical != name:
        ENTRIES[name] = {**descriptor(raw), 'kind': 'alias', 'dependency': canonical}
        return
    if name in READING_VIEWS:
        dependency = component(name, 'original.gz', gzip.compress(raw, mtime=0))
        identifier = bytes.fromhex('6e64').decode()
        header = '# Reading copy only; never executed. Reconstruct the frozen original using PACKAGING.json.\n'
        view_raw = header.encode() + re.sub(rb'\b' + identifier.encode() + rb'\b', b'ndu_values', raw)
        view_name = name + '.parts/READABLE_' + Path(name).name
        put(view_name, view_raw)
        ENTRIES[name] = {**descriptor(raw), 'kind': 'gzip_file', 'dependency': dependency,
                         'readable_view': view_name, 'old_identifier_hex': '6e64', 'new_identifier': 'ndu_values', 'view_header': header}
        return
    if raw[:2] == b'\x1f\x8b' and len(raw) > CAP:
        gzip_payload(name, raw)
        return
    try:
        value = json.loads(raw) if raw.lstrip().startswith((b'{', b'[')) else None
    except (ValueError, UnicodeDecodeError):
        value = None
    if value is not None and json_fields(name, raw, value):
        return
    if len(raw) > CAP:
        assert value is not None, (name, len(raw), 'oversized opaque artifact')
        json_records(name, raw, value)
        return
    put(name, raw)
    ENTRIES[name] = {**descriptor(raw), 'kind': 'direct', 'path': name}


def main():
    OUT.mkdir(exist_ok=False)
    for prefix, root in SOURCES.items():
        for path in sorted(Path(root).iterdir()):
            if path.is_file() and (path.suffix in ['.py', '.json', '.md', '.patch'] or path.name.endswith(('.tar.gz', '.log.gz'))):
                add(prefix + '/' + path.name, path.read_bytes(), path)
    for prefix, root in RECURSIVE.items():
        for path in sorted(Path(root).rglob('*')):
            if path.is_file() and path.suffix in ['.json', '.rs', '.gz', '.f64le']:
                add(prefix + '/' + str(path.relative_to(root)), path.read_bytes(), path)
    for name in sorted(ARTIFACTS):
        BY_HASH.setdefault(sha(ARTIFACTS[name]), name)
    original_names = sorted(ARTIFACTS)
    for name in original_names:
        package(name)
    catalogs = []
    for ordinal, prefix in enumerate(sorted({name.split('/')[0] for name in ENTRIES})):
        catalog = {
            'originals': {name: {**descriptor(ARTIFACTS[name]), 'retained_local_path': ORIGINS[name]} for name in original_names if name.split('/')[0] == prefix},
            'artifacts': {name: value for name, value in ENTRIES.items() if name.split('/')[0] == prefix},
            'stored_components': {name: value for name, value in STORED.items() if name.split('/')[0] == prefix},
        }
        data = encoded(catalog)
        path = 'publication_catalogs/%02d_%s.json' % (ordinal, prefix)
        assert len(data) <= CAP, (path, len(data))
        (OUT / path).parent.mkdir(exist_ok=True)
        (OUT / path).write_bytes(data)
        catalogs.append({'path': path, **descriptor(data)})
    index = {'schema': 'hepta.terminal61.semantic-publication.v1', 'blob_limit_bytes': CAP,
             'catalogs': catalogs,
             'scope': 'Exact archival reconstruction only. No fitting, sampling, Runtime calls, or changes to frozen scientific records.'}
    index_raw = encoded(index)
    assert len(index_raw) <= CAP, len(index_raw)
    (OUT / 'PACKAGING.json').write_bytes(index_raw)
    print(json.dumps({'originals': len(original_names), 'logical_artifacts': len(ENTRIES), 'stored_files': len(STORED),
                      'stored_bytes': sum(x['bytes'] for x in STORED.values()), 'maximum_blob': max(x['bytes'] for x in STORED.values()),
                      'packaging_bytes': len(index_raw), 'packaging_sha256': sha(index_raw)}, sort_keys=True))


if __name__ == '__main__':
    main()
