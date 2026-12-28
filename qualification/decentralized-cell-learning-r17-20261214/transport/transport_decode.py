"""Lossless nested-ZIP reconstruction; no experiment execution in this module."""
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


def transport_restore(packed, packed_sha, model_size, model_sha, bundle_sha, entry_sha):
    transport_require(0 < model_size <= 16000000, 'model size bound')
    transport_require(transport_sha(packed) == packed_sha, 'packed model sha256')
    decoder = lzma.LZMADecompressor(memlimit=256 * 1024 * 1024)
    raw_model = decoder.decompress(packed, max_length=model_size + 1)
    transport_require(decoder.eof and not decoder.unused_data, 'LZMA completeness')
    transport_checked(raw_model, model_size, model_sha, 'JSON model')
    model = json.loads(raw_model)
    transport_require(model['schema'] == 'hepta.r17.lossless-nested-zip.v1', 'model schema')
    checks = []
    bundle = transport_decode_node(model['bundle'], checks)
    transport_require(transport_sha(bundle) == bundle_sha, 'pinned original bundle sha256')
    source = model['entry']
    entry = (base64.b64decode(source['before_payload'], validate=True)
             + base64.b64encode(bundle)
             + base64.b64decode(source['after_payload'], validate=True))
    transport_checked(entry, source['size'], entry_sha, 'pinned original entry')
    transport_require(source['sha256'] == entry_sha, 'entry identity agreement')
    return bundle, entry, dict(member_checks=checks, checked_members=len(checks),
        encoder_zlib_version=model['zlib_runtime_version'], runtime_zlib_version=zlib.ZLIB_RUNTIME_VERSION,
        bundle_bytes=len(bundle), entry_bytes=len(entry), bundle_sha256=bundle_sha,
        entry_sha256=entry_sha, model_sha256=model_sha, packed_sha256=packed_sha)
