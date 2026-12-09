"""Build a separately reviewed bounded recovery from the frozen first attempt."""
from pathlib import Path
import ast, hashlib, json

ROOT = Path(__file__).resolve().parent
original = ROOT / 'prepare_cpu_environment.py'
raw = original.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '083298d31c2cc200c1cfb98f44fb20bcb13a56e71aab1aae8e56839396e4165d'
source = raw.decode()

def replace(old, new, count=1):
    global source
    assert source.count(old) == count, (old, source.count(old))
    source = source.replace(old, new)

replace('"""Prepare an isolated pinned Torch CPU environment. No model calls."""',
        '"""Resume the fixed CPU wheel into a new copy; preserve first failure and prefix."""\n'
        'if not __debug__:\n    raise RuntimeError("Optimized Python would remove guards; refusing recovery")')
replace('import urllib.parse, urllib.request', 'import urllib.parse, urllib.request, re, zipfile, email')
replace("ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1')",
        "ENVROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1')\n"
        "ROOT = ENVROOT / 'resume-001'\n"
        "PARTIAL = ENVROOT / 'downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'\n"
        "PARTIAL_BYTES = 148897792\n"
        "PARTIAL_SHA = '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b'\n"
        "TOTAL_BYTES = 209530490\n"
        "WHEEL_SHA = '0955c7e3446326293f48af18fad67872fa31dee5a36a87690eb9e5be8b465be3'\n"
        "ETAG = '\"b3a59cd72013c3a1c6fcc112976cf8c4-4\"'\n"
        "FIRST_FAILURE_SHA = '7daa1f0fa367c92b25fbcefe1a341cdd24aa7a48ad85b519df08c9fc7f6d4a14'\n"
        "if len(sys.argv) != 2 or hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != sys.argv[1]:\n"
        "    raise RuntimeError('Externally pinned exact recovery source required')")
replace("'schema': 'weightcode-isolated-cpu-environment-v1'", "'schema': 'weightcode-isolated-cpu-environment-recovery-v1'")
replace("    assert platform.python_version() == '3.12.3' and platform.machine() == 'x86_64'",
        "    assert platform.python_version() == '3.12.3' and platform.machine() == 'x86_64'\n"
        "    assert not (ENVROOT / 'venv').exists(), 'Never overwrite an existing environment'\n"
        "    assert sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA, 'Original failure identity'\n"
        "    assert PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA, 'Original partial identity'\n"
        "    census_receipt = ORIGINAL / 'census-prep-v1/CENSUS_SUPERVISOR_RECEIPT.json'\n"
        "    census = json.loads(census_receipt.read_text())\n"
        "    assert census['exit'] is not None, 'Census child must be terminated before recovery'\n"
        "    record['preceding_census_receipt_sha256'] = sha(census_receipt)\n"
        "    record['original_failure_sha256'] = FIRST_FAILURE_SHA\n"
        "    record['original_partial_sha256'] = PARTIAL_SHA\n"
        "    record['original_partial_bytes'] = PARTIAL_BYTES")
replace("'prepare_cpu_environment.py'", "'resume_cpu_environment.py'", count=2)
replace("    record['cpu_index'] = fetch(INDEX, index_path, max_bytes=16 << 20)",
        "    original_index = ENVROOT / 'downloads/torch_cpu_index.html'\n"
        "    assert sha(original_index) == '08549058707e669b6128d2efda421c2d6291d914dfb430b3ec6a3c4be247468f'\n"
        "    shutil.copyfile(original_index, index_path)\n"
        "    record['cpu_index'] = {'copied_from': str(original_index), 'bytes': index_path.stat().st_size,\n"
        "                           'sha256': sha(index_path), 'url': INDEX, 'network_download_repeated': False}")
