"""Small new synthetic fixtures; never actual checkpoint/source replacement."""
import binascii
import copy
from hashlib import sha256
import io
import json
import struct
import warnings
import zipfile

import checkpoint_layernorm as checkpoint
import new_kl_parameter_patch as patch


def digest(raw):
    return sha256(raw).hexdigest()


def pin(raw):
    return {'bytes': len(raw), 'sha256': digest(raw)}


def json_bytes(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def words(values, width):
    return b''.join(x.to_bytes(width, 'little') for x in values)


HALF_ORACLE = (
    (0x0000, 0x00000000), (0x8000, 0x80000000),
    (0x0001, 0x33800000), (0x8001, 0xb3800000),
    (0x03ff, 0x387fc000), (0x83ff, 0xb87fc000),
    (0x0400, 0x38800000), (0x8400, 0xb8800000),
    (0x3c00, 0x3f800000), (0xbc00, 0xbf800000),
    (0x4000, 0x40000000), (0x3800, 0x3f000000),
    (0x7bff, 0x477fe000), (0xfbff, 0xc77fe000),
    (0x3555, 0x3eaaa000), (0x7bfe, 0x477fc000),
)
F32_FINITE = (0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x807fffff,
              0x00800000, 0x80800000, 0x3f800000, 0xbf800000,
              0x40000000, 0xc0000000, 0x7f7fffff, 0xff7fffff,
              0x3eaaa000, 0xbeaaa000)


def header_fixture(mixed=False):
    header = {'__metadata__': {'purpose': 'synthetic layout only'}}
    cursor = 0
    for i in range(74):
        header['synthetic_%03d' % i] = {'dtype': 'F16', 'shape': [1],
                                       'data_offsets': [cursor, cursor + 2]}
        cursor += 2
    for name, dtype in [('gpt_neox.final_layer_norm.weight', 'F16'),
                        ('gpt_neox.final_layer_norm.bias', 'F32' if mixed else 'F16')]:
        size = 512 if dtype == 'F32' else 256
        header[name] = {'dtype': dtype, 'shape': [128], 'data_offsets': [cursor, cursor + size]}
        cursor += size
    return header, cursor


def header_negative_cases():
    header, payload = header_fixture()
    cases = []
    def altered(label, code, change, extra_payload=0):
        value = copy.deepcopy(header)
        change(value)
        cases.append((label, code, json_bytes(value), payload + extra_payload))
    altered('count75', 'EXACT_TENSOR_ROSTER_COUNT', lambda x: x.pop('synthetic_073'))
    raw = json_bytes(header)
    duplicate = raw[:-1] + b',"synthetic_000":' + json_bytes(header['synthetic_000']) + b'}'
    cases.append(('duplicate_top_key', 'JSON_DUPLICATE_KEY', duplicate, payload))
    nested = raw.replace(b'"dtype":"F16"', b'"dtype":"F16","dtype":"F32"', 1)
    cases.append(('duplicate_nested_key', 'JSON_DUPLICATE_KEY', nested, payload))
    altered('unknown_tensor_field', 'TENSOR_FIELDS', lambda x: x['synthetic_000'].update(extra=0))
    altered('BF16_dtype', 'FROZEN_DTYPE_SET', lambda x: x['synthetic_000'].update(dtype='BF16'))
    altered('rank9', 'TENSOR_RANK_CAP', lambda x: x['synthetic_000'].update(shape=[1] * 9))
    altered('bool_dimension', 'TENSOR_DIMENSION', lambda x: x['synthetic_000'].update(shape=[True]))
    altered('overlap', 'PAYLOAD_OVERLAP_OR_HOLE',
            lambda x: x['synthetic_001'].update(data_offsets=[0, 2]))
    def hole(x):
        item = x['gpt_neox.final_layer_norm.bias']
        item['data_offsets'] = [n + 1 for n in item['data_offsets']]
    altered('hole', 'PAYLOAD_OVERLAP_OR_HOLE', hole, 1)
    cases.append(('trailing_payload', 'PAYLOAD_TRAILING_BYTES', raw, payload + 1))
    altered('extent_size', 'TENSOR_EXTENT_SIZE', lambda x: x['synthetic_000'].update(shape=[2]))
    altered('same_volume_wrong_LN_shape', 'LAYERNORM_TARGET_SHAPE',
            lambda x: x['gpt_neox.final_layer_norm.weight'].update(shape=[64, 2]))
    altered('float_dimension', 'JSON_FLOAT_OR_CONSTANT_NOT_ALLOWED',
            lambda x: x['synthetic_000'].update(shape=[1.0]))
    altered('metadata_nonstring', 'HEADER_METADATA', lambda x: x['__metadata__'].update(bad=1))
    return cases


def fixture_npy(name, payload):
    text = (b"{'descr': '<i8', 'fortran_order': False, 'shape': (3,)}" if name == 'row_ids'
            else b"{'descr': '<f4', 'fortran_order': False, 'shape': (3, 128)}")
    padding = b''
    while (10 + len(text) + len(padding) + 1) % 16:
        padding += b' '
    header = text + padding + b'\n'
    return b'\x93NUMPY\x01\x00' + struct.pack('<H', len(header)) + header + payload


def patch_fixture(signed_zero=False, duplicate_second=False):
    payloads = {'row_ids': words((0, 2502, 4797), 8),
                'rows': words(([0x80000000, 0] if signed_zero else [1, 0x80000001]) * 192, 4),
                'original_rows': bytes(1536)}
    records = {name: {'shape': [3] if name == 'row_ids' else [3, 128],
                      'dtype': 'int64' if name == 'row_ids' else 'float32', **pin(payload)}
               for name, payload in payloads.items()}
    members = {name: fixture_npy(name, raw) for name, raw in payloads.items()}
    stream = io.BytesIO()
    names = list(members)
    filenames = [('row_ids' if duplicate_second and i == 1 else name) + '.npy'
                 for i, name in enumerate(names)]
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Duplicate name:', category=UserWarning)
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for name, filename in zip(names, filenames):
                info = zipfile.ZipInfo(filename, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.extra = info.comment = b''
                archive.writestr(info, members[name])
    raw = stream.getvalue()
    metadata, cursor = {}, 0
    for name, filename in zip(names, filenames):
        start = cursor + 30 + len(filename)
        metadata[name] = {'local': cursor, 'member_start': start,
                          'member_end': start + len(members[name]),
                          'payload_start': start + len(members[name]) - len(payloads[name])}
        cursor = start + len(members[name])
    central_start = cursor
    for name, filename in zip(names, filenames):
        metadata[name]['central'] = cursor
        cursor += 46 + len(filename)
    assert cursor + 22 == len(raw)
    return raw, records, metadata, payloads, central_start


def repair_crc(raw, entry):
    value = bytearray(raw)
    crc = binascii.crc32(value[entry['member_start']:entry['member_end']])
    struct.pack_into('<I', value, entry['local'] + 14, crc)
    struct.pack_into('<I', value, entry['central'] + 16, crc)
    return bytes(value)


def payload_sha_after(raw, records, name, entry):
    result = copy.deepcopy(records)
    result[name]['sha256'] = digest(raw[entry['payload_start']:entry['member_end']])
    return result


def negative_manifest(raw_patch, records):
    """Deliberately impossible actual parent payload identity; never admitted."""
    value = {'schema': 'pft.pythia-kl-patch.v1',
             'patch': {'path': 'KL_PATCH.npz', **pin(raw_patch), 'arrays': copy.deepcopy(records),
                       'raw_payload_bytes': 3096, 'header_and_zip_bytes': len(raw_patch) - 3096,
                       'compression': 'ZIP_STORED'},
             'parent_head_sha256': patch.PARENT_HEAD_SHA256,
             'model_sha256': checkpoint.CHECKPOINT_SHA256,
             'capsule_pin': copy.deepcopy(patch.CAPSULE_PIN),
             'source_freeze_sha256': patch.SOURCE_FREEZE_SHA256,
             'construction': {'path': 'CONSTRUCTION.private.json', 'bytes': 1,
                              'sha256': digest(b'SYNTHETIC_NOT_ACTUAL')},
             'new32_outputs_seen_at_freeze': 0}
    assert value['patch']['arrays']['original_rows']['sha256'] != patch.PARENT_ROWS_SHA256
    return value


def patch_negative_cases():
    raw, records, meta, _, cd = patch_fixture()
    first, second = meta['row_ids'], meta['rows']
    cases = []
    def changed(label, code, mutate):
        value = bytearray(raw)
        mutate(value)
        cases.append((label, code, bytes(value), copy.deepcopy(records)))
    changed('end_signature', 'FIXED_ZIP_END_RECORD',
            lambda x: struct.pack_into('<I', x, len(x) - 22, 0))
    def count2(x):
        struct.pack_into('<HH', x, len(x) - 22 + 8, 2, 2)
    changed('end_count', 'FIXED_ZIP_END_RECORD', count2)
    changed('central_flags', 'ZIP_CENTRAL_FIELDS',
            lambda x: struct.pack_into('<H', x, first['central'] + 8, 1))
    changed('local_name', 'ZIP_STORED_SIZE_OR_NAME',
            lambda x: x.__setitem__(first['local'] + 30, ord('X')))
    changed('central_local_offset', 'ZIP_CENTRAL_FIELDS',
            lambda x: struct.pack_into('<I', x, first['central'] + 42, 1))
    def stored_size(x):
        old = second['member_end'] - second['member_start']
        struct.pack_into('<I', x, second['local'] + 22, old + 1)
        struct.pack_into('<I', x, second['central'] + 24, old + 1)
    changed('stored_size_disagreement', 'ZIP_STORED_SIZE_OR_NAME', stored_size)
    changed('central_extra', 'ZIP_CENTRAL_FIELDS',
            lambda x: struct.pack_into('<H', x, first['central'] + 30, 1))
    changed('member_crc', 'ZIP_MEMBER_CRC',
            lambda x: x.__setitem__(second['payload_start'], x[second['payload_start']] ^ 1))
    value = bytearray(raw)
    at = value.find(b"'<f4'", second['member_start'], second['payload_start'])
    assert at >= 0
    value[at + 1] = ord('>')
    cases.append(('wrong_NPY_endianness', 'CANONICAL_NPY_HEADER_OR_EXTENT',
                  repair_crc(value, second), copy.deepcopy(records)))
    wrong = copy.deepcopy(records)
    wrong['rows']['sha256'] = '0' * 64
    cases.append(('payload_sha', 'PATCH_MEMBER_PAYLOAD_SHA256', raw, wrong))
    value = bytearray(raw)
    struct.pack_into('<q', value, first['payload_start'], 1)
    value = repair_crc(value, first)
    cases.append(('row_ID_changed', 'EXACT_ROW_IDS', value,
                  payload_sha_after(value, records, 'row_ids', first)))
    value = bytearray(raw)
    struct.pack_into('<I', value, second['payload_start'], 0x7f800000)
    value = repair_crc(value, second)
    cases.append(('head_nonfinite_after_valid_CRC_SHA', 'NONFINITE_HEAD_PARAMETER', value,
                  payload_sha_after(value, records, 'rows', second)))
    value = bytearray(raw[:cd] + b'!' + raw[cd:])
    struct.pack_into('<I', value, len(value) - 22 + 16, cd + 1)
    cases.append(('gap_before_central', 'ZIP_EXACT_NONOVERLAPPING_ROSTER', bytes(value),
                  copy.deepcopy(records)))
    duplicate, dup_records, _, _, _ = patch_fixture(duplicate_second=True)
    cases.append(('duplicate_member', 'ZIP_CENTRAL_FIELDS', duplicate, dup_records))
    return cases
