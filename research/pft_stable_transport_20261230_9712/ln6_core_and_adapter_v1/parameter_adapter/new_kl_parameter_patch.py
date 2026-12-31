"""Read only the externally pinned, newly produced KL three-row patch.

This narrow reader implements the frozen writer's three ZIP_STORED/NPY members.
It neither imports NumPy nor opens any prior V3/stage archive. No execution has
been admitted merely by creating this source.
"""
import binascii
import hashlib
import os
import struct

from checkpoint_layernorm import (
    digest, failed, increment, new_trace, open_regular, read_exact, read_piece,
    require, stamp, strict_json, CHECKPOINT_SHA256,
)

MANIFEST_CAP = 16384
PATCH_CAP = 3802
SOURCE_FREEZE_SHA256 = '641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1'
CAPSULE_PIN = {'bytes': 92818, 'sha256': '6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923'}
PARENT_HEAD_SHA256 = 'c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6'
PARENT_ROWS_SHA256 = 'c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab'
ROW_IDS_SHA256 = '63590eff9d42e916dfa709c74533bffac52436044056dafcb230a98096266da4'
ROWS = (0, 2502, 4797)
LAYOUT = (
    ('row_ids', '<i8', (3,), 24, 'int64'),
    ('rows', '<f4', (3, 128), 1536, 'float32'),
    ('original_rows', '<f4', (3, 128), 1536, 'float32'),
)


