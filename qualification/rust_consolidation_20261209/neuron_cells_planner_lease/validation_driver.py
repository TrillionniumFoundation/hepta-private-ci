import gzip
import hashlib
import io
import json
import math
import os
import pathlib
import re
import struct
import subprocess
import tarfile
import time

ROOT = pathlib.Path('/home/qian-qi/hepta-neuron-cells-planner-lease-60d150e3')
REPO = pathlib.Path('/home/qian-qi/hepta-rust-audit-20261209-60d150e3/repo')
WORK = ROOT / 'worktree'
LOGS = ROOT / 'evidence'
FIXTURES = LOGS / 'fixtures'
BASE = '3119c1c30724a5ae01d06ab394b44410999c80c7'
SOURCE = 'f481b02b8e510736cfe4f9dcdeec0d8d3499a63d'
KEY = 'hepta-60d150e3-neuron-cells-shadow-planner-lease-v1'
TARGET = pathlib.Path('/home/qian-qi/hepta-rust-audit-20261209-60d150e3/target')
ENV = dict(os.environ, PATH='/home/qian-qi/.cargo/bin:' + os.environ.get('PATH', ''),
           RUSTUP_TOOLCHAIN='1.96.0', CARGO_TARGET_DIR=str(TARGET),
           CARGO_BUILD_JOBS='2', CARGO_PROFILE_DEV_DEBUG='0',
           CARGO_PROFILE_TEST_DEBUG='0', CARGO_INCREMENTAL='0')
ROOT.mkdir(exist_ok=False)
LOGS.mkdir()
FIXTURES.mkdir()
RUNS = []
CASES = []


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(label, args, cwd=WORK, expected=0):
    args = [str(a) for a in args]
    start = time.monotonic()
    with (LOGS / (label + '.stdout')).open('wb') as out, (LOGS / (label + '.stderr')).open('wb') as err:
        p = subprocess.run(args, cwd=cwd, env=ENV, stdout=out, stderr=err)
    row = dict(label=label, command=args, returncode=p.returncode, expected=expected,
               elapsed_seconds=time.monotonic() - start,
               stdout_sha256=sha((LOGS / (label + '.stdout')).read_bytes()),
               stderr_sha256=sha((LOGS / (label + '.stderr')).read_bytes()))
    RUNS.append(row)
    (LOGS / 'RUN_RESULT.json').write_text(json.dumps(RUNS, indent=2) + '\n')
    print(json.dumps(row), flush=True)
    if p.returncode != expected:
        raise RuntimeError(f'{label}: expected {expected}, got {p.returncode}; retained streams')
    return (LOGS / (label + '.stdout')).read_bytes()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=WORK, env=ENV)


def case(label, args, expected=0, reason=None, fields=None):
    output = run(label, args, expected=expected)
    if expected == 0:
        result = json.loads(output)
        for key, value in (fields or {}).items():
            assert result[key] == value, (label, key, result.get(key), value)
        assert result['production_qualification'] is False
        assert result['ndu_eligible'] is False
    else:
        result = json.loads((LOGS / (label + '.stderr')).read_bytes())
        assert result['production_qualification'] is False
        assert reason in result['reason'], (label, result)
    CASES.append(dict(label=label, expected_exit=expected, checked_fields=fields or {},
                      expected_reason_contains=reason, passed=True))
    (LOGS / 'CLI_CASES.json').write_text(json.dumps(CASES, indent=2) + '\n')


def write_json(name, value):
    path = FIXTURES / name
    path.write_text(json.dumps(value, separators=(',', ':')) + '\n')
    return path


