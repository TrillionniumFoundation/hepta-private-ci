"""Qualify three complete state timestamp functions against original Chrono."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
from datetime_order_custody import historical_native_count
from datetime_calendar_oracle.custody import binding, compile_original, require
from state_timestamp_cases import timestamp_cases
from state_timestamp_sources import REFERENCE, generate, physical_inventory, source_custody
from state_timestamp_trace import audit_trace
from test_datetime_calendar import identity
from test_datetime_units import preserve

ROOT = Path(__file__).resolve().parents[2]


def inventory_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def qualify(args, report):
    require(sys.flags.optimize == 0, "timestamp qualification cannot disable assertions")
    producer = identity()
    contract_path = ROOT / 'hia/state_timestamp_contract.json'
    contract = json.loads(contract_path.read_bytes())
    require(contract['reference_commit'] == REFERENCE, "original caller reference differs")
    require(binding(ROOT / 'hia/state_retention_contract.json')['sha256']
            == contract['original_retention_contract_sha256'], "older retention contract changed")
    for name, expected in contract['oracle_inputs'].items():
        actual = binding(ROOT / 'hia/tests/state_timestamp_oracle' / name)
        require(all(actual[key] == expected[key] for key in ('bytes', 'sha256')),
                "original timestamp observer input changed: " + name)
    build_path = args.build / 'build.json'
    build = json.loads(build_path.read_bytes())
    lock = json.loads((ROOT / 'hia/toolchain.json').read_bytes())
    require(build['status'] == 'built' and build['build_mode'] == 'native-selfhost'
            and build['compiler_fixed_point']
            and build['compiler_sha256'] == contract['compiler_sha256'], "native fixed point differs")
    for name, key in [('toolchain.json', 'toolchain_lock_sha256'),
                      ('build.py', 'build_driver_sha256'), ('cargo_build.rs', 'cargo_helper_sha256')]:
        require(binding(ROOT / 'hia' / name)['sha256'] == build[key], "native build input differs")
    require(build['toolchain'] == lock and set(build['modules']) == set(lock['modules'])
            and historical_native_count(ROOT, lock) == contract['production_native_modules'],
            "complete production native catalog differs")
    for name, row in build['modules'].items():
        require(binding(ROOT / f'hia/{name}.hepta')['sha256'] == row['source_sha256'],
                "production native source differs: " + name)
    component = json.loads((ROOT / 'hia/datetime_units_buffer_contract.json').read_bytes())
    native = build['modules']['datetime_units']
    frozen = contract['qualified_component_reused']
    require(native['source_sha256'] == component['source_sha256'] == frozen['source_sha256']
            and native['core_sha256'] == component['core_sha256'] == frozen['core_sha256']
            and binding(args.build / 'datetime_units.o')['sha256'] == frozen['object_sha256'],
            "qualified timestamp machine object differs")
    archive = binding(args.build / 'libcodex_hia_datetime_units.a')
    require(archive['sha256'] == native['codex_link_abi']['archive_sha256'] == frozen['archive_sha256'],
            "qualified timestamp archive differs")
    physical = physical_inventory()
    inventory = source_custody(args.original_repo)
    require(len(inventory) == contract['complete_original_rust_files']
            and inventory_digest(inventory) == contract['source_inventory_sha256'],
            "complete original/current state source differs")
    inventory_path = args.output / 'state-source-inventory.json'
    inventory_path.write_text(json.dumps(inventory, indent=2) + '\n')
    physical_path = args.output / 'physical-state-source-inventory.json'
    physical_path.write_text(json.dumps(physical, indent=2) + '\n')
    methods = args.output / 'production_timestamp_functions.rs'
    methods.write_text(generate())
    require(binding(methods)['sha256'] == contract['generated_source_sha256'],
            "complete production timestamp functions differ")
    transport = binding(ROOT / 'hia/datetime_timestamp.rs')
    harness = binding(Path(__file__).with_name('state_timestamp_callers.rs'))
    for name, actual in [('transport', transport), ('harness', harness)]:
        require(all(actual[key] == contract[name][key] for key in ('bytes', 'sha256')),
                "production timestamp transport or replay differs")
    report.update(producer=producer, native_build=binding(build_path), linked_native=archive,
                  contract=binding(contract_path), source_inventory=binding(inventory_path),
                  physical_source_inventory=binding(physical_path), methods=binding(methods),
                  transport=transport, harness=harness)
    versions = {'cargo': subprocess.check_output([str(args.cargo), '--version'], text=True),
                'rustc': subprocess.check_output([str(args.rustc), '-vV'], text=True)}
    require(versions['cargo'].startswith('cargo 1.96.1 ')
            and '\nrelease: 1.96.1\n' in versions['rustc']
            and '\nhost: x86_64-unknown-linux-gnu\n' in versions['rustc'],
            "formal timestamp replay requires the original Linux Rust 1.96.1 toolchain")
    _, custody = compile_original(ROOT, args.original_lock, args.cargo, args.rustc, args.output,
                                  contract, 'hia/tests/state_timestamp_oracle')
    report['original'] = {'receipt': binding(args.output / 'original-custody.json'),
                          'toolchain': custody['toolchain'], 'executable': custody['executable']}
    messages = [json.loads(line) for line in (args.output / 'build.stdout').read_bytes().splitlines()]
    libraries = {}
    for name in ('chrono', 'anyhow'):
        paths = [path for row in messages if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == name for path in row['filenames'] if path.endswith('.rlib')]
        require(len(paths) == 1, "original replay has no unique library: " + name)
        path = Path(paths[0]).resolve(strict=True)
        require(path.is_relative_to(args.output / 'target'), "original library escaped its fresh target")
        libraries[name] = binding(path)
        (args.output / ('linked-original-' + name + '.rlib')).write_bytes(path.read_bytes())
    report['linked_original'] = libraries
    inputs = args.output / 'inputs.bin'
    count = 0
    with inputs.open('xb') as stream:
        for operation, value, nanos in timestamp_cases():
            stream.write(struct.pack('<3Q', operation, value & ((1 << 64) - 1), nanos))
            count += 1
    require(count == contract['input_cases'] and binding(inputs)['sha256'] == contract['input_sha256'],
            "complete frozen timestamp corpus differs")
    report['inputs'] = preserve(args.output / 'inputs.bin.gz', inputs.read_bytes())
    env = dict(os.environ, CODEX_STATE_TIMESTAMP_METHODS=str(methods))
    report['modes'] = {}
    for mode in ('default', 'native'):
        executable = args.output / ('state-timestamp-' + mode)
        command = [str(args.rustc), '--edition=2024', harness['path'],
                   '--extern', 'chrono=' + libraries['chrono']['path'],
                   '--extern', 'anyhow=' + libraries['anyhow']['path'],
                   '-L', 'dependency=' + str(Path(libraries['chrono']['path']).parent),
                   '-o', str(executable)]
        if mode == 'native':
            command += ['--cfg', 'feature="hia-native"', '-L', 'native=' + str(args.build),
                        '-l', 'static=codex_hia_datetime_units']
        item = {'compile_argv': command}
        report['modes'][mode] = item
        compiled = subprocess.run(command, env=env, capture_output=True, timeout=60)
        for stream in ('stdout', 'stderr'):
            (args.output / (mode + '-compile.' + stream)).write_bytes(getattr(compiled, stream))
        item['compile_returncode'] = compiled.returncode
        require(compiled.returncode == 0, "complete production caller replay failed to compile")
        item['executable'] = binding(executable)
        symbols = subprocess.check_output(['nm', '--defined-only', str(executable)])
        (args.output / (mode + '-symbols.txt')).write_bytes(symbols)
        count_symbol = sum(line.split()[-1:] == [b'codex_hia_datetime_units'] for line in symbols.splitlines())
        require(count_symbol == (1 if mode == 'native' else 0), "native/default linkage differs")
        trace = args.output / (mode + '-observations.bin')
        with trace.open('xb') as stream:
            executed = subprocess.run([str(executable), str(inputs)], env=env,
                                      stdout=stream, stderr=subprocess.PIPE, timeout=120)
        (args.output / (mode + '-replay.stderr')).write_bytes(executed.stderr)
        item['returncode'] = executed.returncode
        item['trace'] = preserve(args.output / (mode + '-observations.bin.gz'), trace.read_bytes())
        require(executed.returncode == 0, "actual original/current timestamp caller differs")
        text = executed.stderr.decode()
        require(text.startswith('STATE_TIMESTAMP_REPORT=') and text.count('\n') == 1,
                "complete caller observation counts are missing or duplicated")
        observed = json.loads(text.split('=', 1)[1])
        require(observed.pop('native_enabled') == (mode == 'native'), "caller feature selection differs")
        decoded, comparisons = audit_trace(trace, inputs)
        require(decoded == observed == contract['observations']
                and comparisons == contract['comparisons_per_mode'], "complete caller accounting differs")
        require(item['trace']['raw_bytes'] == contract['trace_raw_bytes']
                and item['trace']['raw_sha256'] == contract['trace_raw_sha256'],
                "complete caller transcript differs from the frozen original behavior")
        item.update(observations=observed, independently_decoded_comparisons=comparisons,
                    native_symbol_count=count_symbol)
    require(identity() == producer and source_custody(args.original_repo) == inventory
            and physical_inventory() == physical and binding(Path(archive['path'])) == archive
            and all(binding(Path(row['path'])) == row for row in libraries.values()),
            "production source or a linked implementation changed")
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
            "timestamp output must be outside source and production native output")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'codex.hia.state-timestamp-callers.v1', 'passed': False,
              'started_unix': time.time(), 'controller': binding(Path(__file__).resolve()),
              'scope': 'Three complete state timestamp functions, exact DateTime fields and full error strings',
              'whole_production_crate_qualified': False, 'chrono_removed': False, 'legacy_retirement': False}
    try:
        qualify(args, report)
    except BaseException:
        report['exception'] = traceback.format_exc()
        raise
    finally:
        report['finished_unix'] = time.time()
        path = args.output / 'report.json'
        path.write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps({'passed': report['passed'], 'report': binding(path)}), flush=True)


if __name__ == '__main__':
    main()
