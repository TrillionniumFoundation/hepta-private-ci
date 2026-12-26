"""Exact R18 pack restoration; pinned R17 ZIP helpers preserved below."""
import base64
import hashlib
import json
import lzma
import zlib


def transport_require(condition, message):
    if not condition:
        raise ValueError(message)


def transport_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def transport_checked(raw, size, digest, label):
    transport_require(len(raw) == size, label + ': size')
    transport_require(transport_sha(raw) == digest, label + ': sha256')
    return raw


def transport_deflate(raw, level):
    transport_require(type(level) is int and 1 <= level <= 9, 'deflate level')
    compressor = zlib.compressobj(level, zlib.DEFLATED, -15)
    return compressor.compress(raw) + compressor.flush()


def transport_decode_node(node, checks, path='bundle', depth=0):
    kind = node['kind']
    transport_require(0 <= node['size'] <= 8000000, path + ': size bound')
    if kind == 'blob':
        raw = base64.b64decode(node['base64'], validate=True)
        return transport_checked(raw, node['size'], node['sha256'], path + ': plain')
    transport_require(kind == 'zip' and depth <= 1, path + ': zip depth')
    transport_require(len(node['parts']) <= 256, path + ': part count')
    chunks = []
    for index, part in enumerate(node['parts']):
        if part['kind'] == 'literal':
            chunks.append(base64.b64decode(part['base64'], validate=True))
            continue
        transport_require(part['kind'] == 'member', path + ': part type')
        member_path = path + '/' + part['name']
        plain = transport_decode_node(part['plain'], checks, member_path, depth + 1)
        transport_checked(plain, part['plain_size'], part['plain_sha256'], member_path + ': plain')
        if part['method'] == 0:
            stored = plain
        else:
            transport_require(part['method'] == 8, member_path + ': compression method')
            stored = transport_deflate(plain, part['level'])
        transport_checked(stored, part['stored_size'], part['stored_sha256'], member_path + ': stored')
        checks.append(dict(path=member_path, method=part['method'], level=part.get('level'),
                           plain_sha256=part['plain_sha256'], stored_sha256=part['stored_sha256']))
        chunks.append(stored)
    raw = b''.join(chunks)
    transport_checked(raw, node['size'], node['sha256'], path + ': complete zip')
    return raw


def transport_original_lzma(pack):
    return lzma.compress(pack, preset=6)


def transport_restore(packed, packed_sha, model_size, model_sha, pack_sha,
                      header_sha, compressed_sha, entry_sha):
    transport_require(type(model_size) is int and 0 < model_size <= 16000000,
                      'model size bound')
    transport_require(transport_sha(packed) == packed_sha, 'packed model sha256')
    decoder = lzma.LZMADecompressor(memlimit=256 * 1024 * 1024)
    raw_model = decoder.decompress(packed, max_length=model_size + 1)
    transport_require(decoder.eof and not decoder.unused_data, 'LZMA completeness')
    transport_checked(raw_model, model_size, model_sha, 'JSON model')
    model = json.loads(raw_model)
    transport_require(model['schema'] == 'hepta.r18.lossless-pack-npz.v1', 'model schema')
    package = model['pack']
    prefix = base64.b64decode(package['prefix'], validate=True)
    transport_require(len(prefix) >= 8, 'pack prefix length')
    header_size = int.from_bytes(prefix[:8], 'little')
    transport_require(0 < header_size < 131072 and len(prefix) == 8 + header_size,
                      'pack prefix extent')
    header_raw = prefix[8:]
    transport_require(transport_sha(header_raw) == header_sha, 'pinned header sha256')
    manifest = json.loads(header_raw)
    transport_require(manifest['schema'] == 'r18-gate-input-members-v1', 'header schema')
    expected = manifest['files']
    transport_require(len(expected) == len(package['files']) == 32, 'pack member count')
    checks, pack_checks, chunks, seen, npz_count = [], [], [prefix], set(), 0
    for record, member in zip(expected, package['files']):
        name, size = record['path'], record['bytes']
        transport_require(name == member['path'] and name not in seen, 'pack member identity')
        transport_require(type(size) is int and 0 <= size <= 8000000, 'pack member size')
        seen.add(name)
        is_npz = name.endswith('.npz')
        transport_require(member['node']['kind'] == ('zip' if is_npz else 'blob'),
                          'pack member representation')
        npz_count += int(is_npz)
        data = transport_decode_node(member['node'], checks, name)
        transport_checked(data, size, record['sha256'], name + ': pinned pack member')
        chunks.append(data)
        pack_checks.append(dict(path=name, bytes=size, sha256=record['sha256']))
    transport_require(npz_count == 3, 'NPZ member count')
    pack = b''.join(chunks)
    transport_checked(pack, package['size'], pack_sha, 'pinned original pack')
    transport_require(package['sha256'] == pack_sha, 'pack identity agreement')
    compressed = transport_original_lzma(pack)
    transport_require(transport_sha(compressed) == compressed_sha, 'pinned original compressed sha256')
    transport_require(model['original_compressed_sha256'] == compressed_sha,
                      'original compressed identity agreement')
    source = model['entry']
    entry = (base64.b64decode(source['before_payload'], validate=True)
             + base64.b85encode(compressed)
             + base64.b64decode(source['after_payload'], validate=True))
    transport_checked(entry, source['size'], entry_sha, 'pinned original entry')
    transport_require(source['sha256'] == entry_sha, 'entry identity agreement')
    return pack, entry, dict(
        member_checks=checks, checked_zip_members=len(checks),
        pack_members=pack_checks, checked_pack_members=len(pack_checks), npz_members=npz_count,
        encoder_zlib_version=model['zlib_runtime_version'],
        runtime_zlib_version=zlib.ZLIB_RUNTIME_VERSION,
        original_lzma_recipe='lzma.compress(pack, preset=6); exact compressed SHA required',
        pack_bytes=len(pack), pack_sha256=pack_sha, header_sha256=header_sha,
        original_compressed_bytes=len(compressed), original_compressed_sha256=compressed_sha,
        original_entry_bytes=len(entry), original_entry_sha256=entry_sha,
        model_sha256=model_sha, packed_sha256=packed_sha)
