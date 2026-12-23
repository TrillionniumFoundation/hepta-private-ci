"""Bounded lossless mathematical evidence packing; no source-code execution."""
import json
import time
import zlib

from a16_model_types import canonical, digest, need, sha

LOGICAL_CAP = 64*1024**2
STORED_CAP = 12*1024**2
PACKING = 'a16-canonical-mathematical-json-zlib-v1'


def pack_math(value):
    started = time.monotonic_ns()
    logical = canonical(value)
    need(0 < len(logical) <= LOGICAL_CAP, 'Complete mathematical record within its declared logical cap')
    encoded_at = time.monotonic_ns()
    stored = zlib.compress(logical, level=9)
    need(0 < len(stored) <= STORED_CAP, 'Complete lossless packet within its storage reservation')
    compressed_at = time.monotonic_ns()
    metadata = dict(schema=PACKING, compression='zlib-DEFLATE', compression_level=9,
        zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION, zlib_compile_version=zlib.ZLIB_VERSION,
        logical=dict(bytes=len(logical), sha256=sha(logical)),
        stored=dict(bytes=len(stored), sha256=sha(stored)),
        logical_limit=LOGICAL_CAP, stored_limit=STORED_CAP,
        fields_omitted=False, precision_changed=False, original_words_losslessly_preserved=True,
        stage_nanoseconds=dict(canonical_full_record=encoded_at-started,
            compression=compressed_at-encoded_at, complete_roundtrip_validation=0))
    decoded = unpack_math(stored, metadata)
    need(canonical(decoded) == logical, 'Entire canonical mathematical record round-trips before preservation')
    metadata['stage_nanoseconds']['complete_roundtrip_validation'] = time.monotonic_ns()-compressed_at
    return stored, metadata


def unpack_math(raw, metadata):
    need(type(raw) is bytes and 0 < len(raw) <= STORED_CAP
         and type(metadata) is dict and set(metadata) == {'schema','compression','compression_level',
             'zlib_runtime_version','zlib_compile_version','logical','stored','logical_limit','stored_limit','fields_omitted',
             'precision_changed','original_words_losslessly_preserved','stage_nanoseconds'}
         and metadata['schema'] == PACKING and metadata['compression'] == 'zlib-DEFLATE'
         and type(metadata['compression_level']) is int and metadata['compression_level'] == 9
         and all(type(metadata[key]) is str and 0 < len(metadata[key]) <= 80
                 for key in ('zlib_runtime_version','zlib_compile_version'))
         and metadata['logical_limit'] == LOGICAL_CAP and metadata['stored_limit'] == STORED_CAP
         and metadata['fields_omitted'] is False and metadata['precision_changed'] is False
         and metadata['original_words_losslessly_preserved'] is True, 'Explicit bounded lossless format')
    timing = metadata['stage_nanoseconds']
    need(type(timing) is dict and set(timing) == {'canonical_full_record','compression','complete_roundtrip_validation'}
         and all(type(value) is int and value >= 0 for value in timing.values()),
         'Recorded codec phases are distinct from mathematical and source-admission timing')
    for label, cap in (('logical',LOGICAL_CAP), ('stored',STORED_CAP)):
        item = metadata[label]
        need(type(item) is dict and set(item) == {'bytes','sha256'} and type(item['bytes']) is int
             and 0 < item['bytes'] <= cap and digest(item['sha256']), 'Exact complete packet identity')
    need(metadata['stored'] == dict(bytes=len(raw), sha256=sha(raw)), 'Stored original packet identity')
    decoder = zlib.decompressobj()
    logical = decoder.decompress(raw, LOGICAL_CAP+1)
    need(len(logical) <= LOGICAL_CAP and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail
         and metadata['logical'] == dict(bytes=len(logical), sha256=sha(logical)),
         'One complete bounded stream with no omitted or trailing original bytes')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'No duplicate canonical mathematical field')
            result[key] = value
        return result
    def reject_float(_value):
        raise ValueError('Mathematical packet has exact fractions/words, not JSON floating arithmetic')
    value = json.loads(logical, object_pairs_hook=pairs, parse_float=reject_float, parse_constant=reject_float)
    need(type(value) is dict and canonical(value) == logical, 'Exact canonical complete mathematical JSON')
    return value
