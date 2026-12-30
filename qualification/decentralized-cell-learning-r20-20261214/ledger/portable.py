"""UTF8 archive of the original SQLite bytes and deterministic read-only replay."""
import argparse
import base64
import hashlib
import json
import lzma
from pathlib import Path
import tempfile
from types import SimpleNamespace

from check import check

FILES = ('FROZEN.json', 'summary.json', 'retained.json', 'runtime.json')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open('xb') as stream:
        stream.write((json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode())


def pack(args):
    args.output.mkdir()
    raw = (args.result/'attempts.sqlite').read_bytes()
    assert raw.startswith(b'SQLite format 3\0')
    compressed = lzma.compress(raw, preset=6)
    archive = dict(schema='r20-original-sqlite-text-archive-v1', codec='xz+base64',
                   sqlite_bytes=len(raw), sqlite_sha256=sha(raw), compressed_sha256=sha(compressed),
                   data=base64.b64encode(compressed).decode('ascii'))
    save(args.output/'database.json', archive)
    for name in FILES:
        source = (args.result/name).read_bytes()
        source.decode('utf-8')
        with (args.output/name).open('xb') as stream:
            stream.write(source)
    index = {p.name:sha(p.read_bytes()) for p in args.output.iterdir()}
    save(args.output/'INDEX.json', dict(schema='r20-portable-results-v1', files=index))
    return dict(passed=True, sqlite_sha256=archive['sqlite_sha256'], original_bytes=len(raw),
                compressed_bytes=len(compressed), encoded_bytes=(args.output/'database.json').stat().st_size,
                outputs_utf8=True, database_recomputed=False, fresh_challenges=0)


def verify(args):
    index = json.loads((args.result/'INDEX.json').read_bytes())
    assert index['schema'] == 'r20-portable-results-v1'
    assert set(index['files']) == set(FILES)|{'database.json'}
    for name, expected in index['files'].items():
        raw = (args.result/name).read_bytes()
        raw.decode('utf-8')
        assert sha(raw) == expected
    archive = json.loads((args.result/'database.json').read_bytes())
    assert archive['schema'] == 'r20-original-sqlite-text-archive-v1' and archive['codec'] == 'xz+base64'
    compressed = base64.b64decode(archive['data'], validate=True)
    assert sha(compressed) == archive['compressed_sha256']
    raw = lzma.decompress(compressed, memlimit=64*1024*1024)
    assert len(raw) == archive['sqlite_bytes'] and len(raw) <= 2**20 and sha(raw) == archive['sqlite_sha256']
    with tempfile.TemporaryDirectory(prefix='r20-ledger-', dir=Path(__file__).resolve().parent) as directory:
        root = Path(directory)
        (root/'attempts.sqlite').write_bytes(raw)
        for name in FILES:
            (root/name).write_bytes((args.result/name).read_bytes())
        result = check(SimpleNamespace(result=root, r17=args.r17, r19=args.r19, chain=args.chain))
    for name, expected in index['files'].items():
        assert sha((args.result/name).read_bytes()) == expected
    return dict(**result, archive_source_sha256=sha(Path(__file__).read_bytes()),
                archive_index_sha256=sha((args.result/'INDEX.json').read_bytes()),
                original_sqlite_sha256=archive['sqlite_sha256'], temporary_restore_removed=True,
                archive_bytes_unchanged=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('pack', 'verify'))
    parser.add_argument('--result', type=lambda s:Path(s).resolve(), required=True)
    parser.add_argument('--output', type=lambda s:Path(s).resolve())
    parser.add_argument('--receipt', type=lambda s:Path(s).resolve())
    for name in ('r17', 'r19', 'chain'):
        parser.add_argument('--'+name, type=lambda s:Path(s).resolve())
    args = parser.parse_args()
    value = pack(args) if args.operation == 'pack' else verify(args)
    if args.receipt:
        save(args.receipt, value)
    print(json.dumps(value, sort_keys=True))
