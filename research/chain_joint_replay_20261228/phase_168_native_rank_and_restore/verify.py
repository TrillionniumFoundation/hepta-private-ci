"""Offline G17A evidence audit. Never runs a job script, a compiler, a binary or inference."""
import argparse
from base64 import b64decode
import json
from pathlib import Path
import re
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prepare as fixture
from prepare import H, need

EMPTY = H(b'')
ROG = 'rustc 1.100.0 (0ef1bc386 2026-11-09)'
UNIT = '47c1e95fdf3b3e108e3008c495320cae918b929a5263332bc3171a62bdab2e49'
CLI = '0e6326607581c92e5adebc2b70ef16b6b79c9256415c6f2065f14eaff160c798'
ENVELOPE = 'efca2d159a4cdb4152c8630415a52706947847e296907d06bb91e7fcb0eec819'
PAYLOADS = {'rust168.py': '0ead820bd226f594f28f0e12b6bc35c4b0abf2b6934af049cde04b1c9dc95054',
            'native171.py': 'd0618c2d0ce0ecd92350a7604b59cd5422fae91e2e6650215e8b5e24f4b7818a'}
SCRIPTS = {'s171receipt': 'c43b67974018c0cd5577cccfd1bfdd8bd23ea135da337a64485f4c6cd55dc9f0',
           's168compile': '91bd2121ed47ebda2874c6e0928f11dbaf9b91071bd5e61b649cb1a62987f8f5',
           's168rust': '485494c14f30d3012f2460557cc4cfad73275b0ea55c3c6946e3aed32c977a91',
           's168unit': 'cdebc97713d81a9317099ea10aa7b70f32fd0557a6c65b7eb3ffa5421dcba022',
           's171mirror': '05fc1694201ea04d0321e9c27c8f15cf7e3d147c160b9f25d3733dfd23ef0f75',
           's171native': '59fef9a5dfb2b711bb505d3b20233e2958416f6589b9b44714288318deecc8cc'}
JOBS = {'s171receipt': '24e63094525127abc3f9b44019091a79445019cf7c1a4fde130e55ec4cf01dd6',
        's171native': '6860596c3deae27315459d125285022adf385dc39b78c5f8db1200804107400d',
        's168rust': 'b8706ce218475e5417b14e72af304637d084b74fdc889bb84f84ee991b44fe23',
        's168compile': '25c29400de2ffb782d992acd32e6d3b661026a75c367e4c43de25c4bc0c94e4b',
        's168unit': '952d9b1ea6a7bc2947b1839ab656009bfaa3ff89cfeeaf61fb07b99273c6a01b',
        's171mirror': '4e7f8bd66d109746dbbac138d10c3e9b2a5c632823577e0b18c1fe33c458f96b'}
RUST = ['main.rs', 'g17a.rs', 'tests.rs']
SUBMITTED = RUST + ['prepare.py', 'drive.py', 'inputs.zb64']
FIELDS = ('mode layout observations ties largest_observed manifest body offset features choices '
          'ordered relative matrix scores original_verified production').split()


def read(name):
    return (HERE / name).read_bytes()


def as_json(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(',', ':'), sort_keys=True,
                      allow_nan=False).encode() + b'\n'


def same(a, b, name):
    need(as_json(a) == as_json(b), name)


def unbox(text):
    return zlib.decompress(b64decode(text, validate=True))


def sources():
    for name, digest in PAYLOADS.items():
        data = read(name)
        need(H(data) == digest, name)
        # Treat the sources embedded in each dispatch program strictly as data.
        packed = json.loads(re.search(rb'(?m)^(?:src|inputs)=(.*)$', data)[1])
        early = name == 'rust168.py'
        need(list(packed) == (RUST if early else SUBMITTED), 'payload members')
        for key, (expected, blob) in packed.items():
            raw = unbox(blob)
            target = 'main-before.txt' if early and key == 'main.rs' else key
            need(H(raw) == expected and raw == read(target), name + '/' + key)
    need(re.sub(rb'\s+', b'', read('main-before.txt')) ==
         re.sub(rb'\s+', b'', read('main.rs')), 'main whitespace')
    return {n: H(read(n)) for n in SUBMITTED}


