"""Formal public source-only task; all embedded numerical constants are declared."""
import base64
import gzip
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.request

PAYLOAD_SHA256 = '__PAYLOAD_SHA256__'
PAYLOAD_BASE64 = '__PAYLOAD_BASE64__'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def main():
    root = Path.cwd()
    started = time.perf_counter()
    source, model = root/'ar_source', root/'ar_public_model'
    result = {'schema':'hepta.pythia-ar.public-execution.v1','status':'started','stage':'unpack',
              'payload_sha256':PAYLOAD_SHA256,'private_input_manifest':False,
              'source_visibility':'authenticated_account_runtime','child_invocations':0,
              'science_full_model_calls_if_complete':24,'package_installs':0,'downloads':[]}
    stdout, stderr = root/'AR_STDOUT.log', root/'AR_STDERR.log'
    stdout.touch(exist_ok=False)
    stderr.touch(exist_ok=False)
    source.mkdir(exist_ok=False)
    model.mkdir(exist_ok=False)
    try:
        raw = base64.b64decode(PAYLOAD_BASE64,validate=True)
        if hashlib.sha256(raw).hexdigest() != PAYLOAD_SHA256:
            raise ValueError('embedded payload hash')
        (root/'ar_frozen.tar.gz').write_bytes(raw)
        expanded = gzip.decompress(raw)
        if len(expanded)>1024*1024:
            raise ValueError('expanded source cap')
        with tarfile.open(fileobj=io.BytesIO(expanded),mode='r:') as archive:
            members = archive.getmembers()
            if len(members)!=18:
                raise ValueError('frozen source member count')
            seen = set()
            for item in members:
                path = Path(item.name)
                if not item.isfile() or path.is_absolute() or '..' in path.parts or item.name in seen:
                    raise ValueError('source member domain')
                seen.add(item.name)
                target = source/path
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as destination:
                    destination.write(archive.extractfile(item).read())
        plan = json.loads((source/'PUBLIC_RUNTIME_PLAN.json').read_text())
        frozen = json.loads((source/'FROZEN_AR.json').read_text())
        for item in frozen['files']:
            path = source/item['file']
            if path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
                raise ValueError('source freeze mismatch')
        result['stage'] = 'environment_admission'
        lock = json.loads((source/'SETUP_LOCK.json').read_text())
        versions = {}
        for name in lock['runtime_versions']:
            try:
                versions[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                versions[name] = None
        result.update(runtime_versions=versions,python=sys.version)
        if versions != lock['runtime_versions'] or list(sys.version_info[:2]) != lock['python_major_minor']:
            raise ValueError('pre-existing runtime does not match frozen environment; no install/fallback')
        result['stage'] = 'pinned_public_model_download'
        download_started, total = time.perf_counter(), 0
        for item in plan['model_files']:
            entry = {'file':item['file'],'expected_bytes':item['bytes'],'expected_sha256':item['sha256'],
                     'bytes':0,'url':plan['model_base_url']+'/'+item['file'],'status':'started'}
            result['downloads'].append(entry)
            temporary = model/(item['file']+'.partial')
            with urllib.request.urlopen(entry['url'],timeout=15) as response, temporary.open('xb') as destination:
                while True:
                    if time.perf_counter()-download_started>120:
                        raise TimeoutError('public download wall contract')
                    block = response.read(1024*1024)
                    if not block:
                        break
                    entry['bytes'] += len(block)
                    total += len(block)
                    if entry['bytes']>item['bytes'] or total>plan['model_total_bytes']:
                        raise ValueError('pinned model byte ceiling')
                    destination.write(block)
            entry['sha256'] = sha(temporary)
            if entry['bytes']!=item['bytes'] or entry['sha256']!=item['sha256']:
                raise ValueError('public model exact byte/hash admission')
            temporary.rename(model/item['file'])
            entry['status'] = 'verified'
        result['model_download_seconds'] = time.perf_counter()-download_started
        result['model_download_bytes'] = total
        result['stage'] = 'single_scientific_child'
        env = dict(os.environ)
        env.update(HF_HUB_OFFLINE='1',HF_DATASETS_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                   HF_HUB_DISABLE_TELEMETRY='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',
                   OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='2')
        result['child_invocations'] = 1
        with stdout.open('wb') as out,stderr.open('wb') as err:
            child = subprocess.run([sys.executable,'-B',str(source/'run_autoregressive.py'),
                '--model-directory',str(model),'--output',str(root/'autoregressive_first_run')],
                cwd=root,env=env,stdout=out,stderr=err,timeout=max(1,min(460,560-(time.perf_counter()-started))))
        result['child_exit_code'] = child.returncode
        result['status'] = 'completed' if child.returncode==0 else 'failed'
    except BaseException as exc:
        result.update(status='failed',error=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        result['wrapper_wall_seconds_before_archive'] = time.perf_counter()-started
        execution = root/'AR_EXECUTION.json'
        execution.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        archive_path = root/'AR_COMPLETE_EVIDENCE.tar.gz'
        with tarfile.open(archive_path,'w:gz') as archive:
            for path in (source,root/'ar_frozen.tar.gz',root/'autoregressive_first_run',execution,stdout,stderr):
                if path.exists():
                    archive.add(path,arcname=path.name,recursive=True)
        if archive_path.stat().st_size>32*1024*1024:
            raise ValueError('evidence exceeds public artifact cap; retained')
        print(json.dumps({'status':result['status'],'stage':result['stage'],'archive_bytes':archive_path.stat().st_size,
                          'archive_sha256':sha(archive_path),'child_invocations':result['child_invocations']}))
    return 0 if result['status']=='completed' else 1


if __name__=='__main__':
    raise SystemExit(main())
