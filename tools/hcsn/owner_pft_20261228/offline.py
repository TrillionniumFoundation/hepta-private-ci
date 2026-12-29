"""Run PFT V1 checks in an isolated temporary project, with no network or owner."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from field import SIZES, NATIVE, canon, digest, need, parent, read, write_job

PHYSICAL = '817300a013e4d7c6ccbdcbb8a620d6f8736b4973064991573b24ca37476b727a'
ROOT = Path(__file__).resolve().parent
TOML = """
[workspace]
[package]
name = "offline-owner-pft"
version = "0.0.0"
edition = "2024"
publish = false
[dependencies]
sha2 = "=0.10.9"
serde_json = "1"
"""


def jobs(root):
    native = json.loads(read(root/'native.json', NATIVE))
    physical = json.loads(read(root/'PHYSICAL.json', PHYSICAL))
    need(physical['source'] == NATIVE, 'HIA profile')
    code = {p.name:digest(p.read_bytes()) for p in [root/'field.py', *sorted((root/'src').glob('*.rs'))]}
    code['generator_hia'] = native['build']['source_sha256']
    result = {}
    for spec, report in zip(physical['profiles'], native['results']):
        size = spec['size']
        need(size == report['size'], 'model order')
        (root/(size+'.prior')).write_bytes(parent(SIZES[size]))
        for s, row in enumerate(report['rows']):
            need(row['successes'] == s, 'row order')
            folder = root/f'{size}.s{s}'
            result[size,s] = write_job(folder, spec, report, row, code)
    need(len(result) == 15, 'model coverage')
    return result


def check_rust(rows, expected):
    need(len(rows) == len(expected) == 15, 'row count')
    for row, key in zip(rows, list(expected)):
        target = expected[key]
        for field in ['size', 'successes', 'patch', 'manifest', 'handoff']:
            need(row[field] == target[field], field)
        for field, value in [('stream_rejections',9), ('boundary_rejections',17), ('cross_rejections',5),
                             ('target_generation',2), ('q24_probes',9), ('prepared_offline',True),
                             ('activated',False), ('published',False), ('sibling_layout_accepted',True)]:
            need(row[field] == value, field)


def command(*args):
    env = dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_TARGET_DIR=str(ROOT/'target'),
               RAYON_NUM_THREADS='1', CARGO_BUILD_JOBS='1')
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, env=env, timeout=450)
    if r.returncode:
        raise RuntimeError((r.stdout[-600:], r.stderr[-3000:]))
    return r.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-only', action='store_true')
    args = parser.parse_args()
    expected = jobs(ROOT)
    if args.python_only:
        for row in expected.values():
            sys.stdout.buffer.write(canon(row))
        return
    (ROOT/'Cargo.toml').write_text(TOML)
    command('cargo', 'build', '--offline', '--release', '-j', '1')
    path = ROOT/'target/release'/('offline-owner-pft.exe' if os.name == 'nt' else 'offline-owner-pft')
    rows = [json.loads(line) for line in command(str(path), str(ROOT)).splitlines()]
    check_rust(rows, expected)
    header = dict(scope='offline owner-shaped local check, no owner service', rustc=command('rustc','--version').strip(),
                  lock=digest((ROOT/'Cargo.lock').read_bytes()), physical=PHYSICAL,
                  cases=digest(canon(list(expected.values()))), rows=digest(canon(rows)))
    print(json.dumps(header, sort_keys=True))
    for row in rows:
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
