"""Two bounded public GETs; no model, scientific or training execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import time
import urllib.request

resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
os.nice(15)
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
signal.alarm(20)
started, cpu = time.monotonic(), time.process_time()
root = Path('/tmp/wsp0b80-alter-public-meta-v1')
root.mkdir(mode=0o700)
reads = []

def get(url, name, cap):
    with urllib.request.urlopen(url, timeout=6) as response:
        raw = response.read(cap + 1)
        if len(raw) > cap:
            raise ValueError('READ_CAP')
        final_url = response.url
    data = json.loads(raw)
    with (root / name).open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    reads.append(dict(url=url, final_url=final_url, file=name, bytes=len(raw),
                      sha256=hashlib.sha256(raw).hexdigest()))
    return data

meta = get('https://huggingface.co/api/datasets/lzrbit/ALTER/revision/main',
           'HF_METADATA.json', 524288)
sha = meta['sha']
if not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{40}', sha):
    raise ValueError('REVISION_ID')
paths = [x['rfilename'] for x in meta['siblings']]
if 'arm_map.json' not in paths:
    raise ValueError('ARM_MAP_NOT_LISTED')
arms = get('https://huggingface.co/datasets/lzrbit/ALTER/resolve/' + sha + '/arm_map.json',
           'arm_map.json', 262144)
result = dict(schema='hepta.alter.public-metadata.v1', status='PASS', revision=sha,
              files_listed=len(paths), arm_map_top_keys=list(arms) if isinstance(arms,dict) else None,
              reads=reads, cpu_seconds=time.process_time()-cpu,
              wall_seconds=time.monotonic()-started, science_executions=0,
              model_forwards=0, gradients=0, robots=0)
with (root/'RESULT.json').open('x') as out:
    json.dump(result,out,indent=2);out.write('\n');out.flush();os.fsync(out.fileno())
print(json.dumps(result,sort_keys=True))
