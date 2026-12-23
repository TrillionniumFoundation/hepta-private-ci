"""Build one self-contained public Colab job from the frozen source files."""
import base64
import io
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parent
buffer = io.BytesIO()
with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in ("numpy_model.py", "fit_policy.py", "runner.py", "PROTOCOL.json"):
        entry = zipfile.ZipInfo(name, date_time=(2026, 12, 23, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(entry, (root / name).read_bytes())
payload = base64.b64encode(buffer.getvalue()).decode()
prefix = """import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable] = '2'
import base64, hashlib, io, json, pathlib, sys, tarfile, time, traceback, urllib.request, zipfile
started = time.perf_counter()
work = pathlib.Path.cwd() / 'continuation_work'
work.mkdir(exist_ok=False)
source = work / 'source'
source.mkdir()
"""
suffix = """
with zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))) as archive:
    for name in archive.namelist():
        (source / name).write_bytes(archive.read(name))
sys.path.insert(0, str(source))
status = {'started': True, 'completed': False}
try:
    url = 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/joint_control_digits_20261220/evidence/hepta-ndu-joint-20261220.tar.xz'
    archive_path = work / 'prior.tar.xz'
    with urllib.request.urlopen(url, timeout=60) as response, archive_path.open('xb') as output:
        while True:
            block = response.read(1048576)
            if not block:
                break
            output.write(block)
    identity = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    if identity != 'fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b':
        raise ValueError('Prior public archive identity mismatch')
    status['archive_sha256'] = identity
    wanted = {'data/' + x for x in ('train.npz','validation_inputs.npz','validation_targets.npz','test_inputs.npz','test_targets.npz','manifest.json')}
    wanted.update('run/training/seed_' + str(s) + '/joint.npz' for s in (1103,2207,3301))
    bundle = work / 'bundle'
    bundle.mkdir()
    seen = set()
    with tarfile.open(archive_path, 'r:xz') as archive:
        for member in archive:
            parts = pathlib.PurePosixPath(member.name).parts
            if not parts or parts[0] != 'hepta-ndu-joint-20261220':
                raise ValueError('Unexpected archive root')
            relative = '/'.join(parts[1:])
            if relative in wanted:
                if not member.isfile() or relative in seen or member.size > 1073741824:
                    raise ValueError('Unsafe or duplicate archive member')
                destination = bundle / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as stream, destination.open('xb') as target:
                    target.write(stream.read())
                seen.add(relative)
    if seen != wanted:
        raise ValueError('Incomplete input bundle')
    import runner
    result = runner.run(bundle, pathlib.Path.cwd() / 'study_outputs')
    status.update(completed=True, primary_mean_gap=result['primary_mean_gap'])
except Exception as error:
    status.update(error_type=type(error).__name__, error=str(error))
    traceback.print_exc()
finally:
    status['total_wall_seconds'] = time.perf_counter() - started
    pathlib.Path('execution_status.json').write_text(json.dumps(status, indent=2, allow_nan=False))
    with zipfile.ZipFile('continuation_results.zip','x',zipfile.ZIP_DEFLATED) as archive:
        archive.write('execution_status.json')
        outputs = pathlib.Path('study_outputs')
        if outputs.exists():
            for path in sorted(outputs.rglob('*')):
                if path.is_file():
                    archive.write(path, str(path))
    print(json.dumps(status, allow_nan=False), flush=True)
if not status['completed']:
    raise SystemExit(1)
"""
cloud = prefix + "PAYLOAD = " + repr(payload) + "\n" + suffix
output = root / "cloud_entry.py"
output.write_text(cloud)
print(json.dumps({"path": str(output), "bytes": output.stat().st_size}))
