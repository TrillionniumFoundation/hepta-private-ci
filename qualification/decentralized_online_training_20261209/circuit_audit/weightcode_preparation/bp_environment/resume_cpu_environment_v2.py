"""Finish the fixed CPU wheel in a new copy; preserve both prior failures/prefixes."""
if not __debug__:
    raise RuntimeError("Optimized Python would remove guards; refusing recovery")
from pathlib import Path
import hashlib, html.parser, json, os, platform, resource, shutil, subprocess, sys, time, traceback
import urllib.parse, urllib.request, re, zipfile, email

ENVROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1')
ROOT = ENVROOT / 'resume-002'
PARTIAL = ENVROOT / 'resume-001/downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'
PARTIAL_BYTES = 197344794
PARTIAL_SHA = '8c9092d742945f5354b4816f451f3c3cc6925072ddc3597e9df67ec796a40156'
TOTAL_BYTES = 209530490
WHEEL_SHA = '0955c7e3446326293f48af18fad67872fa31dee5a36a87690eb9e5be8b465be3'
ETAG = '"b3a59cd72013c3a1c6fcc112976cf8c4-4"'
FIRST_FAILURE_SHA = '7daa1f0fa367c92b25fbcefe1a341cdd24aa7a48ad85b519df08c9fc7f6d4a14'
PREVIOUS_FAILURE = ENVROOT / 'resume-001/PREPARATION_RESULT.json'
PREVIOUS_FAILURE_SHA = '29c1de917ab9b5c5e7742818d80b48524acc6f6dc984844f90c2711b0699a551'
INITIAL_PARTIAL = ENVROOT / 'downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'
INITIAL_PARTIAL_BYTES = 148897792
INITIAL_PARTIAL_SHA = '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b'
if len(sys.argv) != 2 or hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != sys.argv[1]:
    raise RuntimeError('Externally pinned exact recovery source required')
ORIGINAL = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-scan-reproduction-0910')
INDEX = 'https://download.pytorch.org/whl/cpu/torch/'
NUMPY_SHA = '0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28'
DEADLINE = time.monotonic() + 870
started = time.monotonic()
ROOT.mkdir(exist_ok=False)
for name in ('downloads', 'logs', 'tmp'):
    (ROOT / name).mkdir()
