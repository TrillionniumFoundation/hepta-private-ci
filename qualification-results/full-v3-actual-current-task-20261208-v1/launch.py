from pathlib import Path
import hashlib, io, json, os, resource, subprocess, sys, tarfile, time

start = time.perf_counter_ns()
base = Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
packet = base / 'full-v3-actual-task-ca1a-20261208-v1.tar.gz'
out = base / 'full_v3_actual_task_ca1a_20261208_v1'
data = packet.read_bytes()
assert len(data) == 65892 and hashlib.sha256(data).hexdigest() == 'ca84fabcea4385edb65ce15312d353baee42a2eeecef4a934880627e7985e84d'
assert not os.path.lexists(out)
with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
    members = archive.getmembers()
    assert len(members) == 40 and len({m.name for m in members}) == 40
    assert all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts for m in members)
    files = {m.name: archive.extractfile(m).read() for m in members}
manifest_raw = files['SOURCE-PINS.json']
assert hashlib.sha256(manifest_raw).hexdigest() == 'b128d2adc813eccfb3cde593f26d45e15ac18664783cc502e9d4318de7f27279'
manifest = json.loads(manifest_raw)
assert manifest['source_commit'] == '35a10925c69c8592b66d546f64bc83aeffc564a0'
assert set(files) == set(manifest['files']) | {'SOURCE-PINS.json'}
for name, expected in manifest['files'].items():
    assert len(files[name]) == expected['bytes'] and hashlib.sha256(files[name]).hexdigest() == expected['sha256']
out.mkdir(mode=0o700)
project = out / 'project'
project.mkdir(mode=0o700)
for name, content in files.items():
    path = project / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open('xb') as target:
        target.write(content)
    path.chmod(0o600)

def write(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with (out / name).open('xb') as target:
        target.write(raw); target.flush(); os.fsync(target.fileno())
    return hashlib.sha256(raw).hexdigest()

bootstrap = "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));runpy.run_module('experiments.stateful_tool_loop_v2.stage_task_owner',run_name='__main__')"
argv = [sys.executable, '-I', '-S', '-B', '-u', '-c', bootstrap, str(project), '--root', str(out / 'execution'),
        '--original-artifact', str(project / 'inputs/ORIGINAL-ARTIFACT.json')]
environment = {'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8'}
write('INTENT.json', dict(schema='hepta.frozen-actual-full-v3-task-launch.v1', source_commit=manifest['source_commit'],
    packet_sha256=hashlib.sha256(data).hexdigest(), source_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
    argv=argv, environment=environment, new_tool_budget=5, maximum_consumer_children=5,
    fixed_public_semantics=True, automatic_retry=False, new_fits=0, neural_forwards=0,
    independent_science_n=0, native_authority=False, adoption='NO_ADOPTION'))
before = resource.getrusage(resource.RUSAGE_CHILDREN)
print(json.dumps({'phase': 'ORIGINAL_TASK_STARTED', 'source': manifest['source_commit']}), flush=True)
run_start = time.perf_counter_ns()
with (out / 'OWNER.stdout').open('xb') as stdout, (out / 'OWNER.stderr').open('xb') as stderr:
    completed = subprocess.run(argv, cwd=project, env=environment, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
run_ns = time.perf_counter_ns() - run_start
original = None
parse_error = None
try:
    result_raw = (out / 'execution/RESULT.json').read_bytes()
    original = json.loads(result_raw)
    assert json.loads((out / 'OWNER.stdout').read_bytes()) == original
except Exception as error:
    parse_error = {'type': type(error).__name__, 'error': str(error)}
source_unchanged = all((project / name).read_bytes() == content for name, content in files.items())
passed = completed.returncode == 0 and parse_error is None and source_unchanged and original['status'] == 'BOUNDARY_PASS'
wrapper = dict(schema='hepta.actual-full-v3-task-original-wrapper-return.v1', source_commit=manifest['source_commit'],
    source_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(), returncode=completed.returncode,
    owner_subtree_wall_ns=run_ns, complete_reaped_subtree_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
    wall_ns_through_original_return=time.perf_counter_ns()-start, source_unchanged=source_unchanged,
    original_result=original, original_result_error=parse_error, result='PASS' if passed else 'FAILED_OR_UNKNOWN',
    original_failures_not_retried=True, new_fits=0, neural_forwards=0, independent_science_n=0,
    native_authority=False, adoption='NO_ADOPTION')
write('ORIGINAL-RETURN.json', wrapper)
# Archive only already returned bytes. The fresh private SQLite database stays
# in the owner-only full archive; every public attempt/return and code is retained.
members = []
for path in sorted(out.rglob('*')):
    if path.is_file():
        assert not path.is_symlink()
        members.append((path.relative_to(out).as_posix(), path.read_bytes()))
index = {name: {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()} for name, content in members}
index_sha = write('INDEX.json', dict(schema='hepta.actual-full-v3-task-complete-index.v1', members=index))
index_raw = (out / 'INDEX.json').read_bytes()
public = [(name, content) for name, content in members if not name.startswith('execution/world.sqlite')]
def packed(name, selected):
    path = out / name
    with path.open('xb') as target:
        with tarfile.open(fileobj=target, mode='w:gz') as archive:
            for label, content in selected + [('INDEX.json', index_raw)]:
                entry = tarfile.TarInfo(label); entry.size = len(content); entry.mode = 0o600; entry.mtime = 0
                archive.addfile(entry, io.BytesIO(content))
        target.flush(); os.fsync(target.fileno())
    path.chmod(0o600)
    content = path.read_bytes()
    return dict(path=str(path), bytes=len(content), members=len(selected)+1, sha256=hashlib.sha256(content).hexdigest())
private_archive = packed('PRIVATE-OWNER-ORIGINALS.tar.gz', members)
public_archive = packed('PUBLIC-ORIGINALS.tar.gz', public)
complete = dict(schema='hepta.actual-full-v3-task-complete-originals.v1', original_result=wrapper['result'],
    index_sha256=index_sha, public_archive=public_archive, private_archive=private_archive,
    original_files=len(members), original_bytes=sum(len(content) for _, content in members),
    wall_ns_through_archives=time.perf_counter_ns()-start, new_archive_tool_calls=0, new_fits=0,
    independent_science_n=0, native_authority=False, adoption='NO_ADOPTION')
write('COMPLETE.json', complete)
print(json.dumps({'wrapper': wrapper, 'complete': complete}), flush=True)
sys.exit(0 if passed else 1)
