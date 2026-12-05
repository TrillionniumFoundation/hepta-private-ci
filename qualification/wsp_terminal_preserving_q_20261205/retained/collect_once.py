"""Read retained T experiments and export exact word patches; no model execution."""
import copy
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import tarfile
import time
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
OBSERVED = {}
COPIED = []
PATCHES = []
CHECKS = 0


def check(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def stamp(value):
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns


def read(path, pin=None, retain=True):
    path = Path(path)
    check(any(path == r or r in path.parents for r in ALLOWED), 'bounded retained input path')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    chunks = []
    digest = hashlib.sha256()
    try:
        before = os.fstat(descriptor)
        check(stat.S_ISREG(before.st_mode) and before.st_size <= 64 * 1024**2, 'regular bounded retained input')
        if retain:
            check(before.st_size <= 8 * 1024**2, 'compact input memory cap')
        while True:
            block = os.read(descriptor, 1024**2)
            if not block:
                break
            digest.update(block)
            if retain:
                chunks.append(block)
        check(stamp(before) == stamp(os.fstat(descriptor)) == stamp(path.stat(follow_symlinks=False)), 'unchanged descriptor and pathname')
    finally:
        os.close(descriptor)
    item = {'path': str(path), 'bytes': before.st_size, 'sha256': digest.hexdigest()}
    if pin is not None:
        check(item['bytes'] == pin['bytes'] and item['sha256'] == pin['sha256'], 'retained source pin')
    if str(path) in OBSERVED:
        check(OBSERVED[str(path)] == item, 'repeated retained file identity')
    OBSERVED[str(path)] = item
    return b''.join(chunks) if retain else item


def save(name, raw):
    path = OUT / name
    check(not Path(name).is_absolute() and '..' not in Path(name).parts, 'relative output')
    check(len(raw) <= 8 * 1024**2, 'compact output cap')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    COPIED.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})


def keep(name, pin):
    raw = read(pin['path'], pin)
    save(name, raw)
    return raw


def words(model):
    network = model['network']
    check(set(network) == {'w1', 'b1', 'w2', 'b2'}, 'four network arrays')
    check(len(network['w1']) == 48 and all(len(row) == 85 for row in network['w1']), 'encoder dimensions')
    check(len(network['b1']) == 48 and len(network['w2']) == 4 and all(len(row) == 48 for row in network['w2']) and len(network['b2']) == 4, 'head dimensions')
    values = sum(network['w1'], []) + network['b1'] + sum(network['w2'], []) + network['b2']
    check(len(values) == 4324 and all(math.isfinite(value) for value in values), 'actual finite payload')
    return values