def hreceipt(tag, stage):
    filename = f'rog-{tag}-succeeded.json'
    b = read(filename)
    need(H(b) == JOBS[tag], tag + ' archive')
    r = json.loads(b)
    need(r['tag'] == tag and r['host'] == 'rog' and r['state'] == 'succeeded'
         and type(r['exit']) is int and r['exit'] == 0, tag + ' outer status')
    if stage is not None:
        need((stage / 'logs' / filename).read_bytes() == b, tag + ' original log')
        jobs = stage / 'runs'
        need((jobs / f'rog-{tag}.job').read_text().strip() == r['job_id'], tag + ' id')
        script = (jobs / f'rog-{tag}.py').read_bytes()
        need(H(script) == SCRIPTS[tag], tag + ' launcher')
        if tag == 's168unit':
            need(UNIT.encode() in script, 'executed unit')
        if tag == 's168compile':
            need(script.endswith((stage / 'comp168/build.py').read_bytes()), 'build invocation')
            match = rb'(?m)^src=(.*)$'
            need(re.search(match, script)[1] == re.search(match, read('rust168.py'))[1],
                 'original build payload')
        if tag in ('s168rust', 's171native', 's171mirror'):
            name = 'rust168.py' if tag == 's168rust' else 'native171.py'
            payload = re.search(rb"(?m)^(?:raw|b)=zlib\.decompress\(base64\.b64decode\('([^']+)'\)\)", script)
            need(unbox(payload[1]) == read(name) == (stage / 'cloud' / name).read_bytes(),
                 tag + ' payload')
    return r['output']


def compiled(logs):
    a, b, dispatch = logs['s168rust'].strip().splitlines()
    plans = {}
    for record in (a, b):
        host, op, ok, result, state, digest, when = record.split()
        need((op, ok, result, state) == ('plan', 'False', 'NO_READY_ACCOUNT', 'None')
             and re.fullmatch('[0-9a-f]{64}', digest), 'synthetic provider')
        plans[host] = dict(status=result, log_sha256=digest, utc=when)
    need(set(plans) == {'colab', 'kaggle'} and dispatch == 'dispatch [False, False]', 'synthetic plan')
    fmt = [f'{name} 0 0 {EMPTY} ' for name in ('format', 'fmtcheck')]
    src = [f'formatted {n} {H(read(n))}' for n in RUST]
    build = [f'{name} 0 0 {EMPTY} ' for name in ('lib', 'cli', 'testbuild')]
    lines = [ROG, ''] + fmt + src + build + ['unit ' + UNIT, 'g17a ' + CLI, '', '']
    need(logs['s168compile'] == '\n'.join(lines), 'format, library, executable, test build')
    first, raw = logs['s168unit'].split('\n', 1)
    need(raw.endswith('\n\n') and first == '0 ' + H(raw[:-2].encode()), 'raw unit result')
    passed = re.findall(r'(?m)^test tests::(\w+) \.\.\. ok$', raw)
    defined = re.findall(r'(?m)^#\[test\]\nfn (\w+)\(', read('tests.rs').decode())
    need(len(passed) == len(set(passed)) == 6 and sorted(defined) == passed
         and raw.count('test result:') == 1
         and 'test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' in raw,
         'unit count and names')
    return dict(version=ROG, cloud_plan=plans, unit_sha256=UNIT, cli_sha256=CLI,
                unit_output_sha256=first[2:], unit_passed=passed, main_before=H(read('main-before.txt')))


def line_for(row, mode, features):
    # Independent of drive.py's parser. Require original field order and exact decimal rendering.
    record = dict(row)
    full = mode == 'RESTORE'
    record.update(features=features, mode=mode, original_verified='true' if full else 'false',
                  production='false')
    if not full:
        record.update(matrix='none', scores='none')
    return 'G17A ' + ' '.join(f'{name}={record[name]}' for name in FIELDS) + '\n'


def checked_report(report, parts, versions, src, raw=None):
    need(re.fullmatch(r'rustc [^\n]+', report['version']), 'compiler version')
    program = report['receipt']['program']
    need(re.fullmatch('[a-f0-9]{64}', program), 'program identity')
    features = H(parts['features.i8'])
    calls = []
    checked = []
    for mode in ('TOP1', 'RESTORE'):
        for k, row in enumerate(versions):
            need(row['observations'] == row['equal'] == 271 and row['reassembled'] is True,
                 'baseline count and reconstruction')
            stdout = line_for(row, mode, features)
            calls.append(dict(index=k, mode=mode, rc=0, stdout=stdout,
                              stderr_bytes=0, stderr_sha256=EMPTY))
            checked.append(f'checked {k}-{mode} {H(stdout.encode())}\n')
    restored = {f'{n}.restored': parts[f'{n}.i16le'] for n in range(3)}
    receipt = dict(schema='G17A-rust-local-v1', program=program, inputs=fixture.PACK,
                   reference=fixture.REFERENCE, process_count=6, observations=271, versions=3,
                   version_rows=813, calls=calls, restored={k:H(v) for k,v in restored.items()},
                   training=False, new_samples=0, production=False)
    same(report['receipt'], receipt, 'six raw command records')
    rec = as_json(receipt)
    attempts = ''.join(json.dumps(c, sort_keys=True) + '\n' for c in calls).encode()
    checked.append(f'receipt {len(rec)} {H(rec)}\n')
    messages = ['', f'G17A fixture {fixture.PACK} 14 81794 3 {features}\n', ''.join(checked)]
    execution = [dict(rc=0, stdout=s, stderr='') for s in messages]
    same(report, dict(status='PASS', version=report['version'], executions=execution,
                      source=src, production=False, training=False, receipt=receipt),
         'compile, unpack, driver')
    if raw is not None:
        expected = {**restored, 'receipt.json': rec, 'attempts.jsonl': attempts}
        need(set(raw) == set(expected), 'raw evidence set')
        for name, b in expected.items():
            need(b64decode(raw[name], validate=True) == b, name + ' raw bytes')
    return dict(version=report['version'], program=program, calls=6, exit_codes=[0]*6,
                receipt_sha256=H(rec), transcript_sha256=H(attempts), transcript_file=raw is not None,
                restored_raw_bytes=4626 if raw is not None else None, production=False)


