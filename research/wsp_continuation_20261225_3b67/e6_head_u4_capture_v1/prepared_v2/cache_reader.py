"""Standard-library NPZ reader: decode only parent4 and hidden49 NPY members."""
import ast
import io
import struct
import zipfile
from evidence_io import require as need

NPZ_NAMES = {'hidden49.npy', 'parent4.npy', 'e6_actions.npy', 'physical_index.npy',
             'phi53.npy', 'target_residual3.npy', 'legal_target_mask.npy'}


def matrix_npy(raw, columns):
    need(type(raw) is bytes and type(columns) is int and columns in (4, 49), 'MATRIX_ARGUMENT')
    need(len(raw) >= 10 and raw[:8] == b'\x93NUMPY\x01\x00', 'NPY_V1')
    length = struct.unpack('<H', raw[8:10])[0]
    need(0 < length <= 4096 and 10 + length <= len(raw) and (10 + length) % 16 == 0, 'NPY_HEADER_EXTENT')
    header_raw = raw[10:10 + length]
    need(header_raw.endswith(b'\n'), 'NPY_HEADER_NEWLINE')
    try:
        header = ast.literal_eval(header_raw.decode('ascii'))
    except (ValueError, SyntaxError, UnicodeError) as error:
        raise ValueError('NPY_LITERAL') from error
    need(type(header) is dict and set(header) == {'descr', 'fortran_order', 'shape'}
         and header['descr'] == '<f8' and header['fortran_order'] is False, 'F64_C_MATRIX')
    shape = header['shape']
    need(type(shape) is tuple and len(shape) == 2 and all(type(n) is int for n in shape)
         and 1 <= shape[0] <= 5461 and shape[1] == columns, 'NPY_SHAPE')
    data = raw[10 + length:]
    need(len(data) == shape[0] * columns * 8, 'NPY_EXACT_PAYLOAD')
    return shape[0], data


def selected_rows(npz_raw, physical_ids, counts):
    need(type(npz_raw) is bytes and len(npz_raw) <= 16 << 20, 'NPZ_SOURCE_CAP')
    need(type(physical_ids) is list and 1 <= len(physical_ids) <= 1386
         and all(type(i) is int and i >= 0 for i in physical_ids)
         and physical_ids == sorted(set(physical_ids)), 'POSITIVE_PHYSICAL_IDS')
    with zipfile.ZipFile(io.BytesIO(npz_raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == 7 and {entry.filename for entry in infos} == NPZ_NAMES, 'EXACT_NPZ_MEMBER_SET')
        need(all(not entry.is_dir() and not (entry.flag_bits & 1) for entry in infos), 'PLAIN_NPZ')
        arrays = {}
        for name, columns in (('parent4.npy', 4), ('hidden49.npy', 49)):
            info = archive.getinfo(name)
            need(info.file_size <= 5461 * columns * 8 + 4106, 'NPY_MEMBER_CAP')
            raw = archive.read(name)
            arrays[name] = matrix_npy(raw, columns)
            counts['npy_members_decoded'] += 1
            counts['npy_decompressed_bytes'] += len(raw)
    counts['npz_containers_opened'] += 1
    n, parent = arrays['parent4.npy']; n_hidden, features = arrays['hidden49.npy']
    need(n == n_hidden and physical_ids[-1] < n, 'SAME_PHYSICAL_AXIS')
    counts['cached_physical_rows_in_headers'] += n
    counts['physical_rows_selected'] += len(physical_ids)
    return {i: {'parent4': parent[i * 32:(i + 1) * 32],
                'hidden49': features[i * 392:(i + 1) * 392]} for i in physical_ids}
