"""Pinned R17 ZIP model functions; no benchmark execution."""
import base64, io, struct, zipfile
from transport_decode import transport_require, transport_sha, transport_deflate, transport_decode_node


def b64(raw):
    return base64.b64encode(raw).decode('ascii')


def blob(raw):
    return dict(kind='blob', size=len(raw), sha256=transport_sha(raw), base64=b64(raw))


def zip_model(raw, rows, depth=0, path='bundle'):
    transport_require(depth <= 1, 'encoder recursion depth')
    parts, cursor = [], 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = sorted(archive.infolist(), key=lambda row: row.header_offset)
        transport_require(len(infos) == len({row.filename for row in infos}), 'duplicate ZIP names')
        for info in infos:
            offset = info.header_offset
            transport_require(raw[offset:offset+4] == b'PK\x03\x04', 'local header signature')
            transport_require(not info.flag_bits & 1 and info.compress_type in (0, 8), 'unsupported stream')
            name_length, extra_length = struct.unpack_from('<HH', raw, offset + 26)
            start = offset + 30 + name_length + extra_length
            end = start + info.compress_size
            transport_require(cursor <= start <= end <= len(raw), 'ZIP stream bounds')
            parts.append(dict(kind='literal', base64=b64(raw[cursor:start])))
            plain, stored = archive.read(info), raw[start:end]
            transport_require(len(plain) == info.file_size, 'ZIP plain size')
            matching = []
            if info.compress_type == 0:
                transport_require(plain == stored, 'stored ZIP mismatch')
                level = None
            else:
                matching = [level for level in range(1, 10)
                            if transport_deflate(plain, level) == stored]
                transport_require(bool(matching), 'no exact zlib raw-deflate level: ' + path + '/' + info.filename)
                level = matching[0]
            member_path = path + '/' + info.filename
            content = (zip_model(plain, rows, depth + 1, member_path)
                       if depth == 0 and info.filename.endswith('.npz') else blob(plain))
            parts.append(dict(kind='member', name=info.filename, method=info.compress_type,
                              level=level, plain_size=len(plain), plain_sha256=transport_sha(plain),
                              stored_size=len(stored), stored_sha256=transport_sha(stored), plain=content))
            rows.append(dict(path=member_path, method=info.compress_type, level=level,
                             matching_levels=matching, plain_bytes=len(plain), stored_bytes=len(stored),
                             plain_sha256=transport_sha(plain), stored_sha256=transport_sha(stored)))
            cursor = end
    parts.append(dict(kind='literal', base64=b64(raw[cursor:])))
    model = dict(kind='zip', size=len(raw), sha256=transport_sha(raw), parts=parts)
    checks = []
    transport_require(transport_decode_node(model, checks, path, depth) == raw, 'ZIP encoder byte roundtrip')
    return model
