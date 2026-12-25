from pathlib import Path
import hashlib
import json
import sys
import time
import urllib.request

root = Path('/home/qian-qi/HeptaRuntimeTasks/objective-qwen-managed-profile-4379-v4')
root.mkdir(exist_ok=False)
metadata = root / 'hf_metadata'
metadata.mkdir(exist_ok=False)
pin = json.loads(sys.stdin.read())
assert pin['repository'] == 'Qwen/Qwen3-0.6B'
assert pin['revision'] == 'c1899de289a04d12100db370d81485cdf75e47ca'
assert [entry['filename'] for entry in pin['files']] == ['LICENSE', 'README.md', 'tokenizer_config.json']
assert sum(entry['bytes'] for entry in pin['files']) == 35040
result = {'schema': 'hepta.qwen-exact-hf-metadata-restore.v4', 'ok': False, 'pins': pin,
          'calls': [], 'bytes_read': 0, 'model_calls': 0, 'weight_bytes_written': 0,
          'source': 'public HTTPS at the original fixed HF revision, no account or model API'}
program_start = time.monotonic()
try:
    for row in pin['files']:
        destination = metadata / row['filename']
        url = 'https://huggingface.co/' + pin['repository'] + '/resolve/' + pin['revision'] + '/' + row['filename']
        request = urllib.request.Request(url, headers={'User-Agent': 'HeptaResearch/pinned-public-model'})
        item = {'name': row['filename'], 'expected_bytes': row['bytes'], 'expected_sha256': row['sha256'], 'verified': False}
        result['calls'].append(item)
        started = time.monotonic()
        with urllib.request.urlopen(request, timeout=30) as response:
            item['http_status'] = response.status
            raw = response.read(row['bytes'] + 1)
        result['bytes_read'] += len(raw)
        item.update(bytes_read=len(raw), actual_sha256=hashlib.sha256(raw).hexdigest(), wall_seconds=time.monotonic() - started)
        if len(raw) != row['bytes'] or item['actual_sha256'] != row['sha256']:
            raise ValueError('pinned public metadata identity mismatch')
        with destination.open('xb') as stream:
            stream.write(raw)
        item['verified'] = True
    result['ok'] = True
except Exception as exc:
    result.update(error_type=type(exc).__name__, error=str(exc))
finally:
    result['wall_seconds'] = time.monotonic() - program_start
    with (root / 'METADATA_RESTORE.json').open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))
sys.exit(0 if result['ok'] else 1)
