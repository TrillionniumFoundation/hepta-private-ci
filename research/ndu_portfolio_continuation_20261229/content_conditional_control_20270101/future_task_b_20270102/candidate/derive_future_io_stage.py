"""Create a new source cache from the preserved original plus three exact edits."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

OLD = Path('/home/qian-qi/ndu-future-owner-288d085a-20270102-v1/source')
NEW = Path('/home/qian-qi/ndu-future-owner-288d085a-20270102-v2')
OLD_SHA = '080588f83a14a2a003d2a11f22a0e97e5a0b0b6cae487997525f3c941e143430'
NEW_SHA = '6c9419e89cac77867efecb8df4f6dd4e61e4a194b83b369e2ad9beeafacdb4b4'
PATCH_SHA = 'ff79db7afef6ec89618d7b848a3d6beb43974a98f8e4efa83753fe15d66a3d92'
EDITS = {'run_future_collect.py','run_future_restore.py','OWNER_EXECUTION_PROTOCOL_ZH.md'}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def save(path, raw, durable=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        if durable:
            os.fsync(stream.fileno())
    require(path.read_bytes() == raw, 'exact materialized bytes')


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(20,25))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
    started = time.perf_counter()
    patch_raw = sys.stdin.buffer.read(100000)
    require(pin(patch_raw) == dict(bytes=89317, sha256=PATCH_SHA), 'reviewed three-edit derivation')
    patch = json.loads(patch_raw)
    old_raw = (OLD/'SOURCE_FREEZE.json').read_bytes()
    require(pin(old_raw)['sha256'] == OLD_SHA and patch['old_source'] == OLD_SHA
        and patch['new_source'] == NEW_SHA and patch['old_science_execution'] is False,
        'unexecuted original source and explicit new source')
    require(set(patch['files']) == EDITS|{'SOURCE_FREEZE.json'}, 'three edits plus their new complete manifest')
    new_raw = patch['files']['SOURCE_FREEZE.json'].encode()
    require(pin(new_raw)['sha256'] == NEW_SHA, 'new complete source identity')
    old_rows = {r['path']:r for r in json.loads(old_raw)['files']}
    new_rows = {r['path']:r for r in json.loads(new_raw)['files']}
    require(len(old_rows) == len(new_rows) == 208 and set(old_rows) == set(new_rows), 'same complete closure')
    contents = {}
    for name, row in old_rows.items():
        p = OLD/name
        require(p.is_file() and not p.is_symlink(), 'original regular frozen source')
        before = p.read_bytes()
        require(pin(before) == {k:row[k] for k in ('bytes','sha256')}, 'original source remains unchanged')
        selected = patch['files'][name].encode() if name in EDITS else before
        require(pin(selected) == {k:new_rows[name][k] for k in ('bytes','sha256')}, 'only exact reviewed edits')
        contents[name] = selected
    contents['SOURCE_FREEZE.json'] = new_raw
    NEW.mkdir(mode=0o700, exist_ok=False)
    save(NEW/'IO_TIMING_DERIVATION.json',patch_raw,durable=True)
    for name, raw in contents.items():
        save(NEW/'source'/name,raw)
    after = {name:pin((NEW/'source'/name).read_bytes()) for name in contents}
    require(all(after[name] == pin(raw) for name,raw in contents.items()), 'complete final source cache')
    cpu = resource.getrusage(resource.RUSAGE_SELF)
    result = dict(schema='hepta.future-source-io-timing-stage.v1',passed=True,
        old_source=OLD_SHA,new_source=NEW_SHA,changed_files=sorted(EDITS),files=208,
        durable_original_archive_and_derivation=True,source_cache_revalidated_before_each_run=True,
        source_after=after,scientific_imports=0,scientific_calls=0,owner_operations=0,
        elapsed_seconds=time.perf_counter()-started,process_cpu_seconds=cpu.ru_utime+cpu.ru_stime)
    save(NEW/'STAGE_RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode(),durable=True)
    print(json.dumps({k:v for k,v in result.items() if k!='source_after'},sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
