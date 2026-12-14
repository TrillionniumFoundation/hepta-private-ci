"""Build transport encoding without changing a byte of the original experiment."""
import argparse
import base64
import io
import json
import lzma
from pathlib import Path
import struct
import time
import zipfile
import zlib

from transport_decode import (transport_checked, transport_decode_node,
                              transport_deflate, transport_restore,
                              transport_require, transport_sha)

HERE = Path(__file__).resolve().parent
BUNDLE_SHA = '2a20b5294be705bd907adf34e4d3f3cce7e4a068a1f76e2e39db500c1400bde3'
ENTRY_SHA = '439f159317edad96c7c242b85dc5a54374c5a27be7619889eddba34735c2a3ec'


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


def write_new(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--entry', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    transport_require(not args.output.exists(), 'create-only output directory')
    started, cpu = time.perf_counter(), time.process_time()
    original_bundle, original_entry = args.bundle.read_bytes(), args.entry.read_bytes()
    transport_checked(original_bundle, 293795, BUNDLE_SHA, 'pinned input bundle')
    transport_checked(original_entry, 395440, ENTRY_SHA, 'pinned input entry')
    payload = base64.b64encode(original_bundle)
    transport_require(original_entry.count(payload) == 1, 'one literal original payload')
    before, after = original_entry.split(payload)
    transport_require(before.endswith(b"PAYLOAD = '") and after.startswith(b"'\n"), 'payload framing')
    rows = []
    model = dict(schema='hepta.r17.lossless-nested-zip.v1',
        zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
        bundle=zip_model(original_bundle, rows),
        entry=dict(size=len(original_entry), sha256=ENTRY_SHA,
                   before_payload=b64(before), after_payload=b64(after)))
    raw_model = json.dumps(model, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('utf-8')
    packed = lzma.compress(raw_model, format=lzma.FORMAT_XZ, check=lzma.CHECK_SHA256, preset=9)
    packed_sha, model_sha = transport_sha(packed), transport_sha(raw_model)
    restored_bundle, restored_entry, checks = transport_restore(
        packed, packed_sha, len(raw_model), model_sha, BUNDLE_SHA, ENTRY_SHA)
    transport_require(restored_bundle == original_bundle, 'full original ZIP equality')
    transport_require(restored_entry == original_entry, 'full original source equality')
    source = ("import time as _transport_clock\n"
              "_transport_wall_start = _transport_clock.perf_counter()\n"
              "_transport_cpu_start = _transport_clock.process_time()\n"
              + 'TRANSPORT_MODEL_B85 = ' + repr(base64.b85encode(packed).decode('ascii')) + '\n'
              + 'TRANSPORT_PACKED_SHA = ' + repr(packed_sha) + '\n'
              + 'TRANSPORT_MODEL_SIZE = ' + repr(len(raw_model)) + '\n'
              + 'TRANSPORT_MODEL_SHA = ' + repr(model_sha) + '\n'
              + 'TRANSPORT_BUNDLE_SHA = ' + repr(BUNDLE_SHA) + '\n'
              + 'TRANSPORT_ENTRY_SHA = ' + repr(ENTRY_SHA) + '\n'
              + (HERE / 'transport_decode.py').read_text() + '\n'
              + (HERE / 'wrapper_tail.py').read_text()).encode('utf-8')
    compile(source, 'direct_transport_task.py', 'exec')
    transport_require(len(source) <= 262144, 'Colab UTF-8 source size limit exceeded')
    args.output.mkdir()
    write_new(args.output / 'model.json.xz', packed)
    write_new(args.output / 'direct_transport_task.py', source)
    report = dict(schema='hepta.r17.lossless-transport-build.v1',
        input_bundle_bytes=len(original_bundle), input_bundle_sha256=BUNDLE_SHA,
        input_entry_bytes=len(original_entry), input_entry_sha256=ENTRY_SHA,
        model_json_bytes=len(raw_model), model_json_sha256=model_sha,
        packed_bytes=len(packed), packed_sha256=packed_sha,
        generated_entry_bytes=len(source), generated_entry_sha256=transport_sha(source),
        colab_source_limit_bytes=262144, source_limit_passed=True,
        original_bundle_exactly_equal=True, original_entry_exactly_equal=True,
        checked_members=checks['checked_members'], members=rows,
        encoder_zlib_version=zlib.ZLIB_RUNTIME_VERSION,
        decoder_source_sha256=transport_sha((HERE / 'transport_decode.py').read_bytes()),
        wrapper_tail_sha256=transport_sha((HERE / 'wrapper_tail.py').read_bytes()),
        build_self_cpu_seconds=time.process_time()-cpu, build_wall_seconds=time.perf_counter()-started,
        experiment_executed=False, remote_task_started=False)
    write_new(args.output / 'build_report.json', (json.dumps(report, indent=2, sort_keys=True)+'\n').encode())
    print(json.dumps({key: value for key, value in report.items() if key != 'members'}, sort_keys=True))


if __name__ == '__main__':
    main()
