"""Byte-only projection of observed metadata and two publication stages."""
import argparse
import hashlib
import json
from pathlib import Path

REMOTE = Path('/home/qian-qi/.cache/ndu-recursive-critic-residual-282018167c22-v1')
SCIENCE = ('finite_residual.py', 'qualify.py', 'PLAN.json', 'PROTOCOL_ZH.md', 'SOURCE_BINDINGS.json')
EXECUTION = ('collect_once.py', 'ownership.py', 'EXECUTION_PROTOCOL_ZH.md')
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
LIBPYTHON_SHA = '982cb3768d1d8b00126255ee2785bccf8360c68b197fb3dec95858ab56195f87'


def need(ok, label):
    if not ok:
        raise ValueError(label)


def read(path, expected=None):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'ordinary_local_input')
    raw = path.read_bytes()
    row = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    need(expected is None or row['sha256'] == expected, 'input_sha256:' + str(path))
    return raw, row


def dump(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(data)
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def projected(row, path=None):
    need(type(row['bytes']) is int and row['bytes'] >= 0 and len(row['sha256']) == 64, 'metadata_shape')
    target = row['path'] if path is None else str(path)
    need(Path(target).is_absolute() and Path(row['resolved']).is_absolute(), 'absolute_observed_path')
    return dict(path=target, resolved_path=row['resolved'], bytes=row['bytes'], sha256=row['sha256'])


def source_stage(a):
    base_raw, base_id = read(a.runtime_base, a.runtime_base_sha256)
    extra_raw, extra_id = read(a.runtime_extra, a.runtime_extra_sha256)
    base, extra = json.loads(base_raw), json.loads(extra_raw)
    need(base['python_binary']['resolved'] == '/usr/bin/python3.14'
         and base['python_binary']['bytes'] == 7477160
         and base['python_binary']['sha256'] == PYTHON_SHA, 'previous_python_pin')
    need(base['libpython']['sha256'] == LIBPYTHON_SHA and base['libpython']['bytes'] == 8247200, 'previous_libpython_pin')
    need(extra['schema'] == 'hepta.selected-qplus-path.runtime-extra.v1', 'actual_extra_schema')
    rows, excluded = [], []
    for key, row in sorted(extra['files'].items()):
        need(key == row['path'], 'metadata_key_path')
        path = Path(key)
        if path.is_relative_to('/usr/lib/python3.14'):
            need(path.suffix in ('.py', '.so'), 'stdlib_suffix')
            rows.append(projected(row))
        else:
            need(path.parent == Path('/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages/numpy/random'), 'only_rng_exclusion')
            excluded.append(row)
    need(50 < len(rows) < 5000 and len(excluded) == 11, 'complete_observed_split')
    rows.append(projected(base['libpython']))
    need(len({r['path'] for r in rows}) == len(rows), 'unique_runtime_paths')
    bound = json.loads(read(a.science / 'SOURCE_BINDINGS.json')[0])
    references = {}
    for row in bound['references']:
        _, got = read(a.references / row['name'])
        need(all(got[k] == row[k] for k in ('bytes', 'sha256')), 'reference_bytes')
        target = str(REMOTE / 'references_v1' / row['name'])
        references[row['name']] = dict(path=target, resolved_path=target, **got)
    sources = {name: read(a.science / name)[1] for name in SCIENCE}
    frozen = dict(schema='hepta.recursive-critic-residual.source-freeze.v1', sources=sources,
                  references=references, runtime=rows,
                  python=projected(base['python_binary'], '/usr/bin/python3.14'),
                  runtime_evidence=dict(base=base_id, extra=extra_id,
                                        field_projection='resolved -> resolved_path; canonical Python target',
                                        excluded_rng_files=len(excluded), fresh_metadata_exit_is_external=True))
    freeze = dump(a.output / 'SOURCE_FREEZE.json', frozen)
    dump(a.output / 'RUNTIME_PROJECTION.json', dict(schema='hepta.recursive-critic-residual.runtime-projection.v1',
         source_freeze=freeze, original_base=base_id, original_extra=extra_id,
         stdlib_files=len(rows)-1, libpython_files=1, excluded_rng=excluded,
         actual_runtime_metadata_receipt_required=True, scientific_execution=False))
    return freeze


def execution_stage(a):
    raw, sf = read(a.science_freeze, a.science_freeze_sha256)
    science = json.loads(raw)
    need(science['schema'] == 'hepta.recursive-critic-residual.source-freeze.v1', 'science_schema')
    pub_raw, pub = read(a.science_publication, a.science_publication_sha256)
    receipt = json.loads(pub_raw)
    need(receipt['source_freeze_sha256'] == sf['sha256']
         and receipt['all_source_readbacks_equal'] is True and receipt['git_ref_exit_code'] == 0
         and receipt['git_ref_matches_commit'] is True, 'actual_science_publication')
    path = str(REMOTE / 'science_v1/SOURCE_FREEZE.json')
    receipt_path = str(REMOTE / 'receipts_v1/SCIENCE_PUBLICATION.json')
    sources = {name: read(a.execution / name)[1] for name in EXECUTION}
    need(sources['ownership.py']['sha256'] == 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372', 'retained_owner')
    frozen = dict(schema='hepta.recursive-critic-residual.execution-freeze.v1', sources=sources,
                  science_freeze=dict(path=path, resolved_path=path, **sf),
                  science_publication=dict(path=receipt_path, resolved_path=receipt_path, **pub),
                  locations=dict(execution=str(REMOTE/'execution_v1'), science=str(REMOTE/'science_v1'),
                                 output=str(REMOTE/'run_v1'), outer_cache=str(REMOTE/'cache_outer_v1'),
                                 child_cache=str(REMOTE/'cache_science_v1')),
                  budgets=dict(prelaunch_seconds=10, child_absolute_seconds=60, reap_seconds=5,
                               adopted_drain_seconds=5, final_guard_seconds=85, H_seconds=90))
    return dump(a.output / 'EXECUTION_FREEZE.json', frozen)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='stage', required=True)
    s = sub.add_parser('source')
    for name in ('science', 'references', 'runtime-base', 'runtime-extra', 'output'):
        s.add_argument('--' + name, type=Path, required=True)
    for name in ('runtime-base-sha256', 'runtime-extra-sha256'):
        s.add_argument('--' + name, required=True)
    e = sub.add_parser('execution')
    for name in ('execution', 'science-freeze', 'science-publication', 'output'):
        e.add_argument('--' + name, type=Path, required=True)
    for name in ('science-freeze-sha256', 'science-publication-sha256'):
        e.add_argument('--' + name, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    result = source_stage(a) if a.stage == 'source' else execution_stage(a)
    print(json.dumps(dict(stage=a.stage, freeze=result, scientific_execution=False)))


if __name__ == '__main__':
    main()
