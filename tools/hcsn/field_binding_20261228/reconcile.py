"""Cross-check an offline Rust transcript against the archived numeric descriptors and CPU replay."""
import argparse
import json
from pathlib import Path
import tempfile
import run
from source import INDEX, canon, digest, read, require
import trial

SIZES = {'0.1B': 1024, '0.5B': 2048, '1B': 2560}


def read_rows(file):
    rows = []
    for line in file.read_bytes().splitlines():
        row = json.loads(line)
        require(json.dumps(row, allow_nan=False, sort_keys=True).encode() == line, 'canonical log')
        rows.append(row)
    return rows


def descriptors(info, profiles, tables):
    for size, desc in profiles.items():
        for kind in ('stem', 'event'):
            table = tables[size][kind]
            require(digest(canon(table)) == desc[kind+'_sha256'], 'descriptor identity')
            require(table['spec_sha256'] == info['models'][size][kind]['graph'] and
                    table['spec']['layout_sha256'] == info['models'][size][kind]['layout'], 'graph')


def compare(native, python, info, profiles):
    require(len(native) == 13 and len(python) == 4, 'transcript length')
    for runlog in (native, python):
        first = runlog[0]
        require(first['scope'] == 'offline' and first['pins'] == run.FILES, 'source list')
        require(first['adapter'] == {k:digest((run.BASE/k).read_bytes()) for k in ('main.rs','sandbox.rs')},
                'adapter version')
    require(native[0]['rustc'].startswith('rustc ') and len(bytes.fromhex(native[0]['lock'])) == 32,
            'toolchain')
    baseline = {s['size']:s for s in python[1:]}
    numerical = {s['size']:s for s in native[1:4]}
    streams = {(s['size'], s['kind']):s for s in native[4:]}
    require(set(baseline) == set(numerical) == set(profiles) == set(SIZES) and len(streams) == 9,
            'profile count')
    counts = dict(manifests=0, streams=0, stream_rejections=0, local_prepare=0, candidate_rejections=0,
                  published=0, mutable=0, max_primal=0., max_stationarity=0., max_gap=0.,
                  max_difference_in_peak_level_distance=0.)
    for size, d in SIZES.items():
        old, new, desc = baseline[size], numerical[size], profiles[size]
        for item in ('mutable', 'graph', 'layout', 'edit_sha256', 'physical', 'manifests'):
            require(old[item] == new[item], 'Rust host vs CPU '+item)
        for item in ('active', 'blank', 'decoded', 'exact_edited', 'incorrect_parent', 'phrases'):
            require(old['probes'][item] == new['probes'][item], 'probe '+item)
        require(old['transport_source'] == 'archive' and new['transport_source'] in ['archive', 'regenerated'],
                'transport source')
        require(new['probes']['active'] == desc['expected']['first'] and
                new['edit_sha256'] == desc['stem_parts'][2]['payload_sha256'] and
                new['physical'] == desc['stem_elements'] and new['mutable'] == 4*d, 'archive match')
        require(new['probes']['decoded'] == digest(bytes.fromhex(info['data']['values'])) and
                new['probes']['exact_edited'] == new['probes']['phrases'] == 733 and
                new['probes']['blank'] == 32, 'decoded vocabulary')
        difference = abs(old['probes']['peak_distance'] - new['probes']['peak_distance'])
        require(difference < 2e-6, 'readout distance')
        key = 'max_difference_in_peak_level_distance'
        counts[key] = max(counts[key], difference)
        for err, bound in [('primal',2e-7), ('stationarity',1e-8), ('gap',1e-7)]:
            worst = max(old['errors'][err], new['errors'][err])
            require(0 <= worst <= bound, 'numerical discrepancy')
            counts['max_'+err] = max(counts['max_'+err], worst)
        counts['mutable'] += 4*d
        for kind, elements in [('stem', d*d+66*d+28), ('event', 3), ('edit', 4*d)]:
            event = streams[size, kind]
            require(event == dict(scope='offline-original-pft-with-owner-surface-replaced',
                    size=size, kind=kind, manifest=old['manifests'][kind], elements=elements,
                    shards=3 if kind == 'stem' else 2, stream_rejections=10 if kind == 'stem' else 9,
                    candidate_rejections=17 if kind == 'edit' else 0, local_prepare_only=kind == 'edit',
                    published=False), 'Rust case mismatch')
            counts['manifests'] += 1
            counts['streams'] += event['shards']
            for field in ('stream_rejections','candidate_rejections','published'):
                counts[field] += event[field]
            counts['local_prepare'] += event['local_prepare_only']
    return counts


def controls(pins, entries):
    # Regenerate just the declarative graph before solving. No credential or handoff is retained.
    _, rhs = trial.p.targets(pins['data'])
    result = {}
    with tempfile.TemporaryDirectory() as holder:
        for measured in entries[1:]:
            size = measured['size']
            root = Path(holder)/size
            root.mkdir()
            _, _, linked = trial.bind_edit(root, pins['models'][size], size, pins['data'], rhs, entries[0])
            require(linked['graph'] == measured['graph'] and linked['layout'] == measured['layout'],
                    'independent reconstruction')
            result[size] = {k:json.loads(read(root/('control-'+k+'.json'), linked[k]))
                            for k in ['graph', 'layout', 'measure', 'metric', 'residual']}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('native', 'cpu', 'input', 'field'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    native, cpu = read_rows(args.native), read_rows(args.cpu)
    pins = json.loads(read(args.input, trial.PIN))
    profiles = json.loads(read(args.field/'INDEX.json', INDEX))['profiles']
    tables = json.loads((args.field/'DESCRIPTORS.json').read_bytes())
    descriptors(pins, profiles, tables)
    report = dict(counts=compare(native, cpu, pins, profiles), controls=controls(pins, cpu),
                  native=digest(args.native.read_bytes()), cpu=digest(args.cpu.read_bytes()))
    print(json.dumps(report, allow_nan=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
