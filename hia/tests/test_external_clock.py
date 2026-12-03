"""Qualify actual external-clock calculations, typed errors and original sources."""
import argparse
import gzip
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
from external_clock_cases import clock_cases
from external_clock_sources import PROTOCOL, REFERENCE, generate, inventory_sha256, source_controls, source_custody
from external_clock_trace import audit_trace
from test_datetime_calendar import identity

ROOT = Path(__file__).resolve().parents[2]
COMPONENTS = ('duration_units', 'datetime_arithmetic', 'datetime_units')


def preserve(path):
    digest, size = hashlib.sha256(), 0
    target = Path(str(path) + '.gz')
    with path.open('rb') as source, gzip.open(target, 'xb', compresslevel=6) as out:
        while block := source.read(1024 * 1024):
            out.write(block)
            digest.update(block)
            size += len(block)
    checked, count = hashlib.sha256(), 0
    with gzip.open(target, 'rb') as source:
        while block := source.read(1024 * 1024):
            checked.update(block)
            count += len(block)
    require((count, checked.digest()) == (size, digest.digest()), "clock archive round trip differs")
    return {'raw_bytes': size, 'raw_sha256': digest.hexdigest(), 'gzip': binding(target)}


def qualify(args, report):
    require(sys.flags.optimize == 0, "clock qualification cannot disable assertions")
    producer = identity()
    contract_path = ROOT / 'hia/external_clock_contract.json'
    contract = json.loads(contract_path.read_bytes())
    require(contract['reference_commit'] == REFERENCE, "original clock reference differs")
    versions = {'cargo': subprocess.check_output([str(args.cargo), '--version'], text=True),
                'rustc': subprocess.check_output([str(args.rustc), '-vV'], text=True)}
    require(versions['cargo'].startswith('cargo 1.96.1 ')
            and '\nrelease: 1.96.1\n' in versions['rustc']
            and '\nhost: x86_64-unknown-linux-gnu\n' in versions['rustc'],
            "formal external-clock replay requires original Linux Rust 1.96.1")
    for name, expected in contract['oracle_inputs'].items():
        actual = binding(ROOT / 'hia/tests/external_clock_oracle' / name)
        require(all(actual[key] == expected[key] for key in ('bytes', 'sha256')), "original clock observer input differs")
    build_path = args.build / 'build.json'
    build = json.loads(build_path.read_bytes())
    lock = json.loads((ROOT / 'hia/toolchain.json').read_bytes())
    require(build['status'] == 'built' and build['build_mode'] == 'native-selfhost'
            and build['compiler_fixed_point'] and build['compiler_sha256'] == contract['compiler_sha256'],
            "clock native compiler fixed point differs")
    for name, key in [('toolchain.json', 'toolchain_lock_sha256'), ('build.py', 'build_driver_sha256'),
                      ('cargo_build.rs', 'cargo_helper_sha256')]:
        require(binding(ROOT / 'hia' / name)['sha256'] == build[key], "clock native build input differs")
    require(build['toolchain'] == lock and set(build['modules']) == set(lock['modules'])
            and historical_native_count(ROOT, lock) == contract['production_native_modules'], "complete clock native catalog differs")
    for name, row in build['modules'].items():
        require(binding(ROOT / f'hia/{name}.hepta')['sha256'] == row['source_sha256'],
                "production native source differs: " + name)
    archives = []
    require(set(contract['qualified_components_reused']) == set(COMPONENTS), "clock component inventory differs")
    for name in COMPONENTS:
        native = build['modules'][name]
        component = json.loads((ROOT / f'hia/{name}_buffer_contract.json').read_bytes())
        frozen = contract['qualified_components_reused'][name]
        require(native['source_sha256'] == component['source_sha256'] == frozen['source_sha256']
                and native['core_sha256'] == component['core_sha256'] == frozen['core_sha256']
                and binding(args.build / (name + '.o'))['sha256'] == frozen['object_sha256'],
                "qualified clock machine object differs: " + name)
        archive = binding(args.build / f'libcodex_hia_{name}.a')
        require(archive['sha256'] == native['codex_link_abi']['archive_sha256'] == frozen['archive_sha256'],
                "qualified clock archive differs: " + name)
        archives.append(archive)
    platform_sources = []
    inventory, sources, protocol = source_custody(args.original_repo, platform_report=platform_sources)
    require(len(inventory) == contract['complete_original_rust_files']
            and inventory_sha256(inventory) == contract['source_inventory_sha256'],
            "complete original/current app-server source differs")
    for key in ('bytes', 'sha256'):
        require(binding(ROOT / PROTOCOL)[key] == contract['protocol'][key], "original clock response type differs")
    inventory_path = args.output / 'app-server-source-inventory.json'
    inventory_path.write_text(json.dumps(inventory, indent=2) + '\n')
    platform_path = args.output / 'app-server-platform-source-inventory.json'
    platform_path.write_text(json.dumps(platform_sources, indent=2) + '\n')
    controls_path = args.output / 'source-controls.json'
    controls_path.write_text(json.dumps(source_controls(args.original_repo), indent=2) + '\n')
    generated, fragments = generate(sources, protocol)
    require(fragments == contract['calculation_fragments'], "actual clock calculation source differs")
    methods = args.output / 'production_methods.rs'
    methods.write_text(generated)
    require(binding(methods)['sha256'] == contract['generated_source_sha256'], "generated clock observer source differs")
    transport = binding(ROOT / 'hia/external_clock.rs')
    harness = binding(Path(__file__).with_name('external_clock_callers.rs'))
    for name, actual in [('transport', transport), ('harness', harness)]:
        require(all(actual[key] == contract[name][key] for key in ('bytes', 'sha256')), "clock transport or replay differs")
    report.update(producer=producer, contract=binding(contract_path), native_build=binding(build_path),
                  linked_native=archives, source_inventory=binding(inventory_path),
                  platform_source_inventory=binding(platform_path), methods=binding(methods),
                  source_controls=binding(controls_path),
                  transport=transport, harness=harness, error_backtrace_observer_environment={
                      'RUST_BACKTRACE': '0', 'RUST_LIB_BACKTRACE': '0'})
    _, custody = compile_original(ROOT, args.original_lock, args.cargo, args.rustc, args.output,
                                  contract, 'hia/tests/external_clock_oracle')
    report['original'] = {'receipt': binding(args.output / 'original-custody.json'),
                          'toolchain': custody['toolchain'], 'executable': custody['executable']}
    messages = [json.loads(line) for line in (args.output / 'build.stdout').read_bytes().splitlines()]
    libraries = {}
    for name in ('chrono', 'anyhow'):
        paths = [Path(path) for row in messages if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == name for path in row['filenames'] if path.endswith('.rlib')]
        require(len(paths) == 1 and paths[0].is_relative_to(args.output / 'target'),
                "original clock observer has no unique fresh library")
        libraries[name] = binding(paths[0])
        (args.output / ('linked-original-' + name + '.rlib')).write_bytes(paths[0].read_bytes())
    report['linked_original'] = libraries
    inputs = args.output / 'inputs.bin'
    count = 0
    with inputs.open('xb') as stream:
        for frame in clock_cases():
            stream.write(struct.pack('<5Q', *frame))
            count += 1
    require(count == contract['input_cases'] and binding(inputs)['sha256'] == contract['input_sha256'],
            "complete frozen external-clock corpus differs")
    report['inputs'] = preserve(inputs)
    env = dict(os.environ, CODEX_EXTERNAL_CLOCK_METHODS=str(methods), RUST_BACKTRACE='0', RUST_LIB_BACKTRACE='0')
    report['modes'] = {}
    for mode in ('default', 'native'):
        executable = args.output / ('external-clock-' + mode)
        command = [str(args.rustc), '--edition=2024', harness['path'],
                   '--extern', 'chrono=' + libraries['chrono']['path'],
                   '--extern', 'anyhow=' + libraries['anyhow']['path'],
                   '-L', 'dependency=' + str(Path(libraries['chrono']['path']).parent), '-o', str(executable)]
        if mode == 'native':
            command += ['--cfg', 'feature="hia-native"', '-L', 'native=' + str(args.build)]
            for name in COMPONENTS:
                command += ['-l', 'static=codex_hia_' + name]
        item = {'compile_argv': command}
        report['modes'][mode] = item
        compiled = subprocess.run(command, env=env, capture_output=True, timeout=60)
        for stream in ('stdout', 'stderr'):
            (args.output / (mode + '-compile.' + stream)).write_bytes(getattr(compiled, stream))
        item['compile_returncode'] = compiled.returncode
        require(compiled.returncode == 0, "actual external-clock replay did not compile")
        item['executable'] = binding(executable)
        symbols = subprocess.check_output(['nm', '--defined-only', str(executable)])
        (args.output / (mode + '-symbols.txt')).write_bytes(symbols)
        item['native_symbols'] = {name: sum(line.split()[-1:] == [('codex_hia_' + name).encode()]
                                          for line in symbols.splitlines()) for name in COMPONENTS}
        require(all(value == (1 if mode == 'native' else 0) for value in item['native_symbols'].values()),
                "external-clock native/default linkage differs")
        trace = args.output / (mode + '-observations.bin')
        started = time.monotonic()
        with trace.open('xb') as stream:
            executed = subprocess.run([str(executable), str(inputs)], env=env,
                                      stdout=stream, stderr=subprocess.PIPE, timeout=120)
        item['execution_seconds'] = time.monotonic() - started
        (args.output / (mode + '-replay.stderr')).write_bytes(executed.stderr)
        item['returncode'] = executed.returncode
        item['trace'] = preserve(trace)
        require(executed.returncode == 0, "actual original/current external-clock caller differs")
        text = executed.stderr.decode()
        require(text.startswith('EXTERNAL_CLOCK_REPORT=') and text.count('\n') == 1,
                "complete external-clock observation counts are missing or repeated")
        observed = json.loads(text.split('=', 1)[1])
        require(observed.pop('native_enabled') == (mode == 'native'), "clock caller feature selection differs")
        decoded, comparisons = audit_trace(trace, inputs)
        require(decoded == observed == contract['observations']
                and comparisons == contract['comparisons_per_mode'], "complete external-clock accounting differs")
        require(item['trace']['raw_bytes'] == contract['trace_raw_bytes']
                and item['trace']['raw_sha256'] == contract['trace_raw_sha256'], "complete clock transcript differs")
        item.update(observations=observed, independently_decoded_comparisons=comparisons)
    terminal_platform = []
    require(identity() == producer
            and source_custody(args.original_repo, platform_report=terminal_platform)[0] == inventory
            and terminal_platform == platform_sources
            and all(binding(Path(row['path'])) == row for row in [*archives, *libraries.values()]),
            "clock production source or a linked implementation changed")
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
            "clock qualification output must be outside source and the native build")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'codex.hia.external-clock-callers.v1', 'passed': False,
              'started_unix': time.time(), 'controller': binding(Path(__file__).resolve()),
              'scope': 'Two actual external-clock calculations, concrete errors and complete 246-file source custody',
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
