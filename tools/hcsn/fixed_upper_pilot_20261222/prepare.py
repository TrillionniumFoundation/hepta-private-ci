"""Decode the pinned original public PenDigits fixtures; no fitting or selection."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import numpy as np

HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "386c2f2fb3e8bf538934b9939c2c7e6c9a1c9435155b739077403ade588cce7f"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def protocol():
    raw = (HERE / "PROTOCOL.json").read_bytes()
    ensure(sha(raw) == PROTOCOL_SHA, "sealed scientific protocol differs")
    return json.loads(raw)


def decode(raw, count):
    ensure(len(raw) == 20+count*8*5*4+count, "original fixture length mismatch")
    ensure(raw[:8] == b"HCSNI01\0", "original fixture magic mismatch")
    ensure(struct.unpack('>III', raw[8:20]) == (count, 8, 10), "original fixture shape mismatch")
    x = np.frombuffer(raw, dtype='<f4', count=count*8*5, offset=20).reshape(count, 8, 5)
    y = np.frombuffer(raw, dtype='u1', count=count, offset=20+count*8*5*4)
    ensure(bool(np.isfinite(x).all()) and bool((y < 10).all()), "invalid original observations or labels")
    return x.astype(np.float64), y.astype(np.int64)


def prepare(out, archive_path=None):
    spec = protocol()
    out.mkdir(parents=True, exist_ok=True)
    ensure(not any((out/name).exists() for name in ('DATA.npz', 'DATA_MANIFEST.json')), "use a fresh data output")
    archive = (HERE.parents[2] / spec['data']['archive'] if archive_path is None else archive_path)
    raw = archive.read_bytes()
    ensure(sha(raw) == spec['data']['archive_sha256'], "source archive identity mismatch")
    arrays, identities = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw)) as stream:
        for split, count, multiplier, offset in (('fit', 5999, 37, 17), ('development', 1495, 53, 11)):
            name = spec['data'][split+'_member']
            matches = [entry for entry in stream.infolist() if entry.filename == name]
            ensure(len(matches) == 1 and matches[0].file_size == 20+count*8*5*4+count,
                   "missing, duplicate, or incorrectly sized fixture member")
            fixture = stream.read(name)
            x, y = decode(fixture, count)
            selected = spec['data'][split+'_rows']['count']
            ensure(spec['data'][split+'_rows']['formula'] == f'({multiplier}*i+{offset})%{count}',
                   "selection formula mismatch")
            ids = (multiplier*np.arange(selected, dtype=np.int64)+offset) % count
            ensure(len(np.unique(ids)) == selected, "duplicate selected row IDs")
            for suffix, value in (('x', x[ids]), ('y', y[ids]), ('ids', ids)):
                arrays[split+'_'+suffix] = value
            identities[split] = dict(member=name, sha256=sha(fixture), original_rows=count,
                                     selected_rows=selected, row_ids=ids.tolist())
    np.savez(out/'DATA.npz', **arrays)
    manifest = dict(schema="hepta.hcsn.fixed-H.pilot-data.v1", protocol_sha256=PROTOCOL_SHA,
        prepare_sha256=sha(Path(__file__).read_bytes()), archive_sha256=sha(raw), members=identities,
        data_sha256=sha((out/'DATA.npz').read_bytes()),
        arrays={k: dict(shape=list(v.shape), dtype=str(v.dtype), sha256=sha(v.tobytes())) for k, v in arrays.items()},
        preprocessing=spec['data']['preprocessing'], fitting_performed=False)
    (out/'DATA_MANIFEST.json').write_text(json.dumps(manifest, indent=2, allow_nan=False)+'\n')
    return manifest


def load_data(directory):
    manifest = json.loads((directory/'DATA_MANIFEST.json').read_text())
    ensure(manifest['protocol_sha256'] == PROTOCOL_SHA, "prepared data uses another protocol")
    ensure(manifest['archive_sha256'] == protocol()['data']['archive_sha256'], "prepared archive identity differs")
    raw = (directory/'DATA.npz').read_bytes()
    ensure(sha(raw) == manifest['data_sha256'], "prepared array archive differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        arrays = {k: archive[k].copy() for k in archive.files}
    expected = {split+'_'+part for split in ('fit', 'development') for part in ('x', 'y', 'ids')}
    ensure(set(arrays) == expected, "prepared array names differ")
    for name, value in arrays.items():
        desc = manifest['arrays'][name]
        ensure(list(value.shape) == desc['shape'] and str(value.dtype) == desc['dtype']
               and sha(value.tobytes()) == desc['sha256'], "prepared array identity differs: "+name)
    for split, count, modulus, multiplier, offset in (('fit', 128, 5999, 37, 17), ('development', 256, 1495, 53, 11)):
        ensure(arrays[split+'_x'].shape == (count, 8, 5) and arrays[split+'_y'].shape == (count,), "prepared shapes differ")
        ensure(arrays[split+'_x'].dtype == np.dtype('float64') and arrays[split+'_y'].dtype == np.dtype('int64')
               and arrays[split+'_ids'].dtype == np.dtype('int64'), "prepared numerical types differ")
        ensure(np.array_equal(arrays[split+'_ids'], (multiplier*np.arange(count)+offset) % modulus), "prepared row IDs differ")
        ensure(bool(np.isfinite(arrays[split+'_x']).all()) and bool((arrays[split+'_y'] >= 0).all())
               and bool((arrays[split+'_y'] < 10).all()), "prepared data is invalid")
    return arrays, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    result = prepare(args.out, args.archive)
    print(json.dumps({'data_sha256': result['data_sha256'], 'fitting_performed': False}))
