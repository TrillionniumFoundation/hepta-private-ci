"""Prepare an isolated pinned Torch CPU environment. No model calls."""
from pathlib import Path
import hashlib, html.parser, json, os, platform, resource, shutil, subprocess, sys, time, traceback
import urllib.parse, urllib.request

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1')
ORIGINAL = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-scan-reproduction-0910')
INDEX = 'https://download.pytorch.org/whl/cpu/torch/'
NUMPY_SHA = '0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28'
DEADLINE = time.monotonic() + 1770
started = time.monotonic()
ROOT.mkdir(exist_ok=False)
for name in ('downloads', 'logs', 'tmp'):
    (ROOT / name).mkdir()
CGROUP = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split(':', 2)[2].lstrip('/')
record = {'schema': 'weightcode-isolated-cpu-environment-v1', 'steps': [], 'complete': False,
          'model_forward_calls': 0, 'backward_calls': 0, 'optimizer_steps': 0,
          'torch_requested': '2.15.0+cpu', 'numpy_requested': '2.3.5',
          'global_environment_modified': False, 'automatic_version_substitution': False}

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()

def save(name, value):
    with (ROOT / name).open('w') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')

def resources():
    return {name: (CGROUP / name).read_text().strip() for name in (
        'cpu.max', 'cpu.stat', 'memory.max', 'memory.current', 'memory.peak', 'memory.events')}

