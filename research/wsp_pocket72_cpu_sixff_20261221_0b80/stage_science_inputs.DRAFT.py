"""Create-only transport of frozen small private bytes. No target import."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import zlib

EVENT = 'wsp0b80-pocket72-rog-cpu-sixff-stage-v1'
ROOT = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-sixff-inputs-v1')

def need(ok, code):
    if not ok: raise ValueError(code)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def jb(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def save(name, raw):
    need(Path(name).name == name and len(raw) <= 512 << 10, 'FILE_NAME_AND_SIZE')
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as out: out.write(raw); out.flush(); os.fsync(out.fileno())

def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4)); resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 10,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(8); os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    need(len(sys.argv) == 2 and sys.flags.isolated and sys.flags.no_site and os.geteuid() == 1000,
         'ISOLATED_OPERATOR_CONTROL')
    control_raw = base64.b64decode(sys.argv[1], validate=True); need(len(control_raw) <= 16384, 'CONTROL_CAP')
    p = json.loads(control_raw); source = sys.orig_argv[sys.orig_argv.index('-c') + 1].encode()
    need(p['event'] == EVENT and p['status'] == 'FROZEN_APPROVED_ONCE'
         and p['source'] == {'bytes':len(source),'sha256':sha(source)}, 'FROZEN_SOURCE')
    os.umask(0o077); ROOT.mkdir(mode=0o700, exist_ok=False); fsync_dir(ROOT.parent)
    save('STAGER.py', source); save('STAGE_CONTROL.json', control_raw)
    save('STAGE_START.json', jb({'event':EVENT,'target_imports':0,'source_sha256':sha(source)}))
    encoded = sys.stdin.buffer.read((512 << 10) + 1); need(len(encoded) <= 512 << 10, 'ENCODED_INPUT_CAP')
    compressed = base64.b64decode(encoded, validate=True)
    need(len(compressed) == p['compressed']['bytes'] <= 384 << 10
         and sha(compressed) == p['compressed']['sha256'], 'COMPRESSED_INPUT_PIN')
    decoder = zlib.decompressobj(); raw = decoder.decompress(compressed, (1536 << 10) + 1)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
         and len(raw) == p['payload']['bytes'] <= 1536 << 10 and sha(raw) == p['payload']['sha256'],
         'BOUNDED_EXACT_PAYLOAD')
    value = json.loads(raw); need(set(value) == {'files'} and len(value['files']) == len(p['files']) == 10,
                                'TEN_FROZEN_SCIENCE_FILES')
    need(sum(x['bytes'] for x in p['files']) <= 1 << 20, 'TOTAL_INPUT_BYTES')
    expected = {x['name']:x for x in p['files']}; need(len(expected) == 10, 'UNIQUE_INPUT_NAMES')
    seen = set()
    for row in value['files']:
        name = row['name']; need(name in expected and name not in seen, 'INPUT_NAME_ONCE'); seen.add(name)
        body = base64.b64decode(row['base64'], validate=True); pin = expected[name]
        need(len(body) == pin['bytes'] and sha(body) == pin['sha256'], 'INPUT_BODY_PIN'); save(name, body)
    for pin in p['files']:
        body = (ROOT / pin['name']).read_bytes()
        need(len(body) == pin['bytes'] and sha(body) == pin['sha256'], 'FULL_WRITE_READBACK')
    result = {'event':EVENT,'complete':True,'files':p['files'],'target_imports':0,'model_calls':0,
              'source_sha256':sha(source),'control_sha256':sha(control_raw),
              'CPU_before_result':time.process_time(),'wall_before_result':time.monotonic()-started}
    result_raw = jb(result); save('STAGE_RESULT.json', result_raw); fsync_dir(ROOT); fsync_dir(ROOT.parent)
    print(json.dumps({'event':EVENT,'complete':True,'result_bytes':len(result_raw),'result_sha256':sha(result_raw),
        'CPU_after_fsync':time.process_time(),'wall_after_fsync':time.monotonic()-started},sort_keys=True),flush=True)
    need(time.process_time() < 3 and time.monotonic()-started < 8, 'POSTFLUSH_BUDGET')

if __name__ == '__main__': main()
