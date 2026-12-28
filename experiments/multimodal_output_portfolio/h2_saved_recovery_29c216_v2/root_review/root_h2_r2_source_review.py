"""Source-byte review and bounded streaming-format tests; no saved science."""
from pathlib import Path
import ast, hashlib, json, random, resource, sys, zipfile, zlib

ROOT = Path('/workspace/scratch/29c21622cfa1')
SOURCE = ROOT / 'runtime_hia_h2_saved_recovery_profile_v2'
OUT = ROOT / 'root_h2_r2_review_v1'

def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    OUT.mkdir()
    mraw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    assert pin(mraw) == {'bytes': 21732, 'sha256': '95fdca8edc75e7a366ce4ab482c8df6457343a8f8ec13b8ae73eb8dbb5d40697'}
    mf = json.loads(mraw)
    syntax = []
    for name, wanted in mf['files'].items():
        data = (SOURCE / name).read_bytes()
        assert pin(data) == wanted, name
        if name.endswith('.py'):
            tree = ast.parse(data, filename=name)
            compile(tree, name, 'exec', dont_inherit=True)
            syntax.append(name)
    zp = SOURCE / '_delivery/SOURCE_ORIGINALS.zip'
    assert pin(zp.read_bytes()) == {'bytes': 450405, 'sha256': 'd556a96ecaeff8c7455fd1283bd37d40e010fc37d22df3f183e78ca5605244e4'}
    with zipfile.ZipFile(zp) as z:
        expected = dict(mf['files'], **{'SOURCE_MANIFEST.json': pin(mraw)})
        assert len(z.infolist()) == len(expected) == 131
        assert set(z.namelist()) == set(expected)
        for name, wanted in expected.items():
            assert pin(z.read(name)) == wanted, name
    oldraw = (SOURCE / 'vendor/r1/SOURCE_MANIFEST.json').read_bytes()
    old = json.loads(oldraw)
    for name, wanted in old['files'].items():
        assert pin((SOURCE / 'vendor/r1' / name).read_bytes()) == wanted
    save(OUT / 'SOURCE_BYTES.json', {
        'passed': True, 'manifest': pin(mraw), 'payloads': len(mf['files']),
        'zip_members': len(expected), 'python_AST': len(syntax),
        'unchanged_r1_payloads': len(old['files']), 'candidate_imports': 0,
        'saved_reader_calls': 0, 'model_native_codec_fd_calls': 0,
    })

    sys.dont_write_bytecode = True
    sys.path[:0] = [str(SOURCE / 'source'), str(SOURCE / 'vendor/r1/source')]
    from recovery_stream import verify_blob
    rng = random.Random(1729)
    cases = [('empty', b''), ('one', b'x'), ('zeros', b'\0' * 262145)]
    for n in (65535, 65536, 65537, 131072, 262145):
        cases.append(('random_' + str(n), rng.randbytes(n)))
    checks = []
    counter = 0
    def checkpoint():
        nonlocal counter
        counter += 1
    def fixture(label, raw, compressed):
        d = OUT / label
        (d / 'blobs').mkdir(parents=True)
        descriptor = dict(pin(raw), compressed=pin(compressed))
        (d / 'blobs' / (descriptor['sha256'] + '.zlib')).write_bytes(compressed)
        return d, descriptor
    for label, raw in cases:
        d, p = fixture(label, raw, zlib.compress(raw, 3))
        for retain in (False, True):
            report, value = verify_blob(d, p, {p['sha256']: p}, checkpoint, retain=retain)
            assert report['raw'] == pin(raw)
            assert report['compressed'] == p['compressed']
            assert report['whole_raw_materialized'] is retain
            assert value == (raw if retain else None)
            checks.append({'case': label, 'retain': retain, 'passed': True, 'report': report})
    raw = rng.randbytes(131073)
    compressed = zlib.compress(raw, 3)
    bad = [('truncated_header', compressed[:1]), ('truncated_trailer', compressed[:-1]),
           ('trailing', compressed + b'x'), ('concatenated', compressed + zlib.compress(b'')),
           ('wrong_raw_content', zlib.compress(raw[:-1] + bytes([raw[-1] ^ 1]), 3))]
    for label, value in bad:
        d, p = fixture(label, raw, value)
        try:
            verify_blob(d, p, {p['sha256']: p}, checkpoint)
        except (ValueError, zlib.error) as error:
            checks.append({'case': label, 'passed': True, 'rejected': True,
                           'type': type(error).__name__, 'message': str(error),
                           'raw_expected': pin(raw), 'compressed_actual': pin(value)})
        else:
            raise AssertionError('Invalid stream accepted: ' + label)
    assert 'numpy' not in sys.modules
    result = {'passed': True, 'checks': checks, 'checkpoints': counter,
              'accepted_calls': 16, 'rejected_calls': 5,
              'scope': 'synthetic binary format correctness only; no historical slice read',
              'scientific_calls': 0, 'H_calls': 0, 'numpy_imported': False}
    save(OUT / 'STREAM_FORMAT_TESTS.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}, sort_keys=True))

if __name__ == '__main__':
    main()