replace("    torch_row = fetch(torch_url.split('#', 1)[0], torch_path, torch_hash[0])",
        "    assert torch_hash[0] == WHEEL_SHA\n"
        "    torch_row = resume_fixed_wheel(torch_url.split('#', 1)[0], torch_path)\n"
        "    with zipfile.ZipFile(torch_path) as z:\n"
        "        metadata_paths = [name for name in z.namelist() if name.endswith('.dist-info/METADATA')]\n"
        "        assert len(metadata_paths) == 1\n"
        "        metadata = email.message_from_bytes(z.read(metadata_paths[0]))\n"
        "        assert metadata['Name'].lower() == 'torch' and metadata['Version'] == '2.15.0+cpu'\n"
        "        dependencies = metadata.get_all('Requires-Dist', [])\n"
        "        for value in dependencies:\n"
        "            name = re.match(r'([A-Za-z0-9_.-]+)', value).group(1).lower().replace('_', '-')\n"
        "            assert not any(x in name for x in ('nvidia', 'cuda', 'rocm', 'triton', 'torchvision', 'torchaudio'))\n"
        "        record['torch_cpu_declared_dependencies'] = dependencies")
replace("str(ROOT / 'venv')", "str(ENVROOT / 'venv')")
replace("str(ROOT / 'venv/bin/python')", "str(ENVROOT / 'venv/bin/python')")
replace("finally:\n    record['wall_s']", "finally:\n    record['original_failure_unchanged'] = sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA\n"
        "    record['original_partial_unchanged'] = PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA\n"
        "    if not record['original_failure_unchanged'] or not record['original_partial_unchanged']:\n"
        "        record['complete'] = False\n"
        "        record['post_guard_failure'] = 'Original failed attempt or partial changed'\n"
        "    record['wall_s']")

resume_function = '''def resume_fixed_wheel(url, path):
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
    assert received == TOTAL_BYTES - PARTIAL_BYTES and path.stat().st_size == TOTAL_BYTES
    actual = sha(path)
    assert actual == WHEEL_SHA, 'Complete assembled official wheel SHA required before any installation'
    assert PARTIAL.stat().st_size == PARTIAL_BYTES and sha(PARTIAL) == PARTIAL_SHA
    return {'url': url, 'final_url': url, 'path': str(path), 'bytes': TOTAL_BYTES, 'sha256': actual,
            'expected_sha256': WHEEL_SHA, 'preserved_prefix_path': str(PARTIAL),
            'preserved_prefix_sha256': PARTIAL_SHA, 'preserved_prefix_bytes': PARTIAL_BYTES,
            'range_bytes_downloaded': received, 'response_headers': headers, 'wall_s': time.monotonic() - begin}


'''
replace('class Links(html.parser.HTMLParser):', resume_function + 'class Links(html.parser.HTMLParser):')
ast.parse(source)
output = ROOT / 'resume_cpu_environment.py'
output.write_text(source)
source_sha = hashlib.sha256(output.read_bytes()).hexdigest()
command = {
    'schema': 'proposed-bounded-cpu-environment-recovery-v1',
    'host': 'desktop',
    'argv': ['/usr/bin/python3', '-B',
             '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1/recovery-prep-v1/resume_cpu_environment.py', source_sha],
    'cwd': '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1',
    'environment': {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
    'timeout_seconds': 1800, 'internal_deadline_seconds': 1770, 'cpu_quota_percent': 100,
    'memory_max_bytes': 8589934592, 'nice': 10,
    'original_partial_bytes': 148897792, 'remaining_bytes': 60632698, 'total_wheel_bytes': 209530490,
    'original_partial_sha256': '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b',
    'required_full_sha256': '0955c7e3446326293f48af18fad67872fa31dee5a36a87690eb9e5be8b465be3',
    'source_sha256': source_sha, 'source_bytes': output.stat().st_size,
    'stdin_files': ['upstream_cpu_dependency_constraints.txt', 'CONSTRAINTS_SOURCE.json', 'resume_cpu_environment.py'],
    'required_order': 'After ABBAABBA and finite census have terminated; no overlapping installation/import/model work',
    'new_result': '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1/resume-001/PREPARATION_RESULT.json',
    'old_failure_and_partial_immutable': True, 'model_forward_calls': 0, 'backward_calls': 0,
    'optimizer_steps': 0, 'execution_authorized': False, 'executed': False,
}
(ROOT / 'PROPOSED_RECOVERY_COMMAND.json').write_text(json.dumps(command, indent=2) + '\n')
print(json.dumps({'source_sha256': source_sha, 'source_bytes': output.stat().st_size, 'source_parsed': True,
                  'model_calls': 0, 'executed': False}))