def command(name, argv):
    remaining = DEADLINE - time.monotonic()
    assert remaining > 0, 'Preparation deadline exhausted'
    begin = time.monotonic()
    env = dict(os.environ, TMPDIR=str(ROOT / 'tmp'), PIP_CONFIG_FILE='/dev/null',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    with (ROOT / 'logs' / (name + '.stdout')).open('xb') as out, (ROOT / 'logs' / (name + '.stderr')).open('xb') as err:
        proc = subprocess.run(argv, cwd=ROOT, env=env, stdout=out, stderr=err, timeout=remaining)
    step = {'step': name, 'argv': argv, 'exit': proc.returncode, 'wall_s': time.monotonic() - begin}
    record['steps'].append(step)
    save('PREPARATION_PROGRESS.json', record)
    print(json.dumps(step), flush=True)
    assert proc.returncode == 0, 'Preparation command failed: ' + name

def fetch(url, path, expected_sha=None, max_bytes=1 << 30):
    parsed = urllib.parse.urlsplit(url)
    assert parsed.scheme == 'https' and parsed.hostname in {'download.pytorch.org', 'download-r2.pytorch.org', 'files.pythonhosted.org'}, url
    begin = time.monotonic()
    req = urllib.request.Request(url, headers={'User-Agent': 'Hepta-fixed-research-environment/1'})
    total = 0
    with urllib.request.urlopen(req, timeout=min(60, max(1, DEADLINE - time.monotonic()))) as response:
        final = response.geturl()
        final_parts = urllib.parse.urlsplit(final)
        assert final_parts.scheme == 'https' and final_parts.hostname in {'download.pytorch.org', 'download-r2.pytorch.org', 'files.pythonhosted.org'}, final
        with Path(path).open('xb') as out:
            while True:
                assert time.monotonic() < DEADLINE, 'Preparation deadline exhausted during download'
                block = response.read(1 << 20)
                if not block:
                    break
                total += len(block)
                assert total <= max_bytes, 'Bounded download exceeded'
                out.write(block)
    actual = sha(path)
    assert expected_sha is None or actual == expected_sha, 'Official artifact SHA mismatch'
    return {'url': url, 'final_url': final, 'path': str(path), 'bytes': total, 'sha256': actual,
            'expected_sha256': expected_sha, 'wall_s': time.monotonic() - begin}

class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href':
                    self.links.append(value)

try:
    assert platform.python_version() == '3.12.3' and platform.machine() == 'x86_64'
    candidate = json.loads((ORIGINAL / 'candidate-prep-v1/CANDIDATE_OUTER_EXECUTION_RECEIPT.json').read_text())
    assert candidate['exit'] == 0 and candidate['exception'] is None, 'Candidate must have finished before environment install/import'
    before = resources()
    record.update({'resources_before': before, 'cgroup': str(CGROUP), 'python': sys.version,
                   'executable': sys.executable, 'load_before': os.getloadavg(), 'disk_free_before': shutil.disk_usage(ROOT).free,
                   'candidate_finished_receipt_sha256': sha(ORIGINAL / 'candidate-prep-v1/CANDIDATE_OUTER_EXECUTION_RECEIPT.json')})
    assert before['cpu.max'] == '100000 100000' and before['memory.max'] == '8589934592'
    payload = json.load(sys.stdin)
    for name in ('upstream_cpu_dependency_constraints.txt', 'CONSTRAINTS_SOURCE.json', 'prepare_cpu_environment.py'):
        raw = payload[name]['text'].encode()
        assert hashlib.sha256(raw).hexdigest() == payload[name]['sha256']
        (ROOT / name).write_bytes(raw)
    record['preparation_source_sha256'] = sha(ROOT / 'prepare_cpu_environment.py')
    index_path = ROOT / 'downloads/torch_cpu_index.html'
    record['cpu_index'] = fetch(INDEX, index_path, max_bytes=16 << 20)
    links = Links(); links.feed(index_path.read_text())
    matches = []
    for link in links.links:
        url = urllib.parse.urljoin(INDEX, link)
        name = urllib.parse.unquote(Path(urllib.parse.urlsplit(url).path).name)
        if name in ('torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl', 'torch-2.15.0+cpu-cp312-cp312-linux_x86_64.whl'):
            matches.append((url, name))
    record['exact_cpu_wheel_matches'] = [{'url': url, 'filename': name} for url, name in matches]
    save('CPU_INDEX_SELECTION.json', record)
    assert len(matches) == 1, 'Exact Torch 2.15.0+cpu CPython3.12 Linux wheel is not uniquely available; no substitution'
    torch_url, torch_name = matches[0]
    torch_hash = urllib.parse.parse_qs(urllib.parse.urlsplit(torch_url).fragment).get('sha256', [])
    assert len(torch_hash) == 1 and len(torch_hash[0]) == 64, 'Official CPU index must provide artifact SHA256'
    torch_path = ROOT / 'downloads' / torch_name
    torch_row = fetch(torch_url.split('#', 1)[0], torch_path, torch_hash[0])
    save('TORCH_CPU_WHEEL_RECEIPT.json', torch_row)
    numpy = json.loads((ORIGINAL / 'NUMPY_WHEEL_RECEIPT.json').read_text())
    assert numpy['sha256'] == NUMPY_SHA and numpy['version'] == '2.3.5'
    # Reuse the exact already verified official NumPy wheel if it is retained.
    candidates = [p for p in ORIGINAL.glob('**/' + numpy['filename']) if p.is_file() and 'venv' not in p.parts]
    assert len(candidates) == 1 and sha(candidates[0]) == NUMPY_SHA, 'Exactly one pinned local NumPy wheel required'
    numpy_path = ROOT / 'downloads' / numpy['filename']
    shutil.copyfile(candidates[0], numpy_path)
    assert sha(numpy_path) == NUMPY_SHA
    numpy_row = dict(numpy, path=str(numpy_path), copied_from=str(candidates[0]))
    save('NUMPY_WHEEL_RECEIPT.json', numpy_row)
    command('create-private-venv', [sys.executable, '-m', 'venv', str(ROOT / 'venv')])
    python = str(ROOT / 'venv/bin/python')
    pip = [python, '-m', 'pip', '--isolated', '--disable-pip-version-check', '--no-cache-dir']
    command('resolve-exact-cpu-wheel', pip + ['install', '--dry-run', '--ignore-installed', '--only-binary=:all:',
        '--index-url', 'https://pypi.org/simple', '--constraint', str(ROOT / 'upstream_cpu_dependency_constraints.txt'),
        '--report', str(ROOT / 'RESOLUTION.json'), str(torch_path), str(numpy_path)])
    resolution = json.loads((ROOT / 'RESOLUTION.json').read_text())
    rows = []
    for entry in resolution['install']:
        name = entry['metadata']['name'].lower().replace('_', '-')
        version = entry['metadata']['version']
        assert not any(x in name for x in ('nvidia', 'cuda', 'rocm', 'triton', 'torchvision', 'torchaudio')), 'Unexpected accelerator/extra dependency: ' + name
        info = entry['download_info']; url = info['url']
        expected = info['archive_info'].get('hashes', {}).get('sha256')
        assert expected and len(expected) == 64, 'Every wheel must have an expected SHA256'
        if name == 'torch':
            assert version == '2.15.0+cpu' and expected == torch_hash[0]
            row = dict(torch_row)
        elif name == 'numpy':
            assert version == '2.3.5' and expected == NUMPY_SHA
            row = dict(numpy_row)
        else:
            parts = urllib.parse.urlsplit(url)
            assert parts.scheme == 'https' and parts.hostname == 'files.pythonhosted.org'
            filename = urllib.parse.unquote(Path(parts.path).name)
            assert filename.endswith('.whl') and Path(filename).name == filename
            row = fetch(url, ROOT / 'downloads' / filename, expected)
        rows.append(dict(row, name=name, version=version))
    assert {'torch', 'numpy'} <= {r['name'] for r in rows}
    save('ALL_WHEELS_MANIFEST.json', {'wheels': rows, 'all_sha256_verified': True, 'constraints_source': payload['CONSTRAINTS_SOURCE.json']['sha256']})
    req = ''.join(r['name'] + '==' + r['version'] + ' --hash=sha256:' + r['sha256'] + '\n' for r in rows)
    (ROOT / 'PINNED_REQUIREMENTS.txt').write_text(req)
    command('install-offline-verified-wheels', pip + ['install', '--no-index', '--find-links', str(ROOT / 'downloads'),
        '--only-binary=:all:', '--require-hashes', '--requirement', str(ROOT / 'PINNED_REQUIREMENTS.txt')])
    identity = "import sys,json,platform,torch,numpy,importlib.metadata; assert torch.__version__=='2.15.0+cpu'; assert numpy.__version__=='2.3.5'; assert torch.version.cuda is None; print(json.dumps({'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'torch':torch.__version__,'torch_file':torch.__file__,'numpy':numpy.__version__,'numpy_file':numpy.__file__,'torch_cuda':torch.version.cuda,'model_forward_calls':0,'backward_calls':0,'optimizer_steps':0,'installed':sorted([(d.metadata['Name'],d.version) for d in importlib.metadata.distributions()])},indent=2))"
    command('import-only-identity', [python, '-B', '-c', identity])
    identity_raw = (ROOT / 'logs/import-only-identity.stdout').read_bytes()
    (ROOT / 'PYTHON_TORCH_NUMPY_IDENTITY.json').write_bytes(identity_raw)
    command('pip-check', pip + ['check'])
    record.update({'complete': True, 'identity': json.loads(identity_raw), 'verified_wheels': rows})
except BaseException as exc:
    record['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
finally:
    record['wall_s'] = time.monotonic() - started
    record['resources_after'] = resources()
    record['load_after'] = os.getloadavg()
    record['disk_free_after'] = shutil.disk_usage(ROOT).free
    save('PREPARATION_RESULT.json', record)
    print(json.dumps({'complete': record['complete'], 'wall_s': record['wall_s'], 'failure': record.get('failure'),
                      'model_forward_calls': 0, 'backward_calls': 0, 'optimizer_steps': 0,
                      'result': str(ROOT / 'PREPARATION_RESULT.json')}), flush=True)
raise SystemExit(0 if record['complete'] else 1)
