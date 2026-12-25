"""After-only fixed archive/chunk/frame byte recovery; no scientific imports."""
import resource, signal
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (20971520, 20971520))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(15)
import base64, hashlib, io, json, os, stat, struct, time, zipfile
from pathlib import Path
B = Path(__file__).resolve().parent
O = B / 'local_verified_originals'
V = '66306:35410186:9603105:1797945298735032209:1797945298735032209'
P = '/home/qian-qi/.local/hepta-research-wsp601614-joint-q8-v94/local_A_successor_v95/readback_collection_v95/V95_A_COMPLETE_ORIGINALS.private.zip'
Z = {'bytes': 9603105, 'sha256': '72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'}
K = 'work/wsp601614-q147-joint-q8-proposal-20261220-v94-a/'
C, W = time.process_time(), time.monotonic()
os.umask(0o077)
def pin(b): return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
def enc(x): return (json.dumps(x, sort_keys=True, indent=2) + '\n').encode()
def read(p, cap):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        a = os.fstat(f.fileno())
        assert stat.S_ISREG(a.st_mode) and a.st_size <= cap
        b = f.read(cap + 1)
        z = os.fstat(f.fileno())
        assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) == (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b) == a.st_size
    return b
def write(n, b):
    assert n == Path(n).name
    fd = os.open(O/n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    assert read(O/n, 20971520) == b
    return pin(b)
assert not O.exists()
O.mkdir(mode=0o700)
rows = json.loads(read(B/'SOURCE_BINDING.json', 20000))['input_rows']
write('INTENT.json', enc({'archive': Z, 'version': V, 'blocks': 147, 'scientific_calls': 0, 'source': pin(read(Path(__file__), 12000))}))
chunks, records = [], []
receipt_buffer = io.BytesIO()
receipt_zip = zipfile.ZipFile(receipt_buffer, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6)
for i in range(147):
    root = B/'archive_chunks' if i < 18 else Path('/tmp/wsp601614-v95-archive-recovery')
    path = root/('BLOCK_%03d_ORIGINAL.json' % i)
    original = read(path, 524288)
    wrapper = json.loads(original)
    assert not wrapper.get('isError', False)
    texts = [x['text'] for x in wrapper['content'] if x['type'] == 'text']
    assert len(texts) == 1
    r = json.loads(texts[0]); b = base64.b64decode(r['data_base64'], validate=True)
    start, end = i*65536, min(Z['bytes'], (i+1)*65536)
    assert r['path'] == P and r['version'] == V and r['size'] == Z['bytes']
    assert r['offset'] == start and r['next_offset'] == end and bool(r['eof']) == (end == Z['bytes'])
    assert len(b) == end-start and hashlib.sha256(b).hexdigest() == r['chunk_sha256']
    chunks.append(b)
    receipt_zip.writestr('BLOCK_%03d_ORIGINAL.json' % i, original)
    records.append({'block': i, 'offset': start, 'end': end, 'chunk': pin(b), 'original_response': pin(original), 'source': str(path)})
raw = b''.join(chunks)
receipt_zip.close()
assert pin(raw) == Z
data = {}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert len(z.infolist()) == len(set(z.namelist())) == len(rows) == 37
    assert set(z.namelist()) == {r['name'] for r in rows}
    assert sum(x.file_size for x in z.infolist()) == 13833366 and z.testzip() is None
    for r in rows:
        b = z.read(r['name'])
        assert pin(b) == {k:r[k] for k in ('bytes', 'sha256')}
        data[r['name']] = b
index = json.loads(data[K+'EVIDENCE_INDEX.json'])
assert not index['poisoned'] and not index['io_errors'] and index['all_part_prefix_bytes_read_back']
parts = []
for i, r in enumerate(index['parts']):
    assert r['name'] == 'EVIDENCE_PART_%02d.bin' % i
    b = data[K+r['name']]
    assert pin(b) == {k:r[k] for k in ('bytes', 'sha256')} and r['readback_complete'] and r['fsync_succeeded']
    parts.append(b)
assert len(parts) == 28
stream = b''.join(parts)
assert pin(stream) == {'bytes':index['stream_actual_prefix_bytes'], 'sha256':index['stream_actual_prefix_sha256']}
assert index['record_attempts'] == index['completed_records'] == len(index['records']) == 733
header, cursor, inner = struct.Struct('<8sIIQ32s8s'), 0, 0
wanted = {'BOOT_INTENT.json', 'INTENT.json', 'JOINT_ACTUAL_PROBLEM.json', 'SOLVER_RETURN_ORIGINAL.json', 'A_SCIENTIFIC_RESULT.json', 'RUNTIME_AFTER.json', 'NUMERIC_ENVIRONMENT_AFTER.json', 'COMPLETION.json'}
selected = {}
for i, r in enumerate(index['records']):
    magic, number, n, size, digest, reserved = header.unpack_from(stream, cursor)
    assert magic == b'HTAPF002' and number == i and reserved == bytes(8) and n <= 120 and size <= 2097152
    assert r['offset'] == cursor and r['ordinal'] == i and r['completed']
    name = stream[cursor+64:cursor+64+n].decode('ascii')
    b = stream[cursor+64+n:cursor+64+n+size]
    assert name == r['name'] and name == Path(name).name and hashlib.sha256(b).digest() == digest
    assert pin(b) == {k:r[k] for k in ('bytes', 'sha256')}
    assert r['frame_bytes_expected'] == r['frame_bytes_written'] == 64+n+size and r['payload_bytes_written'] == size
    value = json.loads(b)
    if isinstance(value, dict) and value.get('schema') == 'exact-raw-bytes-base64-v1':
        decoded = base64.b64decode(value['base64'], validate=True)
        assert value['raw'] == dict(name=name, complete=True, **pin(decoded)); inner += 1
    if name in wanted:
        assert name not in selected
        selected[name] = b
    cursor += 64+n+size
assert cursor == len(stream) and set(selected) == wanted
write('V95_A_COMPLETE_ORIGINALS.private.zip', raw)
receipt_pin = write('TRANSPORT_TOOL_RESPONSES_EXACT.private.zip', receipt_buffer.getvalue())
for name, b in selected.items(): write('decoded_'+name, b)
for name in ('INTENT.json', 'COMPLETION.json', 'CHILD_START.json'): write('parent_'+name, data[name])
for name in ('hepta-process-resources.json', 'hepta-input-attestation.json'): write(name, data['work/'+name])
write('scientific_RESULT.json', data[K+'RESULT.json'])
assert time.process_time()-C < 7 and time.monotonic()-W < 13
report = {'schema':'v95-independent-local-byte-closure', 'completed':True, 'archive':Z, 'source':pin(read(Path(__file__), 12000)), 'transport_blocks':records, 'originals':rows, 'original_count':37, 'original_bytes':13833366, 'artifacts':32, 'frames':733, 'inner_raw_wrappers':inner, 'scientific_calls':0, 'failed_zero_byte_original_preserved':str(B/'archive_chunks/BLOCK_018_ORIGINAL.json'), 'cpu_seconds_before_result':time.process_time()-C, 'wall_seconds_before_result':time.monotonic()-W}
result = write('LOCAL_BYTE_CLOSURE_RESULT.json', enc(report))
print(json.dumps({'completed':True, 'archive':Z, 'result':result, 'originals':37, 'frames':733, 'scientific_calls':0, 'cpu_seconds':time.process_time()-C, 'wall_seconds':time.monotonic()-W, 'output':str(O)}, sort_keys=True))
