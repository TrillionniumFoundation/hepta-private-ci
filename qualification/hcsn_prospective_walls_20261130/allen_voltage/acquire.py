"""Recover complete measured voltages for the fixed Allen current sweeps in provenance order."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import tempfile
import time
import urllib.request

import h5py
import numpy as np

HERE = Path(__file__).resolve().parent


def hash_file(p):
    with p.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def strval(v):
    return v.decode() if isinstance(v, bytes) else str(v)


def pipeline_version(h):
    tags = h.get('general/generated_by')
    if tags is None:
        return 0, 0
    tags = [strval(v) for v in tags]
    for key, value in zip(tags[::2], tags[1::2]):
        if key == 'version':
            parts = value.split('.')
            if len(parts) >= 2:
                return int(parts[0]), int(parts[1])
    return 0, 0


def make_record(input_row, data, cache):
    donor, cell = input_row['donor'], input_row['specimen']
    stem = f'{donor}-{cell}'
    npz = cache / f'{stem}.npz'
    receipt = cache / f'{stem}.json'
    if receipt.is_file() and npz.is_file():
        r = json.loads(receipt.read_text())
        if r['nwb_sha256'] == input_row['nwb_sha256'] and r['data_sha256'] == hash_file(npz):
            return r
    original = data / f'{stem}.npz'
    if hash_file(original) != input_row['compressed_sha256']:
        raise ValueError('previously pinned current arrays differ')
    url = f"https://api.brain-map.org/api/v2/well_known_file_download/{input_row['nwb_file_id']}?hcsnvoltage=1"
    arrays, rows = {}, []
    for attempt in range(3):
        try:
            with tempfile.TemporaryFile() as temp:
                with urllib.request.urlopen(url, timeout=85) as response:
                    for chunk in iter(lambda: response.read(1 << 20), b''):
                        temp.write(chunk)
                if temp.tell() != input_row['nwb_bytes']:
                    raise ValueError('downloaded size differs from bound NWB')
                temp.seek(0)
                if hashlib.file_digest(temp, 'sha256').hexdigest() != input_row['nwb_sha256']:
                    raise ValueError('downloaded SHA differs from bound NWB')
                temp.seek(0)
                with h5py.File(temp) as h, np.load(original, allow_pickle=False) as prev:
                    version = pipeline_version(h)
                    for i, sweep in enumerate(input_row['sweeps']):
                        name = 'Sweep_' + str(sweep['sweep'])
                        group = h['acquisition/timeseries'][name]
                        voltage = group['data']
                        if strval(voltage.attrs['unit']).lower() not in ('volts', 'volt', 'v'):
                            raise ValueError('unexpected voltage unit')
                        rate = float(group['starting_time'].attrs['rate'])
                        per_bin = round(rate * .005)
                        if rate != sweep['sample_rate'] or abs(rate * .005 - per_bin) > 1e-8:
                            raise ValueError('current/voltage rate mismatch')
                        start = float(group['starting_time'][()]); current_start = float(h['stimulus/presentation'][name]['starting_time'][()])
                        if abs(start-current_start) > 1e-8:
                            raise ValueError('unaligned start times')
                        factor = 1000. * (float(voltage.attrs['conversion']) if version >= (1, 1) else 1.)
                        bins = sweep['bins']
                        if len(voltage) // per_bin != bins:
                            raise ValueError('array lengths differ')
                        v = np.median(voltage[:bins * per_bin].astype(float).reshape(bins, per_bin), axis=1) * factor
                        if not np.isfinite(v).all():
                            raise ValueError('non-finite measured voltage')
                        arrays[f'v{i}'] = v.astype('f4')
                        arrays[f'i{i}'] = prev[f'current{i}']
                        arrays[f'n{i}'] = prev[f'counts{i}']
                        rows.append(dict(sweep=sweep['sweep'], stimulus=sweep['stimulus'], bins=bins, voltage_factor_to_mV=factor,
                                         baseline_mV=float(np.median(v[:10])), sample_rate=rate))
            break
        except (OSError, ValueError) as err:
            rows.clear(); arrays.clear()
            if attempt == 2:
                return dict(donor=donor,specimen=cell,status='unavailable',error=str(err),nwb_sha256=input_row['nwb_sha256'])
            time.sleep(1)
    with npz.with_suffix('.tmp').open('wb') as dest:
        np.savez_compressed(dest, **arrays)
    npz.with_suffix('.tmp').replace(npz)
    r = dict(donor=donor, specimen=cell, split=input_row.get('split', 'external'), status='ok', pipeline_version=version,
             nwb_file_id=input_row['nwb_file_id'], nwb_bytes=input_row['nwb_bytes'], nwb_sha256=input_row['nwb_sha256'],
             source_current_sha256=input_row['compressed_sha256'], sweeps=rows, data_sha256=hash_file(npz))
    receipt.write_text(json.dumps(r, indent=2) + '\n')
    print(stem, r['split'], len(rows), flush=True)
    return r


def main():
    p = argparse.ArgumentParser()
    p.add_argument('partition', choices=('development', 'external'))
    p.add_argument('manifest', type=Path)
    p.add_argument('current_data', type=Path)
    args = p.parse_args()
    if args.partition == 'external' and not (HERE / 'seal.json').is_file():
        raise RuntimeError('fit and seal all methods before opening external voltage')
    cache = HERE / 'working' / args.partition
    cache.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(args.manifest.read_text())
    rows = ([r for r in catalog['selected'] if r['split'] in ('train', 'dev')]
            if args.partition == 'development' else [r for r in catalog['records'] if r['status'] == 'ok'])
    with concurrent.futures.ThreadPoolExecutor(2) as workers:
        records = list(workers.map(lambda r: make_record(r, args.current_data, cache), rows))
    obj = dict(parent_manifest_sha256=hash_file(args.manifest), protocol_sha256=hash_file(HERE / 'PROTOCOL.zh.md'),records=records)
    (HERE / f'{args.partition}-sources.json').write_text(json.dumps(obj, indent=2) + '\n')
    if any(r['status'] != 'ok' for r in records):
        raise RuntimeError('see unavailable records in source manifest')


if __name__ == '__main__':
    main()
