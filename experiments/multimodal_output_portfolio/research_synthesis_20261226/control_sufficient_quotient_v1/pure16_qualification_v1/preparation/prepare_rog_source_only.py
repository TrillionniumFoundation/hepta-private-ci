"""One bounded create-only ROG materialization; AST/compile only, no imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-control-quotient-fraction-29c21622-20261226-v1')
PACKET_SHA = '4497ec969f8720002d8e2e2a419ee8b89e38bdf8ba1172a87a45f2d1e9483049'
MANIFEST_SHA = '7c9ea3fda3acc83495d8175841aebfbd89034398667b240e4f56660baa29aab4'
EXPECTED = (
 'DENSE_NATIVE_C0_PATCH_MAP_ZH.md', 'DENSE_PATCH_PINS.json', 'PLAN.json',
 'PROTOCOL_ZH.md', 'ROOT_PUBLICATION.template.json', 'STATIC_REPORT.json',
 'source/CASE_TABLE.json', 'source/SOURCE_MANIFEST.json', 'source/floor_contract.py',
 'source/independent_reference.py', 'source/qualification_cases.py',
 'source/quotient_error_bounds.py', 'source/retention.py', 'source/run_qualification.py')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, cap=262144):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('bounded single-link file: ' + str(path))
        chunks, count = [], 0
        while count < a.st_size:
            block = os.read(fd, min(65536, a.st_size - count))
            if not block:
                raise OSError('short read')
            chunks.append(block); count += len(block)
        b = os.fstat(fd)
        if any(getattr(a, k) != getattr(b, k) for k in
               ('st_dev','st_ino','st_size','st_mode','st_nlink','st_mtime_ns','st_ctime_ns')):
            raise ValueError('file changed while read')
        return b''.join(chunks)
    finally:
        os.close(fd)


def write(path, data):
    if len(data) > 262144:
        raise ValueError('static file byte cap')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(data):
            n = os.write(fd, data[pos:])
            if n <= 0: raise OSError('nonpositive static write')
            pos += n
        os.fsync(fd)
    finally:
        os.close(fd)
    if read(path) != data: raise OSError('full static readback mismatch')


def json_write(path, obj):
    write(path, (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                           allow_nan=False) + '\n').encode())


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (12, 15))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    raw = sys.stdin.buffer.read(262145)
    if len(raw) > 262144 or sha(raw) != PACKET_SHA:
        raise ValueError('exact original source packet required')
    packet = json.loads(raw)
    files = packet['files']
    if (packet['schema'] != 'ndu.quotient-fraction.source-packet.v1'
            or type(files) is not dict or set(files) != set(EXPECTED)
            or packet['profile_root'] != str(ROOT)
            or packet['source_manifest_sha256'] != MANIFEST_SHA):
        raise ValueError('fixed packet and member contract')
    declared = {row['path']: row for row in packet['file_index']['files']}
    if set(declared) != set(EXPECTED): raise ValueError('full member index')
    for name, value in files.items():
        if type(value) is not str: raise TypeError('text source member')
        data = value.encode()
        if len(data) != declared[name]['bytes'] or sha(data) != declared[name]['sha256']:
            raise ValueError('packet member identity: ' + name)
    if sha(files['source/SOURCE_MANIFEST.json'].encode()) != MANIFEST_SHA:
        raise ValueError('source manifest words')
    ROOT.mkdir(mode=0o700, exist_ok=False)
    (ROOT / 'source').mkdir(mode=0o700, exist_ok=False)
    prep = ROOT / 'preparation'
    prep.mkdir(mode=0o700, exist_ok=False)
    status, failure, ast_rows, after = 'FAILED', None, [], []
    try:
        write(ROOT / 'SOURCE_PACKET.original.json', raw)
        write(prep / 'PREPARE_SOURCE.original.py', read(Path(__file__).absolute()))
        json_write(prep / 'INPUT_IDENTITY.json', {
            'packet_bytes':len(raw),'packet_sha256':PACKET_SHA,
            'source_manifest_sha256':MANIFEST_SHA,'argv':sys.argv,
            'python_executable':sys.executable,'python_version':sys.version,
            'candidate_imports':0,'candidate_invocations':0,'scientific_runs':0})
        json_write(prep / 'SOURCE_EXPECTED.json', packet['file_index'])
        for name in EXPECTED:
            write(ROOT / name, files[name].encode())
        for name in EXPECTED:
            data = read(ROOT / name)
            if data != files[name].encode(): raise ValueError('source-after changed')
            row = {'path':name,'bytes':len(data),'sha256':sha(data)}
            after.append(row)
            if name.endswith('.py'):
                tree = ast.parse(data.decode(), filename=str(ROOT / name))
                compile(tree, str(ROOT / name), 'exec', dont_inherit=True)
                ast_rows.append(row)
        if len(ast_rows) != 6: raise ValueError('exact six AST/compile members')
        if sorted(p.name for p in (ROOT / 'source').iterdir()) != sorted(
                x.split('/',1)[1] for x in EXPECTED if x.startswith('source/')):
            raise ValueError('source directory contains unexpected members')
        json_write(prep / 'SOURCE_AFTER.json', {'files':after})
        status = 'PASSED'
    except BaseException as error:
        failure = {'type':type(error).__name__,'args_repr':repr(error.args),
                   'traceback':traceback.format_exc(),'completed_AST':ast_rows,
                   'completed_source_after':after}
        json_write(prep / 'FAILURE.json', failure)
    json_write(prep / 'STATIC_REPORT.json', {
        'schema':'ndu.quotient-fraction.rog-static.v1','status':status,
        'source_packet_sha256':PACKET_SHA,'source_manifest_sha256':MANIFEST_SHA,
        'materialized_original_members':len(after),'AST_compile_count':len(ast_rows),
        'AST_compile_only':ast_rows,'candidate_imports':0,'case_evaluations':0,
        'scientific_runs':0,'source_directory':str(ROOT / 'source'),
        'all_source_words_equal':status == 'PASSED','failure':failure})
    paths = [ROOT / name for name in EXPECTED if (ROOT/name).is_file()]
    paths += [ROOT / 'SOURCE_PACKET.original.json']
    paths += sorted(prep.iterdir())
    identities = []
    total = 0
    for path in paths:
        data = read(path); total += len(data)
        if total > 1024*1024: raise ValueError('static original total cap')
        identities.append({'path':str(path.relative_to(ROOT)), 'bytes':len(data),'sha256':sha(data)})
    manifest = prep / 'FILE_MANIFEST.json'
    json_write(manifest, {'schema':'ndu.quotient-fraction.static-files.v1','files':identities})
    archive = ROOT / 'preparation.original.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in paths + [manifest]: z.write(path,arcname=str(path.relative_to(ROOT)))
    if archive.stat().st_size > 2*1024*1024: raise ValueError('static ZIP cap')
    with zipfile.ZipFile(archive,'r') as z:
        if z.testzip() is not None: raise ValueError('static ZIP CRC')
        if set(z.namelist()) != {str(x.relative_to(ROOT)) for x in paths+[manifest]}:
            raise ValueError('complete static archive member set')
        for row in identities:
            value=z.read(row['path'])
            if len(value)!=row['bytes'] or sha(value)!=row['sha256']:
                raise ValueError('static archive original mismatch')
        if z.read(str(manifest.relative_to(ROOT))) != read(manifest):
            raise ValueError('static archive manifest mismatch')
    archive_raw = read(archive,2*1024*1024)
    handoff = {'schema':'ndu.quotient-fraction.rog-static-handoff.v1','status':status,
        'root':str(ROOT),'source_packet_sha256':PACKET_SHA,
        'source_manifest_sha256':MANIFEST_SHA,'original_files':identities,
        'archive':{'path':str(archive),'bytes':len(archive_raw),'sha256':sha(archive_raw)},
        'normal_actual_exit_and_streams_external':True,'candidate_imports':0,
        'candidate_invocations':0,'scientific_runs':0}
    json_write(ROOT / 'STATIC_HANDOFF.json', handoff)
    print(json.dumps({'status':status,'root':str(ROOT),'AST_compile_count':len(ast_rows),
                      'members':len(after),'archive':handoff['archive'],
                      'scientific_runs':0},sort_keys=True))
    return 0 if status == 'PASSED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