def model(name, arm, width, rank=None, adapter=False, exact_size=None, projection=None):
    # These are explicitly synthetic transport/kernel fixtures, never learned or attested models.
    tensors = []
    if adapter:
        values = [0.25 if col == row % 32 else 0.0 for row in range(width) for col in range(32)]
        tensors += [('adapter.weight', 'F32', [width, 32], values),
                    ('adapter.bias', 'F32', [width], [0.0] * width)]
    tensors += [('head.weight', 'F32', [1, width], [0.125] * width),
                ('head.bias', 'F32', [1], [0.0]),
                ('structure.projection', 'I64', [width], [1 << 24 if projection is None else projection] * width)]
    if arm == 'v3':
        tensors += [(n, 'I64', [width], [(1 << 23) if n.endswith('gate_bias') else (1 << 20)] * width)
                    for n in ['temporal.gate_bias', 'temporal.input_gain', 'temporal.change_gain']]
    elif arm == 'ssm':
        tensors += [(n, 'I64', [width], [1 << 23] * width)
                    for n in ['temporal.decay_per_step', 'temporal.input_gain']]
    elif arm == 'min_gru':
        assert rank is not None
        tensors += [(n, 'I64', shape, [1 << 18] * math.prod(shape)) for n, shape in [
            ('temporal.gate_input', [rank, width]), ('temporal.gate_output', [width, rank]),
            ('temporal.candidate_input', [rank, width]), ('temporal.candidate_output', [width, rank]),
            ('temporal.gate_bias', [width]), ('temporal.candidate_bias', [width])]]
    tensors.sort(key=lambda x: (0 if x[1] == 'I64' else 1, x[0]))
    payload = bytearray()
    header = {}
    for name_, dtype, shape, values in tensors:
        start = len(payload)
        payload.extend(struct.pack('<' + ('f' if dtype == 'F32' else 'q') * len(values), *values))
        header[name_] = dict(dtype=dtype, shape=shape, data_offsets=[start, len(payload)])
    header_bytes = json.dumps(header, separators=(',', ':')).encode()
    if exact_size is not None:
        needed = exact_size - len(payload) - 8
        assert needed >= len(header_bytes), (name, needed, len(header_bytes))
        header_bytes += b' ' * (needed - len(header_bytes))
    binary = struct.pack('<Q', len(header_bytes)) + header_bytes + payload
    if exact_size is not None:
        assert len(binary) == exact_size
    path = FIXTURES / name
    path.write_bytes(binary)
    return path


run('fetch', ['git', 'fetch', '--no-write-fetch-head', '--no-tags', 'origin', SOURCE], cwd=REPO)
run('worktree-create', ['git', 'worktree', 'add', '--detach', '--no-checkout', WORK, SOURCE], cwd=REPO)
run('sparse-init', ['git', 'sparse-checkout', 'init', '--cone'])
run('sparse-set', ['git', 'sparse-checkout', 'set', 'codex-rs', 'scripts', 'docs/modules'])
run('checkout', ['git', 'checkout', '--detach', SOURCE])
run('compiler', ['rustc', '-Vv'])
assert not git('status', '--porcelain').strip()
run('fmt', ['just', 'fmt', '--base', BASE], cwd=WORK / 'codex-rs')
run('scoped-fix', ['just', 'fix', '-p', 'codex-hepta-control-plane', '-p', 'codex-hepta-neuron'], cwd=WORK / 'codex-rs')
run('final-fmt', ['just', 'fmt', '--base', BASE], cwd=WORK / 'codex-rs')
(LOGS / 'FORMATTING_AND_LINT.patch').write_bytes(git('diff', '--binary'))
changed = git('diff', '--name-only').decode().splitlines()
assert all(p.startswith(('codex-rs/hepta-control-plane/', 'codex-rs/hepta-neuron/')) for p in changed), changed
run('diff-check', ['git', 'diff', '--check'])
run('stage', ['git', 'add', 'codex-rs/hepta-control-plane', 'codex-rs/hepta-neuron'])
run('commit', ['git', '-c', 'user.name=Hepta Rust audit', '-c', 'user.email=hepta-rust-audit@users.noreply.github.com',
               'commit', '--allow-empty', '-m', 'style(neuron,planner): format mechanically restored cells, shadow CLIs and lease'])