def sha_shape(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def validate_pin(pin, cap, exact_size=None):
    require(type(pin) is dict and set(pin) == {'bytes', 'sha256'} and
            type(pin['bytes']) is int and 0 < pin['bytes'] <= cap and sha_shape(pin['sha256']), 'EXTERNAL_FILE_PIN')
    require(exact_size is None or pin['bytes'] == exact_size, 'EXTERNAL_EXACT_SIZE')


def read_small(path, pin, cap, trace):
    trace = new_trace(trace, 'read_one_pinned_small_regular_file')
    fd = None
    try:
        validate_pin(pin, cap)
        fd, before = open_regular(path, pin['bytes'], trace)
        hasher = hashlib.sha256()
        trace['hash_attempted'] = 1
        raw = read_exact(fd, pin['bytes'], hasher, trace)
        require(read_piece(fd, 1, trace) == b'', 'SMALL_FILE_TRAILING_BYTES')
        trace['hash_returned'] = 1
        require(hasher.hexdigest() == pin['sha256'], 'SMALL_FILE_SHA256')
        trace['hash_validated'] = 1
        require(stamp(os.fstat(fd)) == stamp(before) == stamp(os.stat(path, follow_symlinks=False)),
                'SMALL_FILE_CHANGED_DURING_READ')
        trace['metadata_before_after_equal'] = True
        increment(trace, 'close_attempted')
        owned_fd, fd = fd, None
        os.close(owned_fd)
        increment(trace, 'close_returned')
        trace.update(status='completed', completed=1, phase='returned')
        return raw
    except BaseException as error:
        failed(trace, error)
        raise
    finally:
        if fd is not None:
            increment(trace, 'close_attempted')
            try:
                os.close(fd)
                increment(trace, 'close_returned')
            except OSError as cleanup_error:
                trace['cleanup_close_errno'] = cleanup_error.errno
                trace.update(status='failed', completed=0)


def validate_manifest(value, patch_pin, candidate_rows_pin):
    require(type(value) is dict and set(value) == {
        'schema', 'patch', 'parent_head_sha256', 'model_sha256', 'capsule_pin',
        'source_freeze_sha256', 'construction', 'new32_outputs_seen_at_freeze'}, 'KL_MANIFEST_FIELDS')
    require(value['schema'] == 'pft.pythia-kl-patch.v1' and
            value['parent_head_sha256'] == PARENT_HEAD_SHA256 and value['model_sha256'] == CHECKPOINT_SHA256 and
            value['capsule_pin'] == CAPSULE_PIN and value['source_freeze_sha256'] == SOURCE_FREEZE_SHA256,
            'NEW_KL_FIXED_LINEAGE')
    require(type(value['new32_outputs_seen_at_freeze']) is int and value['new32_outputs_seen_at_freeze'] == 0,
            'KL_FREEZE_PRECEDES_NEW32')
    construction = value['construction']
    require(type(construction) is dict and set(construction) == {'path', 'bytes', 'sha256'} and
            construction['path'] == 'CONSTRUCTION.private.json', 'CONSTRUCTION_IDENTITY_FIELDS')
    validate_pin({k: construction[k] for k in ('bytes', 'sha256')}, 524288)
    patch = value['patch']
    require(type(patch) is dict and set(patch) == {
        'path', 'bytes', 'sha256', 'arrays', 'raw_payload_bytes', 'header_and_zip_bytes', 'compression'},
        'PATCH_RECORD_FIELDS')
    require(patch['path'] == 'KL_PATCH.npz' and
            {k: patch[k] for k in ('bytes', 'sha256')} == patch_pin and
            type(patch['raw_payload_bytes']) is int and patch['raw_payload_bytes'] == 3096 and
            type(patch['header_and_zip_bytes']) is int and
            patch['header_and_zip_bytes'] == patch_pin['bytes'] - 3096 and
            0 < patch['header_and_zip_bytes'] <= 706 and patch['compression'] == 'ZIP_STORED',
            'PATCH_RECORD_IDENTITY_OR_FORMAT')
    require(type(patch['arrays']) is dict and set(patch['arrays']) == {x[0] for x in LAYOUT}, 'PATCH_ARRAY_ROSTER')
    hashes = {'row_ids': ROW_IDS_SHA256, 'rows': candidate_rows_pin['sha256'], 'original_rows': PARENT_ROWS_SHA256}
    for name, _, shape, size, dtype in LAYOUT:
        require(patch['arrays'][name] == {'shape': list(shape), 'dtype': dtype, 'bytes': size,
                                        'sha256': hashes[name]}, 'PATCH_ARRAY_IDENTITY')
    return patch


def canonical_npy_header(descr, shape):
    text = repr({'descr': descr, 'fortran_order': False, 'shape': shape}).encode('ascii')
    text += b' ' * ((-10-len(text)-1) % 16) + b'\n'
    require(10 + len(text) <= 128, 'FIXED_NPY_HEADER_BOUND')
    return b'\x93NUMPY\x01\x00' + struct.pack('<H', len(text)) + text


def parse_patch(raw, array_records, trace):
    require(type(raw) is bytes and 22 <= len(raw) <= PATCH_CAP, 'PATCH_BYTE_BOUND')
    end = struct.unpack_from('<IHHHHIIH', raw, len(raw)-22)
    require(end[0] == 0x06054b50 and end[1:5] == (0, 0, 3, 3) and end[7] == 0,
            'FIXED_ZIP_END_RECORD')
    cd_size, cd_start = end[5:7]
    require(cd_start + cd_size == len(raw)-22 and 0 < cd_start < len(raw)-22, 'ZIP_CENTRAL_EXTENT')
    local_cursor, central_cursor = 0, cd_start
    outputs = {}
    for name, descr, shape, payload_size, _ in LAYOUT:
        filename = (name + '.npy').encode('ascii')
        require(central_cursor + 46 + len(filename) <= len(raw)-22, 'ZIP_CENTRAL_TRUNCATED')
        c = struct.unpack_from('<IHHHHHHIIIHHHHHII', raw, central_cursor)
        require(c[0] == 0x02014b50 and c[2:7] == (20, 0, 0, 0, 33) and
                c[10:14] == (len(filename), 0, 0, 0) and c[16] == local_cursor,
                'ZIP_CENTRAL_FIELDS')
        require(raw[central_cursor+46:central_cursor+46+len(filename)] == filename, 'ZIP_CENTRAL_NAME')
        require(local_cursor + 30 + len(filename) <= cd_start, 'ZIP_LOCAL_TRUNCATED')
        h = struct.unpack_from('<IHHHHHIIIHH', raw, local_cursor)
        require(h[0] == 0x04034b50 and h[1:6] == (20, 0, 0, 0, 33) and
                h[6:9] == c[7:10] and h[9:11] == (len(filename), 0), 'ZIP_LOCAL_FIELDS')
        require(h[7] == h[8] and raw[local_cursor+30:local_cursor+30+len(filename)] == filename,
                'ZIP_STORED_SIZE_OR_NAME')
        begin = local_cursor + 30 + len(filename)
        finish = begin + h[7]
        require(finish <= cd_start, 'ZIP_MEMBER_OVERLAP')
        member = raw[begin:finish]
        require(binascii.crc32(member) == h[6], 'ZIP_MEMBER_CRC')
        header = canonical_npy_header(descr, shape)
        require(len(member) == len(header)+payload_size and member[:len(header)] == header,
                'CANONICAL_NPY_HEADER_OR_EXTENT')
        payload = member[len(header):]
        require(digest(payload) == array_records[name]['sha256'], 'PATCH_MEMBER_PAYLOAD_SHA256')
        if name == 'row_ids':
            require(payload == b''.join(x.to_bytes(8, 'little') for x in ROWS), 'EXACT_ROW_IDS')
        else:
            for offset in range(0, payload_size, 4):
                increment(trace, 'head_scalar_finiteness_attempted')
                require(((int.from_bytes(payload[offset:offset+4], 'little') >> 23) & 255) != 255,
                        'NONFINITE_HEAD_PARAMETER')
                increment(trace, 'head_scalar_finiteness_returned')
            outputs['candidate_rows_f32' if name == 'rows' else 'parent_rows_f32'] = payload
        increment(trace, 'zip_members_validated')
        increment(trace, 'npy_headers_validated')
        local_cursor, central_cursor = finish, central_cursor + 46 + len(filename)
    require(local_cursor == cd_start and central_cursor == len(raw)-22, 'ZIP_EXACT_NONOVERLAPPING_ROSTER')
    return outputs


def read_new_kl_patch(manifest_path, manifest_pin, patch_path, patch_pin, candidate_rows_pin, trace=None):
    trace = new_trace(trace, 'read_new_kl_candidate_parameters_only')
    try:
        validate_pin(manifest_pin, MANIFEST_CAP)
        validate_pin(patch_pin, PATCH_CAP)
        validate_pin(candidate_rows_pin, 1536, exact_size=1536)
        trace['manifest_io'] = {}
        manifest_raw = read_small(manifest_path, manifest_pin, MANIFEST_CAP, trace['manifest_io'])
        manifest = strict_json(manifest_raw)
        patch_record = validate_manifest(manifest, patch_pin, candidate_rows_pin)
        trace['manifest_lineage_validated'] = 1
        trace['patch_io'] = {}
        raw = read_small(patch_path, patch_pin, PATCH_CAP, trace['patch_io'])
        buffers = parse_patch(raw, patch_record['arrays'], trace)
        result = {'buffers': buffers, 'identities': {
            'parent_rows_f32': {'bytes': 1536, 'sha256': PARENT_ROWS_SHA256},
            'candidate_rows_f32': dict(candidate_rows_pin)},
            'manifest_pin': dict(manifest_pin), 'patch_pin': dict(patch_pin),
            'source_freeze_sha256': SOURCE_FREEZE_SHA256, 'capsule_pin': dict(CAPSULE_PIN),
            'parent_head_sha256': PARENT_HEAD_SHA256, 'checkpoint_sha256': CHECKPOINT_SHA256,
            'selected_candidate': 'new_KL_only', 'core_binding_created': False,
            'invariance_independently_verified': False}
        trace.update(status='completed', completed=1, phase='returned', output_parameter_bytes=3072)
        return result
    except BaseException as error:
        failed(trace, error)
        raise