CGROUP = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split(':', 2)[2].lstrip('/')
record = {'schema': 'weightcode-isolated-cpu-environment-recovery-v2', 'steps': [], 'complete': False,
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

def resume_fixed_wheel(url, path):
    assert url == 'https://download-r2.pytorch.org/whl/cpu/torch-2.15.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl'
    begin = time.monotonic()
    assert PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA
    assert not path.exists()
    shutil.copyfile(PARTIAL, path)
    assert path.stat().st_size == PARTIAL_BYTES and sha(path) == PARTIAL_SHA
    req = urllib.request.Request(url, headers={'Range': f'bytes={PARTIAL_BYTES}-{TOTAL_BYTES - 1}',
        'If-Range': ETAG, 'User-Agent': 'Hepta-fixed-research-environment/1'})
    received = 0
    with urllib.request.urlopen(req, timeout=min(60, max(1, DEADLINE - time.monotonic()))) as response:
        assert response.status == 206, 'Exact range required; a full-response restart is prohibited'
        assert response.geturl() == url, 'Fixed official wheel URL'
        expected_range = f'bytes {PARTIAL_BYTES}-{TOTAL_BYTES - 1}/{TOTAL_BYTES}'
        assert response.headers.get('Content-Range') == expected_range, 'Exact Content-Range and total length'
        assert int(response.headers['Content-Length']) == TOTAL_BYTES - PARTIAL_BYTES
        assert response.headers.get('ETag') == ETAG, 'Same official ETag'
        headers = {'status': response.status, 'Content-Range': response.headers.get('Content-Range'),
                   'Content-Length': response.headers.get('Content-Length'), 'ETag': response.headers.get('ETag')}
        save('RANGE_RESPONSE_HEADERS.json', headers)
        with path.open('ab') as out:
            while True:
                assert time.monotonic() < DEADLINE, 'Recovery download deadline exhausted'
                block = response.read(1 << 20)
                if not block: break
                received += len(block)
                assert received <= TOTAL_BYTES - PARTIAL_BYTES
                out.write(block)
                if received % (8 << 20) == 0:
                    save('DOWNLOAD_PROGRESS.json', {'prefix_bytes': PARTIAL_BYTES, 'received_bytes': received,
                         'expected_remaining_bytes': TOTAL_BYTES - PARTIAL_BYTES, 'wall_s': time.monotonic() - begin})
            out.flush(); os.fsync(out.fileno())
    save('RANGE_DOWNLOAD_END.json', {'received_bytes': received, 'expected_remaining_bytes': TOTAL_BYTES - PARTIAL_BYTES,
         'assembled_bytes': path.stat().st_size, 'expected_total_bytes': TOTAL_BYTES,
         'wall_s': time.monotonic() - begin})
    assert received == TOTAL_BYTES - PARTIAL_BYTES and path.stat().st_size == TOTAL_BYTES, (
        f'Range body incomplete: received {received}/{TOTAL_BYTES - PARTIAL_BYTES}; '
        f'assembled {path.stat().st_size}/{TOTAL_BYTES}')
    actual = sha(path)
    assert actual == WHEEL_SHA, 'Complete assembled official wheel SHA required before any installation'
    assert PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA
    return {'url': url, 'final_url': url, 'path': str(path), 'bytes': TOTAL_BYTES, 'sha256': actual,
            'expected_sha256': WHEEL_SHA, 'preserved_prefix_path': str(PARTIAL),
            'preserved_prefix_sha256': PARTIAL_SHA, 'preserved_prefix_bytes': PARTIAL_BYTES,
            'range_bytes_downloaded': received, 'response_headers': headers, 'wall_s': time.monotonic() - begin}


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
    assert not (ENVROOT / 'venv').exists(), 'Never overwrite an existing environment'
    assert sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA, 'Original failure identity'
    assert sha(PREVIOUS_FAILURE) == PREVIOUS_FAILURE_SHA, 'Prior recovery failure identity'
    assert INITIAL_PARTIAL.stat().st_size == INITIAL_PARTIAL_BYTES and sha(INITIAL_PARTIAL) == INITIAL_PARTIAL_SHA, 'Initial partial identity'
    record['prior_recovery_failure_sha256'] = PREVIOUS_FAILURE_SHA
    record['initial_partial_bytes'] = INITIAL_PARTIAL_BYTES
    record['initial_partial_sha256'] = INITIAL_PARTIAL_SHA
    assert PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA, 'Original partial identity'
    census_receipt = ORIGINAL / 'census-prep-v1/CENSUS_SUPERVISOR_RECEIPT.json'
    census = json.loads(census_receipt.read_text())
    assert census['exit'] is not None, 'Census child must be terminated before recovery'
    record['preceding_census_receipt_sha256'] = sha(census_receipt)
    record['original_failure_sha256'] = FIRST_FAILURE_SHA
    record['original_partial_sha256'] = PARTIAL_SHA
    record['original_partial_bytes'] = PARTIAL_BYTES
    candidate = json.loads((ORIGINAL / 'candidate-prep-v1/CANDIDATE_OUTER_EXECUTION_RECEIPT.json').read_text())
    assert candidate['exit'] == 0 and candidate['exception'] is None, 'Candidate must have finished before environment install/import'
    before = resources()
    record.update({'resources_before': before, 'cgroup': str(CGROUP), 'python': sys.version,
                   'executable': sys.executable, 'load_before': os.getloadavg(), 'disk_free_before': shutil.disk_usage(ROOT).free,
                   'candidate_finished_receipt_sha256': sha(ORIGINAL / 'candidate-prep-v1/CANDIDATE_OUTER_EXECUTION_RECEIPT.json')})
    assert before['cpu.max'] == '100000 100000' and before['memory.max'] == '8589934592'
    payload = json.load(sys.stdin)
    for name in ('upstream_cpu_dependency_constraints.txt', 'CONSTRAINTS_SOURCE.json', 'resume_cpu_environment_v2.py'):
        raw = payload[name]['text'].encode()
        assert hashlib.sha256(raw).hexdigest() == payload[name]['sha256']
        (ROOT / name).write_bytes(raw)
    record['preparation_source_sha256'] = sha(ROOT / 'resume_cpu_environment_v2.py')
    index_path = ROOT / 'downloads/torch_cpu_index.html'
    original_index = ENVROOT / 'downloads/torch_cpu_index.html'
    assert sha(original_index) == '08549058707e669b6128d2efda421c2d6291d914dfb430b3ec6a3c4be247468f'
    shutil.copyfile(original_index, index_path)
    record['cpu_index'] = {'copied_from': str(original_index), 'bytes': index_path.stat().st_size,
                           'sha256': sha(index_path), 'url': INDEX, 'network_download_repeated': False}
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
    assert torch_hash[0] == WHEEL_SHA
    torch_row = resume_fixed_wheel(torch_url.split('#', 1)[0], torch_path)
    with zipfile.ZipFile(torch_path) as z:
        metadata_paths = [name for name in z.namelist() if name.endswith('.dist-info/METADATA')]
        assert len(metadata_paths) == 1
        metadata = email.message_from_bytes(z.read(metadata_paths[0]))
        assert metadata['Name'].lower() == 'torch' and metadata['Version'] == '2.15.0+cpu'
        dependencies = metadata.get_all('Requires-Dist', [])
        for value in dependencies:
            name = re.match(r'([A-Za-z0-9_.-]+)', value).group(1).lower().replace('_', '-')
            assert not any(x in name for x in ('nvidia', 'cuda', 'rocm', 'triton', 'torchvision', 'torchaudio'))
        record['torch_cpu_declared_dependencies'] = dependencies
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
    command('create-private-venv', [sys.executable, '-m', 'venv', str(ENVROOT / 'venv')])
    python = str(ENVROOT / 'venv/bin/python')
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
    record['original_failure_unchanged'] = sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA
    record['original_partial_unchanged'] = PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA
    record['prior_recovery_failure_unchanged'] = sha(PREVIOUS_FAILURE) == PREVIOUS_FAILURE_SHA
    record['initial_partial_unchanged'] = INITIAL_PARTIAL.stat().st_size == INITIAL_PARTIAL_BYTES and sha(INITIAL_PARTIAL) == INITIAL_PARTIAL_SHA
    if not all(record[k] for k in ('original_failure_unchanged', 'original_partial_unchanged',
                                   'prior_recovery_failure_unchanged', 'initial_partial_unchanged')):
        record['complete'] = False
        record['post_guard_failure'] = 'At least one original failure or preserved partial changed'
    record['wall_s'] = time.monotonic() - started
    record['resources_after'] = resources()
    record['load_after'] = os.getloadavg()
    record['disk_free_after'] = shutil.disk_usage(ROOT).free
    save('PREPARATION_RESULT.json', record)
    print(json.dumps({'complete': record['complete'], 'wall_s': record['wall_s'], 'failure': record.get('failure'),
                      'model_forward_calls': 0, 'backward_calls': 0, 'optimizer_steps': 0,
                      'result': str(ROOT / 'PREPARATION_RESULT.json')}), flush=True)
raise SystemExit(0 if record['complete'] else 1)