def patch(name, pin, expected=None):
    raw = read(pin['path'], pin)
    candidate = json.loads(raw)
    check(encoded(candidate) == raw, 'canonical candidate bytes')
    check({k: v for k, v in candidate.items() if k != 'network'} == {k: v for k, v in ORIGINAL.items() if k != 'network'}, 'all nonnetwork fields protected')
    current = words(candidate)
    allowed = set(range(4128, 4272)) | {4320, 4321, 4322}
    changes = []
    norms = []
    rebuilt = copy.deepcopy(ORIGINAL)
    for index, (old, new) in enumerate(zip(OLD_WORDS, current)):
        old_word, new_word = struct.pack('<d', old), struct.pack('<d', new)
        if old_word == new_word:
            continue
        check(index in allowed, 'only Q readout changes')
        if index < 4272:
            head, coordinate = divmod(index - 4128, 48)
            rebuilt['network']['w2'][head][coordinate] = new
        else:
            head, coordinate = index - 4320, 48
            rebuilt['network']['b2'][head] = new
        changes.append({'payload_word_index': index, 'head': head, 'coordinate': coordinate,
                        'before_f64le': old_word.hex(), 'after_f64le': new_word.hex()})
        norms.append(abs(F(new) - F(old)))
    check(encoded(rebuilt) == raw, 'exact full candidate reconstruction')
    l1, linf = sum(norms, F(0)), max(norms, default=F(0))
    check(l1 <= 128 and linf <= 16, 'original Q displacement budgets')
    if expected is not None:
        check(len(changes) == expected['changed_words'], 'retained changed word count')
        check([r['payload_word_index'] for r in changes] == expected['changed_indices'], 'retained exact changed indices')
        check(l1 == F(expected.get('L1', expected.get('l1_exact'))), 'retained exact L1')
        check(linf == F(expected.get('Linf', expected.get('linf_exact'))), 'retained exact Linf')
    value = {'schema': 'hepta.terminal.fixed-q-word-patch.v1', 'original': PINS['original'],
             'candidate': pin, 'network_payload_words': 4324, 'allowed_Q_words': 147,
             'protected_words': 4177, 'changed_words': len(changes), 'changes': changes,
             'l1_exact': str(l1), 'linf_exact': str(linf), 'candidate_canonical_encoding_exact': True,
             'full_reconstruction_sha256': sha(encoded(rebuilt)), 'new_model_calls': 0, 'new_optimizer_calls': 0}
    save(name, encoded(value))
    PATCHES.append({'artifact': name, 'candidate_sha256': pin['sha256'], 'changed_words': len(changes),
                    'l1_exact': str(l1), 'linf_exact': str(linf)})


