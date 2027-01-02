"""Complete only absent staged bytes after the preserved transfer timeout."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/ndu-future-owner-288d085a-20270102-v1')
ARCHIVE = '2779aca114cf3d3b2eb7a36fcbe4b104ab87add42d47efe06bd42d252b633660'
FREEZE = '080588f83a14a2a003d2a11f22a0e97e5a0b0b6cae487997525f3c941e143430'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def save(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw, 'exact new file readback')


def main():
    os.umask(0o077)
    for name, limits in dict(CPU=(20,25), AS=(256*1024**2,)*2,
                             NOFILE=(32,32), FSIZE=(4*1024**2,)*2, CORE=(0,0)).items():
        resource.setrlimit(getattr(resource, 'RLIMIT_'+name), limits)
    started = time.perf_counter()
    raw = b''.join((ROOT/('SOURCE.part'+str(i))).read_bytes() for i in range(3))
    require(pin(raw) == dict(bytes=1220004, sha256=ARCHIVE), 'same original complete source archive')
    archive = zipfile.ZipFile(io.BytesIO(raw))
    require(archive.testzip() is None, 'complete original CRCs')
    contents = {i.filename:archive.read(i) for i in archive.infolist()}
    require(len(contents) == len(archive.infolist()) == 209, 'same unique original archive')
    frozen = contents['SOURCE_FREEZE.json']
    require(pin(frozen)['sha256'] == FREEZE, 'same original source freeze')
    manifest = json.loads(frozen)
    rows = {r['path']:r for r in manifest['files']}
    require(len(rows) == 208 and set(contents) == set(rows)|{'SOURCE_FREEZE.json'}, 'exact source closure')
    for name, row in rows.items():
        require(pin(contents[name]) == {k:row[k] for k in ('bytes','sha256')}, 'every original frozen member')
    target = ROOT/'source'
    require(target.is_dir() and not target.is_symlink(), 'original partial staging directory')
    actual = [p for p in target.rglob('*') if p.is_file()]
    require(all(not p.is_symlink() and str(p.relative_to(target)) in contents for p in actual),
            'no undeclared original staged file')
    before, missing = {}, []
    for name, expected in contents.items():
        dest = target/name
        for parent in (dest, *dest.parents):
            require(not parent.is_symlink(), 'no staged path symlink')
        if dest.exists():
            require(dest.is_file() and dest.read_bytes() == expected, 'retain exact existing bytes')
            before[name] = pin(expected)
        else:
            missing.append(name)
    require(len(before) == 49 and len(missing) == 160, 'same independently observed partial state')
    save(ROOT/'STAGE_CONTINUATION_BEFORE.json', (json.dumps(before,sort_keys=True,indent=2)+'\n').encode())
    for index, name in enumerate(missing):
        require(time.perf_counter()-started < 275, 'bounded staging continuation')
        save(target/name, contents[name])
        if (index+1)%25 == 0:
            print(json.dumps(dict(created=index+1, elapsed_seconds=time.perf_counter()-started)), flush=True)
    after = {name:pin((target/name).read_bytes()) for name in contents}
    require(all(after[name] == pin(raw) for name,raw in contents.items()), 'all final exact original bytes')
    require(all(after[name] == value for name,value in before.items()), 'all old completed files retained')
    cpu = resource.getrusage(resource.RUSAGE_SELF)
    result = dict(schema='hepta.future-source-stage-continuation.v1', passed=True,
        prior_extract_job='1a2d74f4939-2493-29c1', prior_extract_exit_code=124,
        prior_complete_files=len(before), new_files=len(missing), source_files=208,
        original_archive=pin(raw), source_freeze=pin(frozen), source=str(target),
        original_science_budget_unchanged=True, science_imports=0, neural_calls=0,
        owner_operations=0, native_calls=0, automatic_science_retry=False,
        elapsed_seconds=time.perf_counter()-started, process_cpu_seconds=cpu.ru_utime+cpu.ru_stime,
        source_after=after)
    save(ROOT/'STAGE_CONTINUATION_RESULT.json', (json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({k:v for k,v in result.items() if k!='source_after'},sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
