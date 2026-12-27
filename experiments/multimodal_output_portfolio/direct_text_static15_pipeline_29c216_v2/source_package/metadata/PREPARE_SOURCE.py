"""Fixed create-only source/data-word installation and AST-only preparation."""
from pathlib import Path, PurePosixPath
import ast
import base64
import gzip
import hashlib
import io
import json
import os
import re
import resource
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v2')
SOURCE_SHA = '833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c'
PACKET_SHA = '0bf4394c4a9d3e5638d3dcdb21e668dcc97c09aedabd8c0ae9c629a940d9e7df'
PACKET_BYTES = 2852449
GZIP_SHA = '7c9a20b122be734a78c5ed9a777a84e83486676cd83424528a5f878853de0a29'
GZIP_BYTES = 672812
EXPECTED_FILES = 149
EXPECTED_AST = 83
STARTED = time.monotonic()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded():
    require(time.monotonic() - STARTED <= 90, 'Source-only cooperative90-second cap')


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, cap):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_size <= cap and st.st_nlink == 1,
            'Bounded regular single-link source original')
    with path.open('rb') as f:
        raw = f.read(cap + 1)
        require(len(raw) == st.st_size and len(raw) <= cap and not f.read(1), 'Complete source read')
    return raw


def write(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    syncdir(path.parent)
    require(read(path, 16 << 20) == raw, 'Whole create-only bytes readback')
    return pin(raw)


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Unique JSON keys')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def relative(name):
    p = PurePosixPath(name)
    require(type(name) is str and not p.is_absolute() and str(p) == name
            and all(x not in ('', '.', '..') for x in name.split('/'))
            and '\\' not in name and '\x00' not in name and len(p.parts) <= 8,
            'Exact relative source member')
    return p


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    job = os.environ.get('HEPTA_RUNTIME_JOB_ID')
    require(type(job) is str and re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is not None,
            'Actual original normal identity')
    wire_raw = sys.stdin.buffer.read((1 << 20) + 1)
    require(len(wire_raw) <= 1 << 20, 'One bounded stdin source packet')
    wire = parse(wire_raw)
    require(set(wire) == {'schema', 'packet_gzip_base64', 'preparer_utf8'}, 'Exact install envelope')
    require(wire['schema'] == 'ndu.direct-text.fixed-static15.source-install-wire.v1', 'Install schema')
    packed = base64.b64decode(wire['packet_gzip_base64'], validate=True)
    require(pin(packed) == {'bytes': GZIP_BYTES, 'sha256': GZIP_SHA}, 'Frozen compressed packet')
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
        raw = f.read(PACKET_BYTES + 1)
        require(len(raw) == PACKET_BYTES and not f.read(1), 'Bounded complete decompression/EOF')
    require(pin(raw)['sha256'] == PACKET_SHA, 'Frozen packet whole SHA')
    packet = parse(raw)
    require(packet['schema'] == 'ndu.direct-text.fixed-static15.source-packet.v1'
            and packet['runtime_root'] == str(ROOT), 'One exact task namespace')
    files = packet['files']
    require(type(files) is dict and len(files) == EXPECTED_FILES, 'Every source/data original')
    decoded = {}
    for name, value in files.items():
        bounded()
        relative(name)
        require(set(value) == {'bytes', 'sha256', 'base64'}, 'Exact member descriptor')
        body = base64.b64decode(value['base64'], validate=True)
        require(len(body) <= 2 << 20 and pin(body) == {k: value[k] for k in ('bytes', 'sha256')},
                'Complete actual source/data member bytes')
        decoded[name] = body
    require(sum(len(x) for x in decoded.values()) <= 4 << 20, 'Aggregate source/data four-MiB cap')
    mfraw = decoded['SOURCE_MANIFEST.json']
    require(pin(mfraw)['sha256'] == SOURCE_SHA, 'Exact science manifest')
    mf = parse(mfraw)
    require(mf['schema'] == 'ndu.direct-text.fixed-static15.source-manifest.v1', 'Source manifest schema')
    require(set(decoded) == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'Manifest complete namespace')
    for name, value in mf['files'].items():
        require(pin(decoded[name]) == value, 'Manifest member original identity')
    require(ROOT.parent.is_dir() and ROOT.parent.stat().st_uid == os.geteuid(), 'Existing owned parent')
    require(all(not p.is_symlink() for p in (ROOT, *ROOT.parents)), 'No ancestor symlink')
    ROOT.mkdir(mode=0o700, exist_ok=False)
    syncdir(ROOT.parent)
    source = ROOT / 'source'
    source.mkdir(mode=0o700, exist_ok=False)
    output = ROOT / 'source_preparation_v2'
    output.mkdir(mode=0o700, exist_ok=False)
    syncdir(ROOT)
    written = []
    checked = {}
    archive_pin = None
    try:
        write(output / 'WIRE_REQUEST.original.json', wire_raw)
        write(output / 'PREPARER.original.py', wire['preparer_utf8'].encode())
        write(output / 'SOURCE_PACKET.original.json', raw)
        for name in sorted(decoded):
            bounded()
            destination = source / name
            for parent in reversed(destination.parents):
                if parent == source or source in parent.parents:
                    if not parent.exists():
                        parent.mkdir(mode=0o700, exist_ok=False)
                        syncdir(parent.parent)
                    require(parent.is_dir() and not parent.is_symlink(), 'Owned source namespace')
            write(destination, decoded[name])
            written.append(name)
        python_files = []
        for name in sorted(decoded):
            bounded()
            body = read(source / name, 2 << 20)
            require(body == decoded[name], 'Full source readback against original packet')
            checked[name] = pin(body)
            if name.endswith('.py'):
                tree = ast.parse(body, filename=str(source / name))
                compile(tree, str(source / name), 'exec', dont_inherit=True)
                python_files.append(name)
        require(len(python_files) == EXPECTED_AST, 'Exact AST/compile-only closure')
        write(output / 'SOURCE_AFTER.json', compact(checked))
        write(output / 'STATIC_REPORT.json', compact({'passed': True, 'normal_job': job,
            'source_manifest_sha256': SOURCE_SHA, 'source_files': len(checked),
            'AST_compile_only': python_files, 'candidate_imports': 0,
            'model_codec_target_native_or_scientific_calls': 0,
            'external_runtime_input_files_opened': 0, 'no_automatic_retry': True}))
        members = {'source/' + name: pin(decoded[name]) for name in sorted(decoded)}
        for p in sorted(output.iterdir()):
            members['source_preparation_v2/' + p.name] = pin(read(p, 16 << 20))
        write(output / 'FILE_MANIFEST.json', compact({'files': members}))
        members['source_preparation_v2/FILE_MANIFEST.json'] = pin(read(output / 'FILE_MANIFEST.json', 1 << 20))
        archive = ROOT / 'SOURCE_PREPARATION.original.zip'
        with archive.open('xb') as f:
            with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
                for name in sorted(members):
                    bounded()
                    z.write(ROOT / name, name)
            f.flush()
            os.fsync(f.fileno())
        syncdir(ROOT)
        archive_pin = pin(read(archive, 16 << 20))
        with zipfile.ZipFile(archive) as z:
            require(z.namelist() == sorted(members), 'Every static ZIP member exactly once')
            for info in z.infolist():
                bounded()
                require(not info.is_dir() and not info.flag_bits & 1, 'Plain original ZIP member')
                digest = hashlib.sha256()
                total = 0
                with z.open(info) as f:
                    while True:
                        part = f.read(1 << 16)
                        if not part:
                            break
                        total += len(part)
                        require(total <= members[info.filename]['bytes'], 'Bounded whole member')
                        digest.update(part)
                require({'bytes': total, 'sha256': digest.hexdigest()} == members[info.filename],
                        'Every complete original member SHA/CRC/EOF')
        process = {'passed': True, 'normal_job': job, 'source_manifest_sha256': SOURCE_SHA,
            'source_files': len(written), 'AST_compile_only': len(python_files),
            'archive': archive_pin, 'archive_members': len(members),
            'complete_member_SHA_CRC_EOF': True, 'wall_seconds': time.monotonic() - STARTED,
            'candidate_imports': 0, 'model_codec_native_target_calls': 0,
            'external_runtime_inputs_opened': 0, 'no_automatic_retry': True}
        write(output / 'PROCESS.json', compact(process))
        print(json.dumps(process, sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        result = {'passed': False, 'normal_job': job, 'error': repr(error),
            'traceback': traceback.format_exc(), 'written': written, 'checked': checked,
            'archive': archive_pin, 'wall_seconds': time.monotonic() - STARTED,
            'candidate_imports': 0, 'scientific_calls': 0, 'no_automatic_retry': True}
        try:
            write(output / 'FAILURE.json', compact(result))
        except BaseException as final_error:
            result['failure_record_error'] = repr(final_error)
        print(json.dumps(result, sort_keys=True), flush=True)
        return 1


raise SystemExit(main())