def main():
    global ALLOWED, OUT, PINS, ORIGINAL, OLD_WORDS
    started = time.perf_counter()
    plan_raw = (ROOT / 'PLAN.json').read_bytes()
    check(sha(plan_raw) == sys.argv[1], 'explicit plan identity')
    plan = json.loads(plan_raw)
    check(sha((ROOT / 'collect_once.py').read_bytes()) == plan['source_sha256'], 'collector source identity')
    ALLOWED = [Path(value) for value in plan['read_roots']]
    PINS = plan['pins']
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 105))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024**2, 32 * 1024**2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('retained-evidence wall budget')))
    signal.alarm(150)
    OUT = ROOT / 'output'
    OUT.mkdir(mode=0o700, exist_ok=False)
    originals = {label: read(pin['path'], pin) for label, pin in PINS.items()}
    ORIGINAL = json.loads(originals['original'])
    OLD_WORDS = words(ORIGINAL)
    compiler, training = json.loads(originals['compiler']), json.loads(originals['training'])
    check(compiler['selected_target_index'] == 2 and len(compiler['targets']) == 25 and compiler['candidate_optimizer_calls'] == 19 and compiler['certificate_optimizer_calls'] == 5, 'fixed completed menu')
    for row in compiler['targets']:
        i = row['index']
        for label in ['target_constraints', 'receipt']:
            if label in row:
                keep('compiler_records/' + Path(row[label]['path']).name, row[label])
        if row.get('candidate'):
            patch('patches/T_%02d.json' % i, row['candidate'], row['exact_gate'])
        if row.get('negative_certificate'):
            pin = row['negative_certificate']['solver_output']
            keep('compiler_records/' + Path(pin['path']).name, pin)
        if i == 2:
            keep('compiler_records/02.SOLVER.json.gz', row['solver_output'])
    check(len(PATCHES) == 14, 'all fourteen exact proposals archived without new selection')
    for method in ['fista', 'adam']:
        record = training['methods'][method]
        check(record['steps'] == 50000 and record['initial_displacement_zero'] and not record['lp_solution_or_candidate_read'], 'frozen gradient provenance')
        patch('patches/T_%s.json' % method, record['serialized_exact_check']['candidate'], record['serialized_exact_check'])
        keep('gradient_records/' + method + '/FINAL_ITERATE.json', record['final_iterate'])
    owner = json.loads(originals['owner'])
    owner_root = Path(PINS['owner']['path']).parent
    for name in ['INTENT.json', 'COMPLETION.json', 'ROUNDTRIP_RESPONSE.json', 'RPC_TRANSCRIPT.json.gz', 'TOOL_SCHEMA.json', 'CALLER_REQUEST.json']:
        raw = read(owner_root / name)
        if name in ['INTENT.json', 'COMPLETION.json']:
            check(sha(raw) == owner[name.split('.')[0].lower() + '_sha256'], 'actual journal bytes')
        elif name == 'RPC_TRANSCRIPT.json.gz':
            check(sha(raw) == owner['compressed_transcript_sha256'], 'actual transcript compressed bytes')
            check(sha(gzip.decompress(raw)) == owner['transcript_sha256'], 'actual transcript plain bytes')
        elif name == 'CALLER_REQUEST.json':
            check(sha(raw) == owner['request_sha256_caller_json'], 'caller JSON request domain')
        save('owner_records/' + name, raw)
    # Hash every preserved result/trace in the five exact experiment output roots.
    # This does not launch or import any model, solver, sampler, or producer.
    inventory = []
    for root in map(Path, plan['manifest_roots']):
        for path in sorted(root.rglob('*')):
            if path.is_file():
                inventory.append(read(path, retain=False))
    check(len({r['path'] for r in inventory}) == len(inventory), 'unique inventory paths')
    save('RAW_EVIDENCE_MANIFEST.json', encoded({'schema': 'hepta.terminal.retained-raw-manifest.v1',
        'records': inventory, 'files': len(inventory), 'bytes': sum(r['bytes'] for r in inventory),
        'scientific_calls_repeated': 0, 'scope': 'All regular files in fixed compiler, native, owner, gradient and gradient-native output trees at collection time.'}))
    for pin in list(OBSERVED.values()):
        path = Path(pin['path'])
        # Re-read all original bytes; the publication may not hide a late identity change.
        read(path, pin, retain=False)
    check((ROOT / 'PLAN.json').read_bytes() == plan_raw, 'plan unchanged')
    check(sha((ROOT / 'collect_once.py').read_bytes()) == plan['source_sha256'], 'source unchanged')
    summary = {'schema': 'hepta.terminal.retained-evidence-collection.v1', 'status': 'COMPLETE',
        'plan_sha256': sha(plan_raw), 'patches': PATCHES, 'copied': COPIED.copy(),
        'raw_files': len(inventory), 'raw_bytes': sum(r['bytes'] for r in inventory),
        'observed_input_files': len(OBSERVED), 'checks': CHECKS, 'elapsed_seconds': time.perf_counter() - started,
        'all_sources_and_inputs_unchanged': True, 'model_calls': 0, 'optimizer_calls': 0, 'entropy_draws': 0}
    save('RESULT.json', encoded(summary))
    raw_archive = io.BytesIO()
    with tarfile.open(fileobj=raw_archive, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():
                raw = path.read_bytes()
                item = tarfile.TarInfo(str(path.relative_to(OUT)))
                item.size, item.mode, item.mtime = len(raw), 0o600, 0
                archive.addfile(item, io.BytesIO(raw))
    compressed = gzip.compress(raw_archive.getvalue(), mtime=0)
    check(len(compressed) <= 16 * 1024**2, 'retained compact archive cap')
    with (ROOT / 'ARCHIVE.tar.gz').open('xb') as stream:
        stream.write(compressed); stream.flush(); os.fsync(stream.fileno())
    signal.alarm(0)
    print(json.dumps({'status': summary['status'], 'checks': CHECKS, 'elapsed_seconds': summary['elapsed_seconds'],
        'archive': {'path': str(ROOT / 'ARCHIVE.tar.gz'), 'bytes': len(compressed), 'sha256': sha(compressed)},
        'raw_files': len(inventory), 'raw_bytes': summary['raw_bytes'], 'patches': len(PATCHES),
        'model_calls': 0, 'optimizer_calls': 0, 'entropy_draws': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