head = git('rev-parse', 'HEAD').decode().strip()
tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
paths = git('diff', '--name-only', BASE, head).decode().splitlines()
blobs = {p: git('rev-parse', head + ':' + p).decode().strip() for p in paths}
(LOGS / 'TESTED_SOURCE.json').write_text(json.dumps(dict(base=BASE, candidate=SOURCE, head=head, tree=tree, blobs=blobs), indent=2) + '\n')
run('full-packages', ['just', 'test', '--locked', '-p', 'codex-hepta-control-plane', '-p', 'codex-hepta-neuron'], cwd=WORK / 'codex-rs')
test_log = (LOGS / 'full-packages.stderr').read_text()
summaries = re.findall(r'Summary\s*\[.*?\]\s*(.*)', test_log)
assert summaries and '0 skipped' in summaries[-1] and 'failed' not in summaries[-1], summaries
run('build-shadow-binaries', ['cargo', 'build', '--locked', '-p', 'codex-hepta-neuron',
    '--bin', 'neuron_shadow_mechanism_probe', '--bin', 'neuron_trained_q24_shadow', '--bin', 'neuron_near_matched_q24_shadow'], cwd=WORK / 'codex-rs')

q = 1 << 24
events = [dict(sequence=i + 1, monotonic_micros=(i + 1) * 1000000,
               temporal_drive_q24=[q // 4 if (j + i) % 2 == 0 else -q // 8 for j in range(32)],
               prediction_q24=[q // 16] * 32) for i in range(2)]
trace = write_json('synthetic-physical-trace.json', dict(schema='hepta.neuron.physical-q24-shadow-trace.v1',
    **{k: sha(k.encode()) for k in ['scope_digest', 'objective_digest', 'ndu_digest', 'body_digest']}, events=events))
mechanism = write_json('synthetic-mechanism-trace.json', dict(schema='hepta.neuron.mechanism-probe-trace.q24.v1',
    width=32, events=[dict(sequence=x['sequence'], monotonic_micros=x['monotonic_micros'],
        drive_q24=x['temporal_drive_q24'], prediction_q24=x['prediction_q24']) for x in events]))
for arm in ['v1', 'v2', 'v3', 'ssm', 'min_gru']:
    case('mechanism-' + arm, [TARGET / 'debug/neuron_shadow_mechanism_probe', '--arm', arm, '--cells', '64', '--trace', mechanism],
         fields=dict(arm=arm, cells=64, width=32, logical_tick_count=128, trained_model=False, artifact_provenance_verified=False))

def replay_args(binary, arm, artifact, cap, width=None, rank=None, byte_kind=False):
    args = [TARGET / ('debug/' + binary), '--arm', arm, '--model', artifact, '--model-sha256', sha(artifact.read_bytes()),
            '--trace', trace, '--trace-sha256', sha(trace.read_bytes()), '--cap', str(cap)]
    if width is not None:
        args += ['--hidden-width', str(width)]
    if rank is not None:
        args += ['--rank', str(rank)]
    if byte_kind:
        args += ['--budget-kind', 'SERIALIZED_SAFETENSORS_BYTES']
    return args

for arm in ['v2', 'v3', 'ssm', 'min_gru']:
    rank = 2 if arm == 'min_gru' else None
    artifact = model('synthetic-trained-shape-' + arm + '.safetensors', arm, 32, rank)
    case('physical-' + arm, replay_args('neuron_trained_q24_shadow', arm, artifact, 2048, rank=rank),
         fields=dict(arm=arm, original_tick_count=2, width=32, native_q24_kernel_invoked=True,
                     independent_empty_state_replay_equal=True, decision='NO_PROMOTION'))

for arm, width, rank, count in [('v2', 58, None, 2031), ('v3', 53, None, 2015), ('ssm', 55, None, 2036), ('min_gru', 45, 2, 2026)]:
    artifact = model('synthetic-near-parameters-' + arm + '.safetensors', arm, width, rank, adapter=True)
    case('near-parameters-' + arm, replay_args('neuron_near_matched_q24_shadow', arm, artifact, 2048, width, rank),
         fields=dict(arm=arm, original_tick_count=2, width=width, private_parameter_count=count,
                     budget_kind='PRIVATE_PARAMETER_COUNT', native_q24_adapter_forward_invoked=True,
                     independent_empty_state_replay_equal=True, decision='NO_PROMOTION'))
for arm, width, rank, count, size in [('v2', 54, None, 1891, 8148), ('v3', 45, None, 1711, 8172),
                                      ('ssm', 47, None, 1740, 8052), ('min_gru', 38, 1, 1559, 8156)]:
    artifact = model('synthetic-near-bytes-' + arm + '.safetensors', arm, width, rank, adapter=True, exact_size=size)
    case('near-bytes-' + arm, replay_args('neuron_near_matched_q24_shadow', arm, artifact, 8192, width, rank, True),
         fields=dict(arm=arm, original_tick_count=2, width=width, private_parameter_count=count,
                     physical_model_file_bytes=size, budget_kind='SERIALIZED_SAFETENSORS_BYTES',
                     independent_empty_state_replay_equal=True, decision='NO_PROMOTION'))

artifact = FIXTURES / 'synthetic-trained-shape-v2.safetensors'
args = replay_args('neuron_trained_q24_shadow', 'v2', artifact, 2048)
args[args.index('--model-sha256') + 1] = sha(b'intentionally wrong identity')
case('reject-wrong-model-hash', args, expected=2, reason='mismatch')
bad = model('invalid-native-projection.safetensors', 'v2', 32, projection=0)
case('reject-native-projection', replay_args('neuron_trained_q24_shadow', 'v2', bad, 2048), expected=2, reason='incompatible native Q24 value')
raw = artifact.read_bytes()
n = struct.unpack('<Q', raw[:8])[0]
header = raw[8:8 + n]
duplicate = header[:-1] + b',"head.bias":{"dtype":"F32","shape":[1],"data_offsets":[128,132]}}'
bad = FIXTURES / 'duplicate-header.safetensors'
bad.write_bytes(struct.pack('<Q', len(duplicate)) + duplicate + raw[8 + n:])
case('reject-duplicate-header', replay_args('neuron_trained_q24_shadow', 'v2', bad, 2048), expected=2, reason='duplicate')
near = FIXTURES / 'synthetic-near-parameters-v2.safetensors'
case('reject-unregistered-budget', replay_args('neuron_near_matched_q24_shadow', 'v2', near, 16384, 58), expected=2, reason='not implemented')

assert not git('status', '--porcelain').strip(), 'source changed after exact-head validation'
pack = subprocess.check_output(['git', 'pack-objects', '--stdout', '--revs'], cwd=WORK, env=ENV,
                               input=(head + '\n^' + BASE + '\n').encode())
(ROOT / 'history.pack').write_bytes(pack)
validation = dict(base=BASE, candidate=SOURCE, final_head=head, final_tree=tree, blobs=blobs,
    native_host='Linux x86_64 desktop', job_key=KEY, test_summary=summaries[-1],
    cli_cases=len(CASES), cli_cases_passed=len(CASES), synthetic_fixtures_only=True,
    no_training_or_production_qualification_claim=True, source_unchanged_after_validation=True,
    history_pack=dict(size=len(pack), sha256=sha(pack)),
    binaries={n: sha((TARGET / ('debug/' + n)).read_bytes()) for n in ['neuron_shadow_mechanism_probe',
        'neuron_trained_q24_shadow', 'neuron_near_matched_q24_shadow']},
    prior_distinct_lease_launch=dict(job='1a25b0e156e-e37d-23318', future_original_launch_fenced=True,
        historical_execution_outcome='unknown', quiescence_verified=False, original_not_replayed=True))
(LOGS / 'VALIDATION.json').write_text(json.dumps(validation, indent=2) + '\n')
files = {p.relative_to(LOGS).as_posix(): p.read_bytes() for p in sorted(LOGS.rglob('*')) if p.is_file()}
manifest = dict(files=[dict(name=n, size=len(b), sha256=sha(b)) for n, b in sorted(files.items())])
files['MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
stream = io.BytesIO()
with tarfile.open(fileobj=stream, mode='w') as archive:
    for name, data in sorted(files.items()):
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(data), 0o644, 0
        archive.addfile(info, io.BytesIO(data))
payload = gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)
(ROOT / 'complete-evidence.tar.gz').write_bytes(payload)
receipt = dict(validation=validation, archive=dict(members=len(files), size=len(payload), sha256=sha(payload)))
(ROOT / 'PACKAGE.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt), flush=True)