def rog(log, parts, versions, src):
    data = read('proof.json')
    need(len(data) == 28289 and H(data) == ENVELOPE, 'mirror envelope')
    evidence = json.loads(data)
    need(set(evidence) == {'report','records'}, 'mirror fields')
    report = evidence['report']
    result = checked_report(report, parts, versions, src, evidence['records'])
    need(result['program'] == CLI and report['version'] == ROG, 'same native executable as build')
    stdout = 'PASS ' + ROG + '\n'
    for e in report['executions']:
        stdout += f"{e['rc']} {e['stdout'][-220:]} {e['stderr'][-430:]}\n"
    stdout += f"sealed {len(data)} {H(data)} {sorted(evidence['records'])}\n\n"
    need(stdout == log, 'ROG execution and seal')
    return dict(**result, proof_bytes=len(data), proof_sha256=H(data))


def checked_cloud(report, src):
    same(report, dict(executions=[], production=False, source=src, status='NO_RUSTC',
                      training=False), 'cloud environment only')


def cloud(logs, src):
    lines = logs['s171native'].strip().splitlines()
    need(len(lines) == 4 and lines[-1] == 'dispatch [True, False]', 'full dispatch')
    operations = {}
    for text in lines[:-1]:
        provider, operation, ok, error, state, digest, time = text.split()
        need(re.fullmatch('[0-9a-f]{64}',digest) and time.endswith('Z'), 'provider record')
        operations[provider + '_' + operation] = dict(status=[ok,error,state], sha256=digest, utc=time)
    same({k:v['status'] for k,v in operations.items()},
         {'kaggle_plan':['False','NO_READY_ACCOUNT','None'],
          'colab_plan':['True','None','PLANNED'],
          'colab_execute':['True','None','REMOTE_TERMINAL']}, 'full plan outcomes')
    raw = read('collected171.json')
    checked_cloud(json.loads(raw), src)
    need(len(raw) == 575 and H(raw) == '4c6f3c28651457aacfc156603405d82179ca48b228ca2373b0d4655a6bffd948',
         'exact cloud output')
    manifest = dict(sha256=H(raw), size=len(raw))
    declared = f"source {PAYLOADS['native171.py']} manifest {manifest}"
    expected = ['state inspect 0 True None REMOTE_TERMINAL succeeded', declared,
                'state collect 0 True None COLLECTED succeeded', declared,
                f'frozen collected171.json {len(raw)} {H(raw)}', '', '']
    need(logs['s171receipt'] == '\n'.join(expected), 'colab inspect and collect')
    return dict(plans=operations, manifest=manifest, launcher_sha256=PAYLOADS['native171.py'],
                terminal='succeeded', status='NO_RUSTC', rust_executions=0, supports_rust_result=False)


def verify(stage=None):
    src = sources()
    parts, versions = fixture.load()
    if stage is not None:
        need(fixture.original(stage / 'actual159') == parts, 'original public artifacts')
        for name in ('proof.json', 'collected171.json', *RUST):
            need((stage / 'comp168' / name).read_bytes() == read(name), 'original ' + name)
    data = parts['features.i8']
    unique = len({data[i:i+257] for i in range(0, len(data), 257)})
    need(unique == 271, 'input uniqueness')
    logs = {k:hreceipt(k, stage) for k in JOBS}
    build = compiled(logs)
    provider = cloud(logs, src)
    mirror = rog(logs['s171mirror'], parts, versions, src)
    return dict(schema='rust-g17a-readback-v1', source_sha256=src, h_log_sha256=JOBS, build=build,
                reference_sha256=fixture.REFERENCE, features_sha256=H(data), unique_vectors=unique,
                observations_per_version=271, distinct_version_rows=813, new_tasks=0, training=False,
                production=False, labels=False, mirror=mirror, models=versions, cloud=provider,
                embedded_payload_sha256=PAYLOADS, external_launcher_sha256=SCRIPTS)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--stage96', type=Path)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    summary = verify(args.stage96)
    rendered = json.dumps(summary, indent=2, sort_keys=True).encode() + b'\n'
    if args.check:
        need(read('verified.json') == rendered, 'summary bytes')
        print('verified', H(rendered), 'ROG 6 unit tests, 6 development calls, 813 version-row pairs, Colab NO_RUSTC')
    else:
        sys.stdout.buffer.write(rendered)


if __name__ == '__main__':
    main()
