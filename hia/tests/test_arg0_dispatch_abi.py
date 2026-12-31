#!/usr/bin/env python3
"""Exercise both real arg0 exports; this is not the original Rust owner oracle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
INVALID, SHORT, LIMIT = 0xFFFFFFFF, 0xFFFFFFFE, 1 << 20
PREFIX, SUFFIX = bytes(range(1, 34)), bytes(range(128, 177))
ALIASES = [b'codex-execve-wrapper', b'codex-linux-sandbox', b'apply_patch', b'applypatch']
FLAGS = [b'--codex-run-as-arg0-exec-helper', b'--codex-run-as-fs-helper',
         b'--run-as-windows-sandbox', b'--codex-run-as-apply-patch']


def identity(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def frame(flags, name=b'', argument=b''):
    return struct.pack('<4I', 1, flags, len(name), len(argument)) + name + argument


def route(flags, name, argument):
    """Independent byte contract model, explicitly not original Rust execution."""
    if flags == 1 and name == ALIASES[0]: return 1
    if name == ALIASES[1]: return 2
    if name in ALIASES[2:]: return 3
    if flags == 1 and argument == FLAGS[0]: return 4
    if argument == FLAGS[1]: return 5
    if flags == 2 and argument == FLAGS[2]: return 6
    if argument == FLAGS[3]: return 7
    return 0


def expected(raw, capacity, workspace, declared):
    source_size, output_size, workspace_size = declared
    if not 16 <= source_size <= LIMIT or output_size > LIMIT or workspace_size != 0:
        return INVALID, b''
    version, flags, name_size, argument_size = struct.unpack_from('<4I', raw)
    if version != 1 or flags > 2 or 16 + name_size + argument_size != source_size:
        return INVALID, b''
    if output_size < 8: return SHORT, b''
    result = route(flags, raw[16:16+name_size], raw[16+name_size:])
    return 8, struct.pack('<2I', 1, result)


def cases():
    rows = []
    def add(label, raw, capacity=8, workspace=0, declared=None):
        declared = declared or [len(raw), capacity, workspace]
        code, reply = expected(raw, capacity, workspace, declared)
        rows.append({'label': label, 'source_hex': raw.hex(), 'capacity': capacity,
                     'workspace': workspace, 'declared': declared, 'code': code, 'reply_hex': reply.hex()})
    for flags in range(3):
        for i, name in enumerate([b'codex', b'', *ALIASES]):
            for j, argument in enumerate([b'', *FLAGS]):
                add(f'routes-{flags}-{i}-{j}', frame(flags, name, argument))
        for i, token in enumerate([*ALIASES, *FLAGS]):
            variants = [b'x'+token, token+b'x', token.upper(), token[1:], token[:-1],
                        token[:len(token)//2]+b'\0'+token[len(token)//2:]]
            for j, value in enumerate(variants):
                add(f'exact-{flags}-{i}-{j}', frame(flags, value if i < 4 else b'codex',
                                                  value if i >= 4 else b''))
        for i, name in enumerate(ALIASES):
            add(f'alias-before-nonutf8-{flags}-{i}', frame(flags, name, b'\xff\xfe\x80'))
        for i, name in enumerate([b'/usr/bin/apply_patch', b'apply_patch.exe', b'apply_patch ',
                                  b'codex-linux-sandbox\0', '补丁'.encode(), b'\xff']):
            add(f'no-normalization-{flags}-{i}', frame(flags, name, FLAGS[3] if i == 5 else b''))
    assert len(rows) == 264
    valid = frame(1, b'codex', FLAGS[1])
    malformed = [valid[:n] for n in (0, 1, 4, 8, 12, 15)]
    for offset, value in [(0, 0), (0, 2), (4, 3), (4, 0xFFFFFFFF),
                          (8, 0), (8, 0xFFFFFFFF), (12, 0), (12, 0xFFFFFFFF)]:
        raw = bytearray(valid); struct.pack_into('<I', raw, offset, value); malformed.append(bytes(raw))
    malformed += [valid[:-1], valid+b'\0']
    for i, raw in enumerate(malformed): add(f'malformed-before-short-{i}', raw, capacity=0)
    assert len(rows) == 280
    for capacity in range(8): add(f'short-{capacity}', valid, capacity=capacity)
    for capacity in (9, 15, 64, LIMIT): add(f'output-tail-{capacity}', valid, capacity=capacity)
    for workspace in (1, 8, 33): add(f'workspace-{workspace}', valid, workspace=workspace)
    for dimension in range(3):
        for value in (LIMIT+1, 1 << 63, (1 << 64)-1):
            declared = [len(valid), 8, 0]; declared[dimension] = value
            add(f'declared-{dimension}-{value}', valid, declared=declared)
    add('maximum-source', frame(1, b'x'*(LIMIT-16)))
    add('source-over-maximum', frame(1, b'x'*(LIMIT-15)), capacity=0)
    assert len(rows) == 306 and len({r['label'] for r in rows}) == len(rows)
    return rows


def guarded(raw, fill):
    payload = raw if isinstance(raw, bytes) else bytes([fill])*raw
    memory = ctypes.create_string_buffer(PREFIX+payload+SUFFIX, len(PREFIX)+len(payload)+len(SUFFIX))
    return memory, ctypes.cast(ctypes.byref(memory, len(PREFIX)), ctypes.c_void_p), memory.raw


def run_symbol(library, symbol, rows, directory):
    loaded = ctypes.CDLL(str(library))
    function = getattr(loaded, symbol)
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64]*3
    function.restype = ctypes.c_uint64
    transcript = directory/(symbol+'.jsonl')
    verified = 0
    with transcript.open('x') as out:
        for row in rows:
            raw = bytes.fromhex(row['source_hex'])
            source, sp, source_before = guarded(raw, 0)
            output, op, output_before = guarded(row['capacity'], 0xA5)
            workspace, wp, workspace_before = guarded(row['workspace'], 0x6B)
            a, b, c = row['declared']
            code = int(function(sp, a, op, b, wp, c))
            reply = bytes.fromhex(row['reply_hex'])
            wanted_output = output_before[:len(PREFIX)]+reply+output_before[len(PREFIX)+len(reply):]
            observation = {'case':row['label'], 'code':code, 'source_unchanged':source.raw==source_before,
                           'workspace_unchanged':workspace.raw==workspace_before,
                           'complete_output_equal':output.raw==wanted_output,
                           'source_sha256':hashlib.sha256(raw).hexdigest(),
                           'complete_output_sha256':hashlib.sha256(output.raw).hexdigest(),
                           'reply_hex':output.raw[len(PREFIX):len(PREFIX)+len(reply)].hex()}
            out.write(json.dumps(observation,sort_keys=True)+'\n'); out.flush()
            assert code == row['code'] and observation['source_unchanged'], observation
            assert observation['workspace_unchanged'] and observation['complete_output_equal'], observation
            verified += 1
    return {'symbol':symbol, 'library':identity(library), 'verified':verified, 'transcript':identity(transcript)}


def raw_child(request_path):
    import resource
    assert sys.flags.isolated and sys.flags.no_site and not sys.flags.optimize
    assert sys.platform == 'linux' and platform.machine() in ('x86_64', 'amd64')
    for kind, limit in [(resource.RLIMIT_CPU,10),(resource.RLIMIT_AS,256 << 20),
                        (resource.RLIMIT_STACK,8 << 20),(resource.RLIMIT_FSIZE,16 << 20),
                        (resource.RLIMIT_NOFILE,32),(resource.RLIMIT_CORE,0)]:
        resource.setrlimit(kind,(limit,limit))
    libc = ctypes.CDLL(None); assert libc.prctl(4,0,0,0,0) == 0
    request = json.loads(request_path.read_bytes())
    directory = Path(request['directory']).resolve(strict=True)
    libraries = [(Path(request['f0']).resolve(strict=True),'f0'),
                 (Path(request['namespaced']).resolve(strict=True),'codex_hia_arg0_dispatch')]
    protected = [identity(Path(__file__)), identity(request_path), *[identity(p) for p,_ in libraries]]
    rows = cases()
    frames = directory/'frames'; frames.mkdir()
    unique = {hashlib.sha256(bytes.fromhex(r['source_hex'])).hexdigest():bytes.fromhex(r['source_hex']) for r in rows}
    for digest, raw in unique.items(): (frames/(digest+'.bin')).write_bytes(raw)
    frame_identity = [identity(p) for p in sorted(frames.iterdir())]
    result = {'schema':'codex.hia.arg0-dispatch-raw.v1', 'passed':False, 'skipped':0, 'retries':0,
              'original_rust_executed':False, 'whole_arg0_owner_qualified':False,
              'product_runtime_qualified':False, 'cases_per_symbol':len(rows),
              'component_contract_model_only':True, 'frame_inventory':frame_identity,
              'inputs':protected, 'maximum_workers':2, 'declared_extents_use_small_guarded_live_allocations':True}
    failure = None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(run_symbol,p,s,rows,directory) for p,s in libraries]
            result['symbols'] = [p.result() for p in pending]
        assert sum(r['verified'] for r in result['symbols']) == 612
        result.update(passed=True,native_calls=612)
    except BaseException as error:
        failure = error; result['error'] = type(error).__name__+': '+str(error)
    finally:
        result['inputs_unchanged'] = all(identity(p['path']) == p for p in protected+frame_identity)
        result['passed'] = result['passed'] and result['inputs_unchanged']
        (directory/'raw.json').write_text(json.dumps(result,indent=2)+'\n')
    if failure: raise failure
    assert result['passed']


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--raw-child':
        raw_child(Path(sys.argv[2]).resolve(strict=True)); return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-dir',type=Path,required=True)
    parser.add_argument('--build-profile',choices=['current-locked'],default='current-locked')
    parser.add_argument('--report',type=Path,required=True)
    args = parser.parse_args()
    assert not sys.flags.optimize
    library, report_path = args.library_dir.resolve(strict=True), args.report.resolve()
    directory = report_path.with_suffix('.artifacts')
    assert not report_path.exists() and not directory.exists() and ROOT not in directory.parents
    directory.mkdir(parents=True,mode=0o700)
    report = {'schema':'codex.hia.arg0-dispatch-abi.v1', 'passed':False, 'inputs':{},
              'original_rust_executed':False, 'whole_arg0_owner_qualified':False,
              'full_cli_handler_execution':False, 'skipped':0, 'retries':0}
    started, failure = time.monotonic(), None
    try:
        sys.path.insert(0,str(HERE))
        sys.path.insert(0,str(HERE.parent))
        from test_network_host_abi import native_inputs
        native_inputs(library/'network_host.so',ROOT/'hia/network_host.hepta',args.build_profile,report)
        for path in [Path(__file__),ROOT/'hia/arg0_dispatch.hepta',ROOT/'hia/arg0_dispatch.buffer_contract.json',
                     library/'arg0_dispatch.so',library/'libcodex_hia_arg0_dispatch.so']:
            actual = identity(path); previous = report['inputs'].setdefault(actual['path'],actual['sha256'])
            assert previous == actual['sha256']
        contract = json.loads((ROOT/'hia/arg0_dispatch.buffer_contract.json').read_bytes())
        source = identity(ROOT/'hia/arg0_dispatch.hepta')
        assert contract['schema'] == 'codex.hia.arg0-dispatch-buffer-contract.v1'
        assert contract['entry_profile'] == 'borrowed-buffers-u32-v1'
        assert contract['source_sha256'] == source['sha256'] and contract['source_bytes'] == source['bytes']
        assert (contract['response_bytes'],contract['workspace_bytes']) == (8,0)
        build = json.loads((library/'build.json').read_bytes())
        assert 'arg0_dispatch' in build['modules']
        request = directory/'request.json'
        request.write_text(json.dumps({'f0':str(library/'arg0_dispatch.so'),
            'namespaced':str(library/'libcodex_hia_arg0_dispatch.so'),'directory':str(directory)},sort_keys=True)+'\n')
        command = [sys.executable,'-I','-S','-B',str(Path(__file__).resolve()),'--raw-child',str(request)]
        completed = subprocess.run(command,cwd=directory,capture_output=True,timeout=60)
        (directory/'child.stdout.log').write_bytes(completed.stdout)
        (directory/'child.stderr.log').write_bytes(completed.stderr)
        report['child_returncode'] = completed.returncode
        assert completed.returncode == 0, completed.stderr[-4096:]
        raw = json.loads((directory/'raw.json').read_bytes())
        assert raw['passed'] and raw['inputs_unchanged'] and raw['native_calls'] == 612
        assert {r['symbol'] for r in raw['symbols']} == {'f0','codex_hia_arg0_dispatch'}
        report.update(passed=True,native_calls=raw['native_calls'],raw_report=identity(directory/'raw.json'))
    except BaseException as error:
        failure = error; report.update(passed=False,error=type(error).__name__+': '+str(error))
    finally:
        report['inputs_unchanged'] = all(identity(p)['sha256'] == digest for p,digest in report['inputs'].items())
        report['passed'] = report['passed'] and report['inputs_unchanged']
        report['elapsed_seconds'] = time.monotonic()-started
        with report_path.open('x') as stream: json.dump(report,stream,indent=2); stream.write('\n')
        print(json.dumps({'passed':report['passed'],'report':str(report_path)}))
    return 0 if report['passed'] and failure is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
