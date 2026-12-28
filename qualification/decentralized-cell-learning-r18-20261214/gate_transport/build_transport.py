"""Build exact compact transport; never execute the original benchmark entry."""
import argparse
import ast
import base64
import json
import lzma
from pathlib import Path
import time
import zlib

from transport_decode import (transport_checked, transport_original_lzma,
                              transport_require, transport_restore, transport_sha)
from zip_encode import b64, blob, zip_model

HERE = Path(__file__).resolve().parent
PACK_SHA = 'cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4'
HEADER_SHA = 'b6adc3f880a164621e182bc9806b01df34b0a2a2024948fa529c5c5d6d2808b8'
COMPRESSED_SHA = '769ea85d66a55e7a10fea72fd63f5448614ccef84f772851727b02383b3f7b59'
ENTRY_SHA = 'bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de'
PERFORMANCE_SHA = '6191bf3a27568a94ec7da9b2b26ad4b777b830fd1bec97acfa4ebd73a5ff5b63'


def write_new(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)


def check_frozen():
    manifest = json.loads((HERE / 'SOURCE_MANIFEST.json').read_bytes())
    for name, expected in manifest['files'].items():
        transport_checked((HERE / name).read_bytes(), expected['bytes'],
                          expected['sha256'], 'frozen source ' + name)
    inputs = json.loads((HERE / 'INPUTS.json').read_bytes())
    for name, expected in inputs['files'].items():
        transport_checked((HERE.parent / name).read_bytes(), expected['bytes'],
                          expected['sha256'], 'pinned input ' + name)
    return manifest, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    transport_require(not args.output.exists(), 'create-only build directory')
    started, cpu = time.perf_counter(), time.process_time()
    check_frozen()
    inputs = HERE.parent / 'r18_gate_performance' / 'transport_inputs'
    original_pack = (inputs / 'original_input.pack').read_bytes()
    original_entry = (inputs / 'oversize_entry.data').read_bytes()
    header = (inputs / 'member_manifest.json').read_bytes()
    transport_checked(original_pack, 383420, PACK_SHA, 'original pack')
    transport_checked(original_entry, 293995, ENTRY_SHA, 'original entry')
    transport_checked(header, 4224, HEADER_SHA, 'original header')
    header_size = int.from_bytes(original_pack[:8], 'little')
    transport_require(header_size == len(header)
                      and original_pack[8:8+header_size] == header, 'literal pack header')
    manifest = json.loads(header)
    transport_require(manifest['performance_manifest_sha256'] == PERFORMANCE_SHA,
                      'original performance manifest')
    transport_require(len(manifest['files']) == 32, 'original member count')
    constants = {}
    for node in ast.parse(original_entry).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('PACK_SHA', 'PACK_BYTES', 'MEMBER_MANIFEST_SHA', 'COMPRESSED_SHA', 'PAYLOAD'):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    transport_require(constants['PACK_SHA'] == PACK_SHA and constants['PACK_BYTES'] == len(original_pack)
                      and constants['MEMBER_MANIFEST_SHA'] == HEADER_SHA
                      and constants['COMPRESSED_SHA'] == COMPRESSED_SHA, 'entry constant identities')
    original_compressed = base64.b85decode(constants['PAYLOAD'])
    transport_require(transport_sha(original_compressed) == COMPRESSED_SHA, 'original payload identity')
    transport_require(transport_original_lzma(original_pack) == original_compressed,
                      'local original LZMA byte compatibility')
    payload = constants['PAYLOAD'].encode('ascii')
    transport_require(original_entry.count(payload) == 1, 'one original payload literal')
    before, after = original_entry.split(payload)
    transport_require(before.endswith(b"PAYLOAD='") and after.startswith(b"'\n"), 'payload framing')
    rows, members, offset, npz_count = [], [], 8 + header_size, 0
    for record in manifest['files']:
        name, size = record['path'], record['bytes']
        data = original_pack[offset:offset+size]
        offset += size
        transport_checked(data, size, record['sha256'], 'original member ' + name)
        is_npz = name.endswith('.npz')
        npz_count += int(is_npz)
        node = zip_model(data, rows, path=name) if is_npz else blob(data)
        members.append(dict(path=name, node=node))
    transport_require(offset == len(original_pack) and npz_count == 3, 'original pack extents')
    model = dict(
        schema='hepta.r18.lossless-pack-npz.v1', zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
        pack=dict(prefix=b64(original_pack[:8+header_size]), files=members,
                  size=len(original_pack), sha256=PACK_SHA),
        original_compressed_sha256=COMPRESSED_SHA,
        entry=dict(size=len(original_entry), sha256=ENTRY_SHA,
                   before_payload=b64(before), after_payload=b64(after)))
    raw_model = json.dumps(model, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    packed = lzma.compress(raw_model, format=lzma.FORMAT_XZ, check=lzma.CHECK_SHA256, preset=9)
    packed_sha, model_sha = transport_sha(packed), transport_sha(raw_model)
    restored_pack, restored_entry, identities = transport_restore(
        packed, packed_sha, len(raw_model), model_sha, PACK_SHA, HEADER_SHA, COMPRESSED_SHA, ENTRY_SHA)
    transport_require(restored_pack == original_pack, 'full original pack equality')
    transport_require(restored_entry == original_entry, 'full original entry equality')
    values = dict(TRANSPORT_MODEL_B85=base64.b85encode(packed).decode('ascii'),
                  TRANSPORT_PACKED_SHA=packed_sha, TRANSPORT_MODEL_SIZE=len(raw_model),
                  TRANSPORT_MODEL_SHA=model_sha, TRANSPORT_PACK_SHA=PACK_SHA,
                  TRANSPORT_HEADER_SHA=HEADER_SHA, TRANSPORT_COMPRESSED_SHA=COMPRESSED_SHA,
                  TRANSPORT_ENTRY_SHA=ENTRY_SHA)
    source = ("import time as _transport_clock\n"
              "_transport_wall_start = _transport_clock.perf_counter()\n"
              "_transport_cpu_start = _transport_clock.process_time()\n"
              + ''.join(name + ' = ' + repr(value) + '\n' for name, value in values.items())
              + (HERE / 'transport_decode.py').read_text() + '\n'
              + (HERE / 'wrapper_tail.py').read_text()).encode()
    compile(source, 'gate_compact_task.py', 'exec')
    passed = len(source) <= 262144
    args.output.mkdir()
    write_new(args.output / 'model.json.xz', packed)
    write_new(args.output / 'gate_compact_task.py', source)
    report = dict(
        schema='hepta.r18.gate-compact-transport-build.v1',
        input_pack_bytes=len(original_pack), input_pack_sha256=PACK_SHA,
        input_entry_bytes=len(original_entry), input_entry_sha256=ENTRY_SHA,
        original_compressed_sha256=COMPRESSED_SHA, header_sha256=HEADER_SHA,
        model_json_bytes=len(raw_model), model_json_sha256=model_sha,
        packed_bytes=len(packed), packed_sha256=packed_sha,
        generated_entry_bytes=len(source), generated_entry_sha256=transport_sha(source),
        colab_source_limit_bytes=262144, source_limit_passed=passed,
        original_pack_exactly_equal=True, original_entry_exactly_equal=True,
        checked_pack_members=identities['checked_pack_members'], npz_members=npz_count,
        checked_zip_members=identities['checked_zip_members'], zip_members=rows,
        encoder_zlib_version=zlib.ZLIB_RUNTIME_VERSION,
        source_manifest_sha256=transport_sha((HERE / 'SOURCE_MANIFEST.json').read_bytes()),
        build_self_cpu_seconds=time.process_time()-cpu, build_wall_seconds=time.perf_counter()-started,
        experiment_executed=False, remote_task_started=False)
    write_new(args.output / 'build_report.json', (json.dumps(report, indent=2, sort_keys=True)+'\n').encode())
    print(json.dumps({key: value for key, value in report.items() if key != 'zip_members'}, sort_keys=True))
    transport_require(passed, 'Colab UTF-8 source size limit exceeded; rejected build retained')


if __name__ == '__main__':
    main()
