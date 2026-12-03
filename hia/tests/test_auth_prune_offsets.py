"""Qualify actual login/pruning offsets against the immutable original Chrono."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import threading
import time
import traceback

sys.dont_write_bytecode = True
from datetime_order_custody import historical_native_count
from auth_prune_cases import offset_cases
from auth_prune_sources import REFERENCE, generate, inventory_sha256, source_custody
from datetime_calendar_oracle.custody import binding, compile_original, require
from test_datetime_calendar import identity

ROOT = Path(__file__).resolve().parents[2]


def replay(executable, corpus, output):
    transcript = {}
    started = time.monotonic()
    with corpus.open('rb') as source, (output / 'run.stderr').open('xb') as stderr:
        process = subprocess.Popen([str(executable)], stdin=source, stdout=subprocess.PIPE, stderr=stderr)

        def collect():
            digest = hashlib.sha256()
            size = 0
            try:
                with gzip.open(output / 'observations.bin.gz', 'xb', compresslevel=1) as archive:
                    for chunk in iter(lambda: process.stdout.read(65536), b''):
                        archive.write(chunk)
                        digest.update(chunk)
                        size += len(chunk)
                transcript.update(raw_bytes=size, raw_sha256=digest.hexdigest())
            except BaseException:
                transcript['exception'] = traceback.format_exc()

        reader = threading.Thread(target=collect)
        reader.start()
        try:
            returncode = process.wait(timeout=120)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        finally:
            reader.join(timeout=30)
            transcript['wall_seconds'] = time.monotonic() - started
            (output / 'transcript-status.json').write_text(json.dumps(transcript, indent=2) + '\n')
    require(not reader.is_alive() and 'exception' not in transcript, "complete transcript recording failed")
    transcript.update(returncode=returncode, stderr=binding(output / 'run.stderr'),
                      gzip=binding(output / 'observations.bin.gz'))
    require(returncode == 0, "actual original/native production calculation differs")
    digest, size = hashlib.sha256(), 0
    with gzip.open(output / 'observations.bin.gz', 'rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            digest.update(chunk)
            size += len(chunk)
    require(size == transcript['raw_bytes'] and digest.hexdigest() == transcript['raw_sha256'],
            "complete recorded trace did not read back exactly")
    return transcript


def qualify(args, report):
    require(sys.flags.optimize == 0, "qualification cannot disable assertions")
    producer = identity()
    contract = json.loads((ROOT / 'hia/auth_prune_offset_contract.json').read_bytes())
    require(contract['reference_commit'] == REFERENCE, "immutable caller reference differs")
    build = json.loads((args.build / 'build.json').read_bytes())
    lock = json.loads((ROOT / 'hia/toolchain.json').read_bytes())
    require(build['status'] == 'built' and build['build_mode'] == 'native-selfhost'
            and build['compiler_fixed_point'] and build['compiler_sha256'] == contract['compiler_sha256'],
            "native compiler fixed point differs")
    for name, key in [('toolchain.json', 'toolchain_lock_sha256'),
                      ('build.py', 'build_driver_sha256'), ('cargo_build.rs', 'cargo_helper_sha256')]:
        require(binding(ROOT / 'hia' / name)['sha256'] == build[key], "native build input differs")
    require(build['toolchain'] == lock and set(build['modules']) == set(lock['modules'])
            and historical_native_count(ROOT, lock) == contract['production_native_modules'], "complete native catalog differs")
    for name, row in build['modules'].items():
        require(binding(ROOT / f'hia/{name}.hepta')['sha256'] == row['source_sha256'],
                'production native source differs: ' + name)
    archives = []
    require(set(contract['qualified_components_reused']) == {'duration_units', 'datetime_arithmetic'},
            "production date component set differs")
    for name, frozen in contract['qualified_components_reused'].items():
        row = build['modules'][name]
        component = json.loads((ROOT / f'hia/{name}_buffer_contract.json').read_bytes())
        require(row['source_sha256'] == component['source_sha256'] == frozen['source_sha256']
                and row['core_sha256'] == component['core_sha256'] == frozen['core_sha256']
                and binding(args.build / f'{name}.o')['sha256'] == frozen['object_sha256'],
                "machine object differs from its original qualified component")
        archive = binding(args.build / f'libcodex_hia_{name}.a')
        require(archive['sha256'] == row['codex_link_abi']['archive_sha256'], "native link archive differs")
        archives.append(archive)
    inventory, originals, currents = source_custody(args.original_repo)
    require(len(inventory) == contract['complete_original_rust_files']
            and inventory_sha256(inventory) == contract['source_inventory_sha256'],
            "complete original/current login and memory source differs")
    (args.output / 'source-inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')
    generated, fragments = generate(originals, currents)
    require(fragments == contract['calculation_fragments'], "actual calculation fragments differ")
    methods = args.output / 'production_calculations.rs'
    methods.write_text(generated)
    require(binding(methods)['sha256'] == contract['generated_source_sha256'], "actual calculation observer differs")
    transport = binding(ROOT / 'hia/datetime_offset.rs')
    require(all(transport[key] == contract['transport'][key] for key in ('bytes', 'sha256')),
            "production native transport differs")
    report.update(producer=producer, native_build=binding(args.build / 'build.json'),
                  linked_native=archives, source_inventory=binding(args.output / 'source-inventory.json'),
                  complete_original_rust_files=len(inventory), methods=fragments,
                  generated_source=binding(methods), transport=transport,
                  contract=binding(ROOT / 'hia/auth_prune_offset_contract.json'))
    component = json.loads((ROOT / 'hia/datetime_arithmetic_buffer_contract.json').read_bytes())
    _, custody = compile_original(ROOT, args.original_lock, args.cargo, args.rustc, args.output,
                                  component, 'hia/tests/datetime_arithmetic_oracle')
    require(custody['toolchain']['rustc_version'].startswith('rustc 1.96.1 ')
            and custody['toolchain']['cargo_version'].startswith('cargo 1.96.1 '),
            "formal original replay requires the exact Rust/Cargo 1.96.1 toolchain")
    report['original'] = {'receipt': binding(args.output / 'original-custody.json'),
                          'toolchain': custody['toolchain'], 'executable': custody['executable']}
    messages = [json.loads(line) for line in (args.output / 'build.stdout').read_bytes().splitlines()]
    libraries = [Path(name) for row in messages if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == 'chrono' for name in row['filenames'] if name.endswith('.rlib')]
    require(len(libraries) == 1, "fresh original Chrono library is missing or duplicated")
    chrono = libraries[0].resolve(strict=True)
    require(chrono.is_relative_to(args.output / 'target'), "original library escaped its fresh target")
    report['linked_chrono'] = binding(chrono)
    archived = args.output / 'linked-original-chrono.rlib'
    archived.write_bytes(chrono.read_bytes())
    report['linked_chrono_archive'] = binding(archived)
    require(report['linked_chrono_archive']['sha256'] == report['linked_chrono']['sha256'],
            "retained original Chrono library differs")
    corpus = args.output / 'inputs.bin'
    count = 0
    with corpus.open('xb') as stream:
        for seconds, nanos in offset_cases():
            stream.write(struct.pack('<2Q', seconds & ((1 << 64) - 1), nanos))
            count += 1
    require(count == contract['input_cases'] and binding(corpus)['sha256'] == contract['input_sha256'],
            "complete frozen operand corpus differs")
    with gzip.open(args.output / 'inputs.bin.gz', 'xb') as archive:
        archive.write(corpus.read_bytes())
    report['inputs'] = {**binding(corpus), 'gzip': binding(args.output / 'inputs.bin.gz')}
    executable = args.output / 'auth-prune-callers'
    command = [str(args.rustc), '--edition=2024', '--cfg', 'feature="hia-native"',
               str(Path(__file__).with_name('auth_prune_callers.rs')), '--extern', 'chrono=' + str(chrono),
               '-L', 'dependency=' + str(chrono.parent), '-L', 'native=' + str(args.build),
               '-l', 'static=codex_hia_duration_units', '-l', 'static=codex_hia_datetime_arithmetic',
               '-o', str(executable)]
    report.update(compile_argv=command, replay_source=binding(Path(__file__).with_name('auth_prune_callers.rs')))
    compiled = subprocess.run(command, env=dict(os.environ, CODEX_AUTH_PRUNE_METHODS=str(methods)),
                              capture_output=True, timeout=60)
    for stream in ('stdout', 'stderr'):
        (args.output / ('compile.' + stream)).write_bytes(getattr(compiled, stream))
    report['compile_returncode'] = compiled.returncode
    require(compiled.returncode == 0, "actual caller replay failed to compile")
    report['executable'] = binding(executable)
    report['trace'] = replay(executable, corpus, args.output)
    matches = re.findall(rb'AUTH_PRUNE_REPORT=(\{[^\n]+\})', (args.output / 'run.stderr').read_bytes())
    require(len(matches) == 1, "actual complete observation accounting is missing or duplicated")
    counts = json.loads(matches[0])
    require(counts == contract['observations'] and counts['input_cases'] == count
            and counts['comparisons'] == count * 9, "complete original/native observation accounting differs")
    report['observations'] = counts
    require(report['trace']['raw_bytes'] == count * 9 * 104 == contract['trace_raw_bytes']
            and report['trace']['raw_sha256'] == contract['trace_raw_sha256'],
            "complete original/native comparison transcript differs")
    require(identity() == producer and source_custody(args.original_repo)[0] == inventory
            and binding(chrono) == report['linked_chrono']
            and all(binding(Path(row['path'])) == row for row in archives), "source or linked implementation changed")
    report['passed'] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('build', 'original-repo', 'original-lock', 'cargo', 'rustc', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    for name in ('build', 'original_repo', 'original_lock', 'cargo', 'rustc'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    args.output = args.output.resolve()
    require(not args.output.is_relative_to(ROOT) and not args.output.is_relative_to(args.build),
            "qualification output must be outside production source and native output")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'codex.hia.auth-prune-offset-callers.v1', 'passed': False,
              'started_unix': time.time(), 'controller': binding(Path(__file__).resolve()),
              'scope': 'Three actual date calculations and comparisons, exact panic payloads and clock reads',
              'clock_seam': 'Utc::now() -> identical counting clock in both actual production calculation fragments',
              'prune_observation_seam': 'The original continue branch observes false; reaching deletion observes true.',
              'operand_preparation': 'The exact original calculation constructs each peer boundary and its immediate nanosecond neighbors; unavailable boundaries/neighbors use the recorded epoch fallback.',
              'whole_production_crates_qualified': False, 'chrono_removed': False, 'legacy_retirement': False}
    try:
        qualify(args, report)
    except BaseException:
        report['exception'] = traceback.format_exc()
        raise
    finally:
        report['finished_unix'] = time.time()
        target = args.output / 'report.json'
        target.write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps({'passed': report['passed'], 'report': binding(target)}), flush=True)


if __name__ == '__main__':
    main()
